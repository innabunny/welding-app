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
  * создаёт собственные детали с префиксом QA-SEARCH-, не меняя чужие.

Пример:
  python manage.py seed_search_cards --count 60
"""

from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.equipment.models import Equipment
from apps.materials.models import Material
from apps.methods.models import WeldingMethod
from apps.technology.models import Operation, Part, SeamSpec
from apps.weldingcards.models import WeldingCard, WeldPass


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

    def handle(self, *args, count, **options):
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
        # Одна транзакция: при ошибке не остаются «полудетали» без карты.
        with transaction.atomic():
            for index in range(1, count + 1):
                data = self._scenario(index, materials, materials_by_mark, methods)
                created = self._create_if_absent(index, data, equipment_by_method)
                if created:
                    new_cards += 1
                else:
                    old_cards += 1

        total = WeldingCard.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f"Готово: создано {new_cards} учебных карт; "
            f"ранее существовали {old_cards}; всего карт в базе {total}."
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
        equipment = equipment_list[index % len(equipment_list)] if equipment_list else None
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
            WeldPass.objects.create(
                card=card,
                no=number,
                current_min=current.quantize(Decimal("0.1")),
                current_max=(current + Decimal("12")).quantize(Decimal("0.1")),
                voltage_min=voltage.quantize(Decimal("0.1")),
                voltage_max=(voltage + Decimal("2")).quantize(Decimal("0.1")),
            )
        return True
