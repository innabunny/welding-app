"""Добавляет учебные технологические карты для проверки поиска и фильтров.

Разместить: backend/apps/demo/management/commands/seed_search_cards.py

НАЗНАЧЕНИЕ
----------
Отдельная команда для локальной разработки интерфейса «Технологические карты».
Она НЕ имитирует выполненную сварку и НЕ создаёт реальную телеметрию.
Использовать созданные режимы для настоящих сварочных операций НЕЛЬЗЯ:
значения тока, напряжения и скорости условные, а статус «выпущена» нужен
только для проверки фильтра статусов в приложении.

Главное отличие от seed_demo:
  * работает поверх fixtures/seed.json и других имеющихся данных;
  * НЕ использует --reset и ничего не удаляет;
  * повторный запуск с тем же --count не создаёт дубликаты;
  * --refresh дополняет пустые поля собственных карт без выполнений;
  * --groups добавляет 30 сопоставимых карт с отдельной нумерацией;
  * создаёт собственные детали с префиксом QA-SEARCH-, не меняя чужие.

Пример:
  python manage.py seed_search_cards --count 60 --refresh --groups
"""

from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.equipment.models import Equipment, SpeedUnit
from apps.materials.models import FillerMaterial, GasFlux, Material, MaterialPair
from apps.methods.models import WeldingMethod
from apps.technology.models import Operation, Part, SeamSpec
from apps.weldingcards.models import WeldingCard, WeldPass

from apps.demo.search_card_data import gost_butt_dimensions, groove_dimensions, groove_svg


# Специальный префикс помогает сразу увидеть, что документ тестовый.
# Никогда не используем реальные номера карт или чертежей предприятия.
PART_PREFIX = "QA-SEARCH-"
CARD_PREFIX = "QA-TK-"
DEMO_MARKER = "[QA-SEARCH: учебные данные, НЕ для производства]"

# Специально включаем повторяющиеся сочетания материала и толщины:
# это позволяет проверять, что поиск возвращает НЕ только первую карту.
# Значения толщин — миллиметры, выбор способа условный и не означает,
# что такая технология квалифицирована для указанного материала.
EXAMPLES = (
    ("12Х18Н10Т", "8.0", "tig1"),
    ("12Х18Н10Т", "8.0", "tig2"),
    ("12Х18Н10Т", "8.0", "mig"),
    ("12Х18Н10Т", "6.0", "tig1"),
    ("12Х18Н10Т", "10.0", "tig3"),
    ("12Х18Н10Т", "12.0", "plasma"),
    ("ВТ1-0", "4.0", "tig1"),
    ("ВТ1-0", "4.0", "tig2"),
    ("ВТ1-0", "2.0", "tig4"),
    ("03Х12Н10МТР (ВНС-25)", "2.0", "tig1"),
    ("03Х12Н10МТР (ВНС-25)", "4.0", "mig"),
    ("03Х12Н9К4МЛ", "6.0", "tig3"),
)

# Разные толщины нужны для проверки диапазонов «от / до».
THICKNESSES = tuple(map(Decimal, (
    "0.8", "1.0", "1.5", "2.0", "2.5", "3.0", "4.0", "5.0",
    "6.0", "8.0", "10.0", "12.0", "16.0", "20.0",
)))

# При отсутствии отдельного вида в БД пропускаем его и используем
# доступные способы. Команда не добавляет справочники самостоятельно.
METHOD_IDS = ("tig1", "tig2", "tig3", "tig4", "mig", "plasma", "ebw", "diff")
JOINT_TYPES = ("Стыковое", "Угловое", "Тавровое")
# Новая серия: пять документов с одинаковыми условиями, но разными режимами.
# Номера старой серии сохраняются; 301–330 — целевые группы поиска.
GROUPS = (
    ("06Х15Н6МВФБ (ВНС-16)", "8", "tig1"),
    ("06Х15Н6МВФБ (ВНС-16)", "8", "tig2"),
    ("06Х15Н6МВФБ (ВНС-16)", "8", "tig3"),
    ("12Х18Н10Т", "12", "tig2"),
    ("12Х18Н10Т", "8", "mig"),
    ("12Х18Н10Т", "8", "tig2"),
)


class Command(BaseCommand):
    help = (
        "Добавить учебные карты для поиска без удаления данных; "
        "можно запускать повторно"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--count", type=int, default=60,
            help="Сколько учебных карт должно существовать после запуска (1–300)",
        )

        parser.add_argument("--groups", action="store_true",
                            help="Добавить 30 карт в шести сопоставимых группах (0301–0330)")
        parser.add_argument("--refresh", action="store_true",
                            help="Дополнить пустые поля ранее созданных QA-карт")

    def handle(self, *args, count, refresh=False, groups=False, **options):
        if count < 1 or count > 300:
            raise CommandError("Параметр --count должен находиться в диапазоне 1–300")

        materials = list(Material.objects.order_by("pk"))
        methods = {
            method.pk: method
            for method in WeldingMethod.objects.filter(pk__in=METHOD_IDS)
        }
        if not materials or not methods:
            raise CommandError(
                "Не найдены материалы/способы сварки. Сначала загрузите "
                "справочники: python manage.py loaddata fixtures/seed.json"
            )

        # Все связи выбираем из существующих справочников: не создаём
        # искусственные марки материалов и не подменяем модели проекта.
        materials_by_mark = {mat.marka: mat for mat in materials}
        equipment_by_method = {}
        for equipment in Equipment.objects.order_by("pk"):
            equipment_by_method.setdefault(equipment.method_id, []).append(equipment)

        new_cards = 0
        old_cards = 0
        refreshed = 0
        created_ids = set()
        # Одна транзакция: при ошибке не остаются «полудетали» без карты.
        indices = list(range(1, count + 1))
        if groups:
            indices.extend(range(301, 331))
        with transaction.atomic():
            for index in indices:
                data = self._scenario(index, materials, materials_by_mark, methods)
                created = self._create_if_absent(index, data, equipment_by_method)
                if created:
                    new_cards += 1
                    card = WeldingCard.objects.get(
                        operation__part__number=f"{PART_PREFIX}{index:04d}",
                        operation__number="010", card_no=f"{CARD_PREFIX}{index:04d}")
                    self._enrich(card, index)
                    created_ids.add(card.pk)
                else:
                    old_cards += 1
            if refresh:
                # Все собственные серии, включая созданные ранее с отдельным
                # префиксом (например, ВНС-16), независимо от --count.
                candidates = WeldingCard.objects.filter(
                    operation__part__number__startswith=PART_PREFIX,
                    operation__part__note=DEMO_MARKER,
                    operation__number="010", card_no__startswith=CARD_PREFIX,
                ).select_related("operation__part", "operation__seam", "method", "equipment")
                for card in candidates:
                    if card.pk in created_ids:
                        continue
                    suffix = card.operation.part.number[len(PART_PREFIX):]
                    if card.card_no != CARD_PREFIX + suffix:
                        continue
                    number = suffix.rsplit("-", 1)[-1]
                    if not number.isdecimal() or not isinstance(card.extra, dict):
                        continue
                    if not card.extra.get("demo") or not card.extra.get("not_for_production"):
                        continue
                    if card.runs.exists() or card.passes.filter(runs__isnull=False).exists():
                        self.stdout.write(self.style.WARNING(f"Пропущена {card.card_no}: есть фактические выполнения"))
                        continue
                    self._enrich(card, int(number))
                    refreshed += 1

        total = WeldingCard.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f"Готово: создано {new_cards} учебных карт; "
            f"ранее существовали {old_cards}, обработано при --refresh {refreshed}; всего карт в базе {total}."
        ))
        self.stdout.write(
            "Новые карты помечены QA-TK-..., детали — QA-SEARCH-... . "
            "Исходные карты и другие записи не удалялись."
        )

    @staticmethod
    def _scenario(index, materials, materials_by_mark, methods):
        """Готовим воспроизводимый набор данных без случайных значений.

        Первые сценарии специально подходят для ручных проверок:
        несколько карт по 12Х18Н10Т/8 мм, несколько — по ВТ1-0/4 мм.
        Остальные варьируют материал, толщину, способ и геометрию.
        """
        if 301 <= index <= 330:
            mark, thickness, method_id = GROUPS[(index - 301) // 5]
            if mark not in materials_by_mark or method_id not in methods:
                raise CommandError(f"Для целевой группы отсутствует {mark} или {method_id}")
            material = materials_by_mark[mark]
            return dict(material_1=material, material_2=material,
                        thickness_1=Decimal(thickness), thickness_2=Decimal(thickness),
                        method=methods[method_id], joint_type="Стыковое",
                        is_released=True, is_pulse=method_id == "tig3", is_ring=method_id == "tig3")
        if index <= len(EXAMPLES):
            mark, thickness, method_id = EXAMPLES[index - 1]
            material = materials_by_mark.get(mark) or materials[(index - 1) % len(materials)]
            method = methods.get(method_id) or list(methods.values())[(index - 1) % len(methods)]
            t1 = Decimal(thickness)
        else:
            material = materials[((index - 1) * 5) % len(materials)]
            method = methods.get(METHOD_IDS[(index - 1) % len(METHOD_IDS)])
            if method is None:
                method = list(methods.values())[(index - 1) % len(methods)]
            t1 = THICKNESSES[((index - 1) * 3) % len(THICKNESSES)]

        # У части швов материалы разные, и толщины позиций различаются:
        # это проверяет, не склеивает ли фильтр материал первой позиции
        # с толщиной второй. Комбинации условны и не являются WPS.
        mixed = index % 11 == 0 and len(materials) > 1
        other_material = materials[(materials.index(material) + 1) % len(materials)] if mixed else material
        t2 = t1 + Decimal("1.5") if mixed else t1
        return {
            "material_1": material,
            "material_2": other_material,
            "thickness_1": t1,
            "thickness_2": t2,
            "method": method,
            "joint_type": JOINT_TYPES[(index - 1) % len(JOINT_TYPES)],
            "is_released": index % 4 != 0,  # 25% — черновики для фильтра
            "is_pulse": index % 5 == 0,
            "is_ring": index % 3 == 0,
        }

    @staticmethod
    def _create_if_absent(index, data, equipment_by_method):
        """Создаём отдельную цепочку Part→SeamSpec→Operation→Card.

        У карты OneToOne на Operation, поэтому нельзя просто создавать
        ещё одну WeldingCard для уже существующей операции из seed.json.
        Мы заводим учебную операцию вместе с отдельной учебной деталью.
        """
        part_no = f"{PART_PREFIX}{index:04d}"
        card_no = f"{CARD_PREFIX}{index:04d}"
        part, created = Part.objects.get_or_create(
            number=part_no,
            defaults={
                "name": f"Учебная деталь поиска №{index:04d} (НЕ для производства)",
                "note": DEMO_MARKER,
                "is_active": True,
            },
        )
        # Если чужая запись случайно заняла зарезервированный номер,
        # ничего в ней не меняем и прерываем транзакцию.
        if not created and part.note != DEMO_MARKER:
            raise CommandError(f"Конфликт номера {part_no}: существует неучебная деталь")

        seam, _ = SeamSpec.objects.get_or_create(
            part=part,
            number="1",
            defaults={
                "joint_type": data["joint_type"],
                "material_1": data["material_1"],
                "material_2": data["material_2"],
                "thickness_1": data["thickness_1"],
                "thickness_2": data["thickness_2"],
                "seam_type": "кольцевой" if data["is_ring"] else "прямой",
                "seam_diameter": Decimal("120.0") if data["is_ring"] else None,
                "seam_length": Decimal("375.0") if data["is_ring"] else Decimal("180.0"),
            },
        )
        operation, _ = Operation.objects.get_or_create(
            part=part,
            number="010",
            defaults={
                "seam": seam,
                "name": "Учебная операция сварки (НЕ для производства)",
                "order": 10,
                "required_controls": ["ВИК"],
            },
        )

        # В рамках собственной тестовой серии не перезаписываем уже
        # существующие карты: повторный запуск должен быть безопасным.
        if WeldingCard.objects.filter(operation=operation).exists():
            existing = WeldingCard.objects.get(operation=operation)
            if existing.card_no != card_no:
                raise CommandError(f"Операция {operation.pk} занята картой {existing.card_no}")
            return False
        if WeldingCard.objects.filter(card_no=card_no).exists():
            raise CommandError(f"Номер {card_no} уже используется чужой картой")

        equipment_list = equipment_by_method.get(data["method"].pk, [])
        equipment = equipment_list[(0 if 301 <= index <= 330 else index) % len(equipment_list)] if equipment_list else None
        # Импульсный режим допустим только там, где он поддерживается.
        pulse = bool(data["is_pulse"] and equipment and equipment.has_pulse)
        card = WeldingCard.objects.create(
            operation=operation,
            card_no=card_no,
            method=data["method"],
            equipment=equipment,
            welding_mode=(WeldingCard.WeldingMode.PULSE if pulse
                          else WeldingCard.WeldingMode.CONTINUOUS),
            is_released=data["is_released"],
            author_name="Демо-данные (не документ)",
            revision=1,
            extra={"demo": True, "not_for_production": True},
        )

        # Условные диапазоны нужны только для тестирования отображения,
        # сортировки и подбора похожих карт. Они НЕ являются техническими
        # рекомендациями и не могут использоваться для сварки.
        thickness = data["thickness_1"]
        pass_count = 1 if thickness <= Decimal("2") else 2 if thickness <= Decimal("6") else 3
        for number in range(1, pass_count + 1):
            current = Decimal("35") + thickness * Decimal("7") + number * Decimal("10")
            voltage = Decimal("9") + thickness * Decimal("0.3")
            if 301 <= index <= 330:
                current += Decimal((index - 301) % 5 - 2) * 2
                voltage += Decimal((index - 301) % 5 - 2) / 10
            WeldPass.objects.create(
                card=card,
                no=number,
                current_min=current.quantize(Decimal("0.1")),
                current_max=(current + Decimal("12")).quantize(Decimal("0.1")),
                voltage_min=voltage.quantize(Decimal("0.1")),
                voltage_max=(voltage + Decimal("2")).quantize(Decimal("0.1")),
            )
        return True


    @staticmethod
    def _fill(obj, **values):
        """Не затираем вручную заполненные данные при --refresh."""
        for key, value in values.items():
            if value is None or getattr(obj, key) not in (None, ""):
                continue
            # Не подставляем FK, противоречащий уже записанному снимку.
            if key in {"filler", "tungsten", "shield_gas", "backing_gas", "plasma_gas", "flux"} and getattr(obj, key + "_text", ""):
                continue
            setattr(obj, key, value)

    @classmethod
    def _enrich(cls, card, index):
        D = Decimal
        seam = card.operation.seam
        method = card.method_id
        process = card.method.process
        grouped = 301 <= index <= 330
        variant = (index - 301) // 5 if grouped else index
        arc = process in {"tig", "mig", "plasma"}
        gas_arc = arc and method != "tig4"
        cls._fill(seam, pos_1="1", pos_2="2",
                  mass_1=(seam.thickness_1 or D(1))*D("0.12"),
                  mass_2=(seam.thickness_2 or D(1))*D("0.15"))
        seam.save()
        wires = FillerMaterial.objects.filter(kind=FillerMaterial.Kind.WIRE).order_by("marka", "diameter", "pk")
        pair = None
        if seam.material_1_id and seam.material_2_id:
            a, b = sorted((seam.material_1_id, seam.material_2_id))
            pair = MaterialPair.objects.filter(material_1_id=a, material_2_id=b).first()
        available = list(pair.fillers.filter(kind=FillerMaterial.Kind.WIRE).order_by("marka", "diameter", "pk")) if pair else []
        if not available:
            # Условный выбор для проверки интерфейса только из существующего
            # справочника; не создаёт и не изменяет допустимые MaterialPair.
            marks = [m.marka for m in (seam.material_1, seam.material_2) if m]
            if marks and all(m == "12Х18Н10Т" for m in marks):
                available = list(wires.filter(marka__in=["Св-04Х19Н11М3", "Св-08Х20Н9Г7Т"]))
            elif any("ВНС-16" in m or "ВНС-25" in m for m in marks):
                available = list(wires.filter(marka__in=["Св-06Х15Н60М15", "ВНС-25"]))
            elif len(marks) == 2 and all(m.group_id and m.group.code == "Стали и никелевые сплавы" for m in (seam.material_1, seam.material_2)):
                available = list(wires)
            else:
                available = list(wires.filter(marka__in=marks))
        # Отдельные TIG-карты без присадки для отрицательных сценариев.
        use_wire = arc and bool(available) and not (process == "tig" and not grouped and index % 7 == 0)
        if use_wire:
            cls._fill(card, filler=available[variant % len(available)])
        if arc and process != "mig":
            electrodes = list(FillerMaterial.objects.filter(kind=FillerMaterial.Kind.TUNGSTEN).order_by("marka", "diameter", "pk"))
            if electrodes:
                cls._fill(card, tungsten=electrodes[variant % len(electrodes)])
        gases = list(GasFlux.objects.filter(kind=GasFlux.Kind.GAS).order_by("value", "pk"))
        argon = next((gas for gas in gases if "аргон" in gas.value.lower()), None)
        if gas_arc and argon:
            cls._fill(card, shield_gas=argon, backing_gas=argon)
        if method == "plasma":
            cls._fill(card, plasma_gas=argon, plasma_nozzle_d=D("2.5"))
        if method in {"tig2", "tig3"}:
            flux = pair.fluxes.order_by("pk").first() if pair else None
            if not flux and not grouped and index % 4 == 0:
                flux = GasFlux.objects.filter(kind=GasFlux.Kind.FLUX).order_by("pk").first()
            cls._fill(card, flux=flux)
        cls._fill(card, heat_treatment="Не предусмотрена" if grouped or index % 4 else "Отпуск (условный)")
        extra = dict(card.extra or {})
        defaults = {}
        if arc or method == "ebw":
            defaults["position"] = "Нижнее"
        if method in {"tig2", "tig3", "plasma"}:
            defaults["electrode_angle"] = "60"
        if gas_arc:
            defaults["nozzle"] = "10"
        if method in {"tig2", "tig3", "mig"}:
            defaults["stickout"] = "5" if process == "tig" else "12"
        if method in {"tig2", "mig", "plasma"}:
            defaults["offset"] = "0.5"
        if method == "plasma":
            defaults["plasma_mode"] = "Проникающий"
        if method in {"tig4", "diff"}:
            defaults.update(env_welding="Аргон" if method == "tig4" else "Вакуум",
                            env_cooling="Аргон" if method == "tig4" else "Вакуум")
        if method in {"ebw", "diff"}:
            defaults["vacuum"] = "0.01"
        if method == "ebw":
            defaults.update(focus_distance="150", accel_voltage="60", sweep="Круговая")
        params = list(card.equipment.parameters.all()) if card.equipment_id else []
        for param in params:
            if param.level == "card" and param.code == "cyclogram":
                defaults[param.code] = "Нарастание 2 с; спад 3 с"
        for key, value in defaults.items():
            extra.setdefault(key, value)
        card.extra = extra
        if seam.joint_type == "Стыковое" and seam.thickness_1 and seam.thickness_2 and arc:
            if not card.groove_type:
                # ГОСТ распространяется на стали и никелевые/железоникелевые
                # сплавы. Для других материалов и неподдержанных соединений
                # сохраняем обычную условную геометрию без ссылки на ГОСТ.
                steel = all(m and m.group_id and m.group.code == "Стали и никелевые сплавы"
                            for m in (seam.material_1, seam.material_2))
                has_wire = bool(card.filler_id or card.filler_text or
                                card.passes.filter(filler__isnull=False).exists() or
                                card.passes.exclude(filler_text="").exists())
                inert = bool(card.shield_gas_id and "аргон" in card.shield_gas.value.lower()
                             and not any(word in card.shield_gas.value.lower()
                                         for word in ("смесь", "co2", "со2", "углекисл", "+")))
                gost_method = ("ИНп" if has_wire else "ИН") if method in {"tig1", "tig2", "tig3"} and inert else (
                    "ИП" if process == "mig" and inert and has_wire else None)
                reference = gost_butt_dimensions(seam.thickness_1, seam.thickness_2, gost_method) if steel else None
                if reference and all(getattr(card, key) is None for key in reference[0] if key != "groove_type") and not card.groove_svg:
                    values, origin = reference
                    cls._fill(card, **values)
                    card.extra = {**card.extra, "groove_reference": origin}
                else:
                    cls._fill(card, **groove_dimensions(seam.thickness_1, seam.thickness_2))
            if card.groove_type in {"I", "V"}:
                defaults = groove_dimensions(seam.thickness_1, seam.thickness_2, card.groove_type)
                cls._fill(card, **defaults)
                values = {key: getattr(card, key) for key in defaults}
                if all(value is not None for value in values.values()) and not card.groove_svg:
                    card.groove_svg = groove_svg(seam.thickness_1, seam.thickness_2, values)
        card.save()
        units = list(card.equipment.speed_units.order_by("code")) if card.equipment_id else []
        unit = next((u for u in units if u.is_angular and seam.seam_diameter), None)
        unit = unit or next((u for u in units if not u.is_angular), None)
        if not units and not card.equipment_id:
            unit = SpeedUnit.objects.filter(code="m_per_h").first()
        for row in card.passes.all():
            n = row.no
            if arc or process == "ebw":
                if not row.speed_unit_id and row.speed_raw_min is None and row.speed_raw_max is None and row.speed_min is None and row.speed_max is None:
                    if unit and unit.to_m_per_h:
                        factor = unit.to_canonical(D(1), seam.seam_diameter)
                        if factor and factor > 0:
                            center = D(10+n) + (D((index-301)%5-2)/2 if grouped else D(0))
                            row.speed_unit = unit
                            row.speed_raw_min = ((center-D(1))/factor).quantize(D("0.001"))
                            row.speed_raw_max = ((center+D(1))/factor).quantize(D("0.001"))
                            row.speed_required = method not in {"tig1", "tig4"}
            if row.filler_id or (card.filler_id and not row.filler_text):
                filler = row.filler or card.filler
                # Проверяем также переопределение присадки на отдельном проходе.
                if not grouped and method in {"tig1", "tig2", "tig3"} and n == 2 and index % 4 == 0 and not row.filler_id and not row.filler_text and row.filler_diameter is None:
                    alternative = next((w for w in available if w.pk != filler.pk), None)
                    if alternative:
                        row.filler = filler = alternative
                cls._fill(row, filler_diameter=filler.diameter)
                if method in {"tig2", "tig3", "mig", "plasma"}:
                    cls._fill(row, wire_speed_min=D("1.2")+D(n)/10,
                              wire_speed_max=D("1.8")+D(n)/10)
            if card.shield_gas_id or method == "tig4":
                cls._fill(row, gas_flow_min=D(8+n), gas_flow_max=D(12+n))
            if card.backing_gas_id:
                cls._fill(row, backing_flow_min=D(3), backing_flow_max=D(5))
            if card.plasma_gas_id:
                cls._fill(row, plasma_flow_min=D("0.8"), plasma_flow_max=D("1.2"))
            if card.welding_mode == WeldingCard.WeldingMode.PULSE and row.current_min is not None and row.current_max is not None:
                mean = (row.current_min+row.current_max)/2
                cls._fill(row, pulse_current=(mean*D("1.5")).quantize(D("0.1")),
                          pause_current=(mean*D("0.5")).quantize(D("0.1")),
                          pulse_time=D("0.5"), pause_time=D("0.5"))
            if method == "ebw":
                cls._fill(row, beam_current=D(20+n))
            pass_extra = dict(row.extra or {})
            values = {}
            if method == "mig":
                values["voltage_start"] = "18"
            if method in {"tig2", "tig3"} and card.welding_mode == WeldingCard.WeldingMode.PULSE:
                values["arc_gap"] = "2"
            if method == "ebw":
                values["focus_current"] = "320"
            if method == "diff":
                values.update(temperature="850", pressure="5", hold_time="30")
            for param in params:
                if param.level == "pass" and param.code in {"osc_amplitude", "osc_speed", "dwell_time"}:
                    values[param.code] = {"osc_amplitude":"2", "osc_speed":"4", "dwell_time":"0.3"}[param.code]
            for key, value in values.items():
                pass_extra.setdefault(key, value)
            row.extra = pass_extra
            row.save()
