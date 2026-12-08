import re
from copy import deepcopy
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Avg, Count, Max, Min, Q
from rest_framework import permissions, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsTechnologyEditor
from apps.equipment.models import EquipmentParameter
from apps.methods.models import WeldingMethod
from apps.technology.models import Operation
from apps.technology.search import (
    material_ids_containing, resolve_material_mark, split_query, suggest_material_marks,
)
from .models import WeldingCard, WeldPass
from .serializers import WeldingCardListSerializer, WeldingCardSerializer, revision_changes

# ниже этого числа карт выборка считается непредставительной
# и расширяется со способа на весь процесс
MIN_CARDS = 3

# Международные обозначения процессов сварки, которые пользователь может
# ввести вместо русского названия из нашего справочника.
#
# Важно: значения справа — это WeldingMethod.process (ГРУППА способов),
# а НЕ идентификатор конкретного способа. Например, TIG включает и ручную,
# и механизированную сварку неплавящимся электродом. После ввода TIG
# поиск покажет карты всей группы, а пользователь сможет выбрать точный
# способ из русскоязычных подсказок интерфейса.
#
# MIG, MAG и GMAW относятся здесь к общей группе «плавящийся электрод
# в защитном газе». Модель пока не различает инертный и активный газ
# на уровне process; поиск по MAG НЕ подтверждает, что применялся
# именно активный защитный газ. Этот параметр надо проверять в техкарте.
#
# Не добавляем MMA/SMAW и другие отсутствующие в справочнике процессы:
# нельзя выдавать другую технологию за совпадение.
PROCESS_SEARCH_ALIASES: dict[str, str] = {
    "tig": "tig", "wig": "tig", "gtaw": "tig",
    "mig": "mig", "mag": "mig", "gmaw": "mig", "mig/mag": "mig",
    "paw": "plasma", "plasma": "plasma",
    "ebw": "ebw",
    "lbw": "laser",
}


def _dec(value):
    """Строка из query-параметра в Decimal. None, если не число."""
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def _positive_id(raw: str | None, key: str) -> int | None:
    """Проверяем числовые ID фильтров, чтобы неверный ввод не давал 500."""
    if raw in (None, ""):
        return None
    if not re.fullmatch(r"[0-9]{1,18}", raw) or int(raw) <= 0:
        raise ValidationError({key: "Ожидается положительный числовой ID."})
    return int(raw)


def _thickness(raw: str | None, key: str) -> Decimal | None:
    """Толщина — неотрицательное конечное число; запятая допустима."""
    if raw in (None, ""):
        return None
    try:
        value = Decimal(raw.replace(",", "."))
    except (InvalidOperation, AttributeError):
        raise ValidationError({key: "Введите число в миллиметрах."})
    if not value.is_finite() or not (Decimal("0") <= value <= Decimal("99999.99")):
        raise ValidationError({key: "Толщина должна быть от 0 до 99999,99 мм."})
    return value


def _seam_matches(*, material_id=None, material_mark=None, material_ids=None, lo=None, hi=None):
    """Материал и толщина должны относиться к ОДНОЙ позиции соединения.

    Ошибка прежней реализации: материал мог совпасть у позиции 1,
    а подходящая толщина — у позиции 2 (другого материала).
    """
    def position(index):
        prefix = "operation__seam__"
        condition = Q()
        if material_id is not None:
            condition &= Q(**{f"{prefix}material_{index}_id": material_id})
        if material_mark is not None:
            condition &= Q(**{f"{prefix}material_{index}__marka__iexact": material_mark})
        if material_ids is not None:
            condition &= Q(**{f"{prefix}material_{index}_id__in": material_ids})
        if lo is not None:
            condition &= Q(**{f"{prefix}thickness_{index}__gte": lo})
        if hi is not None:
            condition &= Q(**{f"{prefix}thickness_{index}__lte": hi})
        return condition

    return position(1) | position(2)


class WeldingCardViewSet(viewsets.ModelViewSet):
    """Технологические карты."""

    # вся цепочка операция → деталь / шов → материалы тянется сразу:
    # иначе на каждую строку списка пойдёт по пять запросов
    queryset = WeldingCard.objects.select_related(
        "operation",
        "geometry__rule__template",
        "operation__part",
        "operation__seam",
        "operation__seam__material_1",
        "operation__seam__material_2",
        "method",
        "equipment",
    ).prefetch_related("passes", "passes__speed_unit")
    serializer_class = WeldingCardSerializer
    # Просматривать можно всем вошедшим, менять — только технологу/админу.
    permission_classes = [permissions.IsAuthenticated, IsTechnologyEditor]

    def get_serializer_class(self):
        if self.action == "list":
            return WeldingCardListSerializer
        return WeldingCardSerializer

    def get_queryset(self):
        """Фильтруем карты на сервере: одной отправки параметров с фронта мало.

        Свободный поиск и расширенные фильтры можно комбинировать.
        Для материала+толщины используем один и тот же лист соединения.
        """
        queryset = super().get_queryset()
        if self.action != "list":
            return queryset
        params = self.request.query_params
        if params.get("released") != "archived":
            queryset = queryset.filter(is_archived=False)

        # 1. Разбираем свободный поиск. Распознанный материал/толщину
        # фильтруем строго; все остальные слова ищем как обычный текст.
        # Важно: «12Х» — это НЕ неизвестный запрос, а часть марки.
        search = params.get("search", "").strip()
        parsed, words = split_query(search)

        # 2. Расширенные фильтры с CardsPage: фронт их уже передаёт,
        # но в старой версии ViewSet они вообще не применялись.
        part_id = _positive_id(params.get("part"), "part")
        if part_id is not None:
            queryset = queryset.filter(operation__part_id=part_id)

        method = params.get("method", "").strip()
        if method:
            queryset = queryset.filter(method_id=method)

        process = params.get("process", "").strip()
        if process:
            if process not in WeldingMethod.Process.values:
                raise ValidationError({"process": "Неизвестный процесс сварки."})
            queryset = queryset.filter(method__process=process)

        equipment_id = _positive_id(params.get("equipment"), "equipment")
        if equipment_id is not None:
            queryset = queryset.filter(equipment_id=equipment_id)

        # 3. Объединяем свободный поиск с расширенными ограничениями.
        # Материал и размер ОБЯЗАТЕЛЬНО должны совпасть в одной позиции
        # соединения. Особенно важно для сочетаний разных материалов.
        material_id = _positive_id(params.get("material"), "material")
        lo = _thickness(params.get("thickness_from"), "thickness_from")
        hi = _thickness(params.get("thickness_to"), "thickness_to")
        if lo is not None and hi is not None and lo > hi:
            raise ValidationError({"thickness_to": "Значение «до» меньше значения «от»."})

        search_lo = parsed.get("thickness_min")
        search_hi = parsed.get("thickness_max")
        if search_lo is not None:
            lo = max(lo, search_lo) if lo is not None else search_lo
        if search_hi is not None:
            hi = min(hi, search_hi) if hi is not None else search_hi

        # Например, поиск «8 мм» + расширенный фильтр «10–12 мм»
        # противоречив. Это пустая выборка, а не ошибка сервера.
        if lo is not None and hi is not None and lo > hi:
            return queryset.none()

        material_mark = parsed.get("material")
        if material_id is not None or material_mark is not None or lo is not None or hi is not None:
            queryset = queryset.filter(_seam_matches(
                material_id=material_id, material_mark=material_mark,
                lo=lo, hi=hi,
            ))

        # 4. Свободные слова: для КАЖДОГО слова объединяем совпадения
        # по материалу, номеру детали/карты и русскому названию способа.
        # Между словами действует И: «ручная 12Х» найдёт способ + марку.
        # Частичную марку с толщиной проверяем в ОДНОЙ позиции шва.
        for word in words:
            matched_ids = material_ids_containing(word)
            text_match = (
                Q(card_no__icontains=word)
                | Q(operation__part__number__icontains=word)
                | Q(operation__part__name__icontains=word)
                | Q(method__name__icontains=word)
                | Q(method__designation__icontains=word)
            )

            # Русские наименования процессов — тоже часть справочника.
            # Не требуем от технолога вводить английские TIG или MIG.
            matched_processes = [
                value for value, label in WeldingMethod.Process.choices
                if word.casefold() in label.casefold()
            ]
            # Короткие международные обозначения распознаём только
            # как отдельные слова: TIG — это группа процесса, а не
            # случайное сочетание букв внутри номера детали или марки.
            alias_process = PROCESS_SEARCH_ALIASES.get(word.casefold())
            if alias_process is not None and alias_process not in matched_processes:
                matched_processes.append(alias_process)

            if matched_processes:
                text_match |= Q(method__process__in=matched_processes)

            if matched_ids:
                # При наличии толщины не допускаем совпадения марки
                # в одной позиции и толщины в другой.
                text_match |= _seam_matches(
                    material_ids=matched_ids, lo=lo, hi=hi,
                )
            queryset = queryset.filter(text_match)

        released = params.get("released", "")
        if released:
            if released == "archived":
                return queryset.filter(is_archived=True)
            if released not in ("0", "1"):
                raise ValidationError({"released": "Ожидается 0, 1 или archived."})
            queryset = queryset.filter(is_released=(released == "1"))

        return queryset

    @action(detail=True, methods=["get"])
    def revisions(self, request, pk=None):
        card = self.get_object()
        cards = self.queryset.filter(operation_id=card.operation_id).order_by("-revision")
        return Response(WeldingCardListSerializer(cards, many=True).data)

    @action(detail=True, methods=["get"], url_path="revision-changes")
    def revision_history(self, request, pk=None):
        card = self.get_object()
        cards = list(self.queryset.filter(operation_id=card.operation_id).select_related(
            "tungsten", "filler", "shield_gas", "backing_gas", "plasma_gas", "flux",
        ).prefetch_related("passes__filler").order_by("revision"))
        labels = {p.code: str(p) for p in EquipmentParameter.objects.all()}
        result = []
        previous = None
        for item, data in zip(cards, WeldingCardListSerializer(cards, many=True).data):
            result.append({**data, "previous_revision": previous.revision if previous else None,
                           "changes": revision_changes(previous, item, labels)})
            previous = item
        return Response(result[::-1])

    @action(detail=True, methods=["post"], url_path="new-revision")
    @transaction.atomic
    def new_revision(self, request, pk=None):
        source = self.get_object()
        Operation.objects.select_for_update().get(pk=source.operation_id)
        cards = WeldingCard.objects.filter(operation_id=source.operation_id)
        source = cards.get(pk=source.pk)
        if not source.is_locked:
            raise ValidationError("Сначала выпустите текущий черновик.")
        draft = cards.filter(is_released=False, is_archived=False).first()
        if draft:
            raise ValidationError("Черновик новой редакции уже существует. Откройте его в истории редакций.")
        latest = cards.order_by("-revision").first()
        if latest.pk != source.pk:
            raise ValidationError("Создавайте редакцию из последней версии карты.")
        if latest.revision >= 32767:
            raise ValidationError("Достигнут предел номера редакции.")
        values = {f.attname: deepcopy(getattr(source, f.attname)) for f in WeldingCard._meta.concrete_fields
                  if not f.primary_key and f.name not in {"created_at", "updated_at", "revision", "is_released", "is_archived", "author", "author_name"}}
        draft = WeldingCard.objects.create(**values, revision=latest.revision + 1, author=request.user)
        WeldPass.objects.bulk_create([
            WeldPass(card=draft, **{f.attname: deepcopy(getattr(p, f.attname)) for f in WeldPass._meta.concrete_fields
                                  if not f.primary_key and f.name != "card"})
            for p in source.passes.all()
        ])
        return Response(WeldingCardSerializer(draft, context=self.get_serializer_context()).data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def perform_destroy(self, instance):
        Operation.objects.select_for_update().get(pk=instance.operation_id)
        instance = WeldingCard.objects.get(pk=instance.pk)
        if instance.is_locked or instance.runs.exists() or instance.passes.filter(runs__isnull=False).exists():
            raise ValidationError("Удалить можно только неиспользованный черновик.")
        instance.delete()

    @action(detail=False, methods=["get"], url_path="material-suggestions")
    def material_suggestions(self, request):
        """Варианты исправления марки для обычного поиска; выбор — за человеком."""
        fragment = request.query_params.get("fragment", "").strip()
        if len(fragment) < 4 or len(fragment) > 100:
            return Response({"suggestions": []})
        return Response({"suggestions": suggest_material_marks(fragment)})

    @action(detail=False, methods=["get"], url_path="mode-preview")
    def mode_preview(self, request):
        """Подходящие карты с их собственными проходами, без смешивания режимов.

        Материал и толщина должны совпадать на ОДНОЙ стороне шва.
        """
        process = request.query_params.get("process", "").strip().lower()
        material = request.query_params.get("material", "").strip()
        thickness_text = request.query_params.get("thickness", "").strip()
        thickness = _thickness(thickness_text, "thickness")

        if (
            process not in WeldingMethod.Process.values
            or not material
            or len(material) > 100
            or thickness is None
            or thickness <= 0
            or thickness > 1000
        ):
            return Response(
                {"detail": "Укажите способ, марку материала и толщину в мм."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Поиск в списке карт уже умеет распознавать «ВНС-16» внутри
        # «06Х15Н6МВФБ (ВНС-16)». Подбор режима обязан использовать ТОТ ЖЕ
        # справочник, иначе одинаковый запрос даёт противоречивые ответы.
        resolved = resolve_material_mark(material)
        if resolved is None:
            return Response({
                "count": 0, "cards": [], "source": None, "passes": [],
                "material_recognized": False,
                "suggested_materials": suggest_material_marks(material),
            })
        material_id, canonical_mark = resolved

        # Не допускаем совпадения марки на одной стороне шва,
        # а толщины — на другой. Для смешанных соединений это критично.
        matching_position = _seam_matches(
            material_id=material_id, lo=thickness, hi=thickness,
        )
        qs = (
            WeldingCard.search_candidates().select_related("method", "equipment")
            .prefetch_related("passes")
            .filter(method__process=process)
            .filter(matching_position)
            .filter(
                Q(passes__current_min__isnull=False)
                | Q(passes__current_max__isnull=False)
                | Q(passes__voltage_min__isnull=False)
                | Q(passes__voltage_max__isnull=False)
            )
            .distinct()
            .order_by("-is_released", "-updated_at", "-id")
        )
        # Отдаём все совпадения. Каждая карта содержит СВОИ проходы:
        # нельзя усреднять токи разных методов, аппаратов или соединений.
        # select_related/prefetch_related выше исключают N+1 запросы.
        cards = []
        for card in qs:
            passes = [
                {
                    "no": weld_pass.no,
                    "current_min": weld_pass.current_min,
                    "current_max": weld_pass.current_max,
                    "voltage_min": weld_pass.voltage_min,
                    "voltage_max": weld_pass.voltage_max,
                    "speed_min": weld_pass.speed_min,
                    "speed_max": weld_pass.speed_max,
                    "wire_speed_min": weld_pass.wire_speed_min,
                    "wire_speed_max": weld_pass.wire_speed_max,
                    "gas_flow_min": weld_pass.gas_flow_min,
                    "gas_flow_max": weld_pass.gas_flow_max,
                }
                for weld_pass in sorted(card.passes.all(), key=lambda item: item.no)
            ]
            cards.append({
                "id": card.id,
                "card_no": card.card_no,
                "revision": card.revision,
                "is_released": card.is_released,
                "method_name": card.method.name,
                "equipment_name": card.equipment.name if card.equipment_id else "",
                "material": canonical_mark,
                "thickness": str(thickness),
                "passes": passes,
            })

        # Старые поля оставлены для совместимости с уже работающими клиентами.
        first = cards[0] if cards else None
        return Response({
            "count": len(cards),
            "material_recognized": True,
            "suggested_materials": [],
            "cards": cards,
            "source": {key: value for key, value in first.items() if key != "passes"} if first else None,
            "passes": first["passes"] if first else [],
        })

    @action(detail=False, methods=["get"], url_path="engineering-analysis")
    def engineering_analysis(self, request):
        """Объяснимый анализ фактических полей карт, без LLM и смешивания методов.

        Выпущенные карты — основа аналитики, черновики лишь перечисляются.
        Возвращает цельный исходный режим и отдельно описательную статистику.
        """
        from .engineering import get_engineering_answer

        process = request.query_params.get("process", "").strip().lower()
        material = request.query_params.get("material", "").strip()
        thickness = _thickness(request.query_params.get("thickness", ""), "thickness")
        method_hint = request.query_params.get("method_hint", "").strip()
        welding_mode = request.query_params.get("welding_mode", "").strip()
        if (process not in WeldingMethod.Process.values or not material
            or len(material) > 100 or thickness is None or thickness <= 0
            or thickness > 1000 or method_hint not in ("", "manual", "mechanized")
            or welding_mode not in ("", "непрерывный", "импульсный")):
            return Response({"detail": "Укажите корректные способ, материал и толщину."},
                            status=status.HTTP_400_BAD_REQUEST)

        resolved = resolve_material_mark(material)
        if resolved is None:
            return Response({
                "found": False, "material_recognized": False,
                "suggested_materials": suggest_material_marks(material),
                "summary": "Марка материала не найдена в справочнике.",
                "source": None, "sources": [], "passes": [],
                "facts": [], "statistics": [], "total_count": 0,
            })
        material_id, canonical = resolved
        qs = (WeldingCard.search_candidates().select_related(
            "method", "equipment", "operation__part", "operation__seam", "geometry__rule__template",
            "operation__seam__material_1", "operation__seam__material_2",
            "filler", "tungsten", "shield_gas", "backing_gas",
            "plasma_gas", "flux",
        ).prefetch_related("passes", "passes__filler")
              .filter(method__process=process)
              .filter(
                  Q(passes__current_min__isnull=False)
                  | Q(passes__current_max__isnull=False)
                  | Q(passes__voltage_min__isnull=False)
                  | Q(passes__voltage_max__isnull=False)
                  | Q(passes__speed_min__isnull=False)
                  | Q(passes__wire_speed_min__isnull=False)
                  | Q(passes__gas_flow_min__isnull=False)
                  | Q(passes__pulse_current__isnull=False)
                  | Q(passes__beam_current__isnull=False)
              )
              .distinct())
        if method_hint == "manual":
            qs = qs.filter(method__name__icontains="ручн")
        elif method_hint == "mechanized":
            qs = qs.filter(method__name__icontains="механиз")
        if welding_mode:
            qs = qs.filter(welding_mode=welding_mode)
        result = get_engineering_answer(qs, material_id=material_id,
                                        material=canonical, thickness=thickness,
                                        process=process)
        result["material_recognized"] = True
        result["suggested_materials"] = []
        return Response(result)

    @action(detail=False, methods=["get"], url_path="engineering-explore")
    def engineering_explore(self, request):
        """Вопросы о конкретных свойствах технологии, даже без способа/толщины.

        Обязательна только точная марка материала: слово «нержавейка» —
        не марка, а отсутствие толщины не повод подбирать её молча.
        """
        from .exploratory import GOALS, explore_cards

        params = request.query_params
        goal = params.get("goal", "").strip()
        process = params.get("process", "").strip().lower()
        material = params.get("material", "").strip()
        raw_thickness = params.get("thickness", "").strip()
        thickness = _thickness(raw_thickness, "thickness")
        method_hint = params.get("method_hint", "").strip()
        welding_mode = params.get("welding_mode", "").strip()
        groove_type = params.get("groove_type", "").strip()
        joint_type = params.get("joint_type", "").strip()
        standard = params.get("standard", "").strip()
        leg_size = params.get("leg_size", "").strip()
        if (goal not in GOALS or not material or len(material) > 100
            or (process and process not in WeldingMethod.Process.values)
            or (thickness is not None and not Decimal("0") < thickness <= Decimal("1000"))
            or method_hint not in ("", "manual", "mechanized")
            or welding_mode not in ("", "непрерывный", "импульсный")
            or len(groove_type) > 50 or len(joint_type) > 50
            or len(standard) > 80 or len(leg_size) > 30):
            return Response({"detail": "Недопустимые условия инженерного запроса."},
                            status=status.HTTP_400_BAD_REQUEST)

        resolved = resolve_material_mark(material)
        if resolved is None:
            return Response({
                "found": False, "material_recognized": False,
                "suggested_materials": suggest_material_marks(material),
                "lead": "Марка материала не найдена в справочнике. Подтвердите обозначение.",
                "findings": [], "examples": [], "limitations": [], "sources_count": 0,
            })
        material_id, canonical = resolved
        qs = (WeldingCard.search_candidates().select_related(
            "method", "equipment", "operation__part", "operation__seam", "geometry__rule__template",
            "operation__seam__material_1", "operation__seam__material_2",
            "filler", "tungsten", "shield_gas", "backing_gas", "plasma_gas", "flux",
        ).prefetch_related("passes", "passes__filler")
              .filter(passes__isnull=False).distinct())
        if process:
            qs = qs.filter(method__process=process)
        if method_hint == "manual":
            qs = qs.filter(method__name__icontains="ручн")
        elif method_hint == "mechanized":
            qs = qs.filter(method__name__icontains="механиз")
        if welding_mode:
            qs = qs.filter(welding_mode=welding_mode)
        result = explore_cards(
            qs, material_id=material_id, material=canonical, goal=goal,
            thickness=thickness, process=process or None,
            groove_type=groove_type or None, joint_type=joint_type or None,
            standard=standard or None, leg_size=leg_size or None,
        )
        result["material_recognized"] = True
        result["suggested_materials"] = []
        return Response(result)

    @action(detail=False, methods=["get"])
    def similar(self, request):
        """Подсказка режимов: что уже применяли на похожем соединении.

        Статистика считается ПО НОМЕРАМ ПРОХОДОВ отдельно. Смешивать
        их в одну кучу нельзя: у корня ток 90-110, у заполнения 140-160,
        и общий диапазон 90-160 бесполезен.

        Параметры: method, material, thickness, tolerance (по умолчанию 2 мм).
        """
        method = request.query_params.get("method")
        material = request.query_params.get("material")
        thickness = _dec(request.query_params.get("thickness"))
        tolerance = _dec(request.query_params.get("tolerance")) or Decimal("2")

        base = WeldingCard.search_candidates().select_related(
            "operation__part", "operation__seam", "method"
        )

        def build(by_process=False):
            qs = base
            if method:
                if by_process:
                    processes = WeldingCard.objects.filter(
                        method_id=method
                    ).values_list("method__process", flat=True)[:1]
                    qs = qs.filter(method__process__in=processes)
                else:
                    qs = qs.filter(method_id=method)
            if material:
                qs = qs.filter(
                    Q(operation__seam__material_1_id=material)
                    | Q(operation__seam__material_2_id=material)
                )
            if thickness is not None:
                lo = thickness - tolerance
                hi = thickness + tolerance
                qs = qs.filter(
                    Q(operation__seam__thickness_1__gte=lo,
                      operation__seam__thickness_1__lte=hi)
                    | Q(operation__seam__thickness_2__gte=lo,
                        operation__seam__thickness_2__lte=hi)
                )
            return qs.distinct()

        qs = build()
        level = "способ"
        if qs.count() < MIN_CARDS and method:
            wider = build(by_process=True)
            if wider.count() > qs.count():
                qs, level = wider, "процесс"

        total = qs.count()
        if total == 0:
            return Response({"count": 0, "level": None, "cards": [], "passes": []})

        # values("no") задаёт группировку по номеру прохода,
        # annotate считает внутри каждой группы
        by_pass = (
            WeldPass.objects.filter(card__in=qs)
            .values("no")
            .annotate(
                current_from=Min("current_min"),
                current_to=Max("current_max"),
                current_avg=Avg("current_min"),
                voltage_from=Min("voltage_min"),
                voltage_to=Max("voltage_max"),
                speed_from=Min("speed_min"),
                speed_to=Max("speed_max"),
                wire_speed_from=Min("wire_speed_min"),
                wire_speed_to=Max("wire_speed_max"),
                gas_flow_from=Min("gas_flow_min"),
                gas_flow_to=Max("gas_flow_max"),
                cards=Count("card", distinct=True),
            )
            .order_by("no")
        )

        return Response(
            {
                "count": total,
                "level": level,
                "cards": WeldingCardListSerializer(qs[:20], many=True).data,
                "passes": list(by_pass),
            }
        )