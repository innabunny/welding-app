"""Регрессионные тесты поиска технологических карт.

Сценарии взяты из реального интерфейса CardsPage:
- строка поиска с маркой стали и толщиной;
- поиск по номеру детали;
- расширенные фильтры, передаваемые в snake_case;
- материалы и толщины двух позиций одного шва;
- ошибочные значения фильтров.

Тесты создают собственные записи в тестовой БД. Настоящие производственные
данные и fixtures/seed.json для их запуска не требуются.
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.equipment.models import Equipment
from apps.materials.models import Material
from apps.methods.models import WeldingMethod
from apps.technology.models import Operation, Part, SeamSpec
from apps.technology.search import parse_query

from .models import WeldingCard


class SearchParserTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        Material.objects.create(marka="12Х18Н10Т")
        Material.objects.create(marka="ВТ1-0")
        Material.objects.create(marka="03Х12Н10МТР (ВНС-25)")

    def test_digits_in_material_mark_are_not_thickness(self):
        parsed = parse_query("12Х18Н10Т")
        self.assertEqual(parsed, {"material": "12Х18Н10Т"})

    def test_material_and_thickness_with_unit(self):
        parsed = parse_query("12Х18Н10Т 8 мм")
        self.assertEqual(parsed["material"], "12Х18Н10Т")
        self.assertEqual(parsed["thickness_min"], Decimal("8"))
        self.assertEqual(parsed["thickness_max"], Decimal("8"))

    def test_material_and_bare_thickness(self):
        parsed = parse_query("12Х18Н10Т 8")
        self.assertEqual(parsed["thickness_min"], Decimal("8"))

    def test_range_with_decimal_comma(self):
        parsed = parse_query("толщина от 4,5 до 6 мм")
        self.assertEqual(parsed["thickness_min"], Decimal("4.5"))
        self.assertEqual(parsed["thickness_max"], Decimal("6"))

    def test_dash_range(self):
        parsed = parse_query("8-10 мм")
        self.assertEqual(parsed["thickness_min"], Decimal("8"))
        self.assertEqual(parsed["thickness_max"], Decimal("10"))

    def test_material_without_parenthetical_alias(self):
        # В справочнике полная строка, а пользователь вводит только марку.
        parsed = parse_query("03Х12Н10МТР 2 мм")
        self.assertEqual(parsed["material"], "03Х12Н10МТР (ВНС-25)")
        self.assertEqual(parsed["thickness_min"], Decimal("2"))

    def test_material_by_parenthetical_name(self):
        parsed = parse_query("ВНС-25 2 мм")
        self.assertEqual(parsed["material"], "03Х12Н10МТР (ВНС-25)")
        self.assertEqual(parsed["thickness_max"], Decimal("2"))

    def test_latin_lookalikes_in_cyrillic_mark(self):
        # Русские Х, Н и Т можно случайно ввести латинскими X, H и T.
        parsed = parse_query("12X18H10T 8 mm")
        self.assertEqual(parsed["material"], "12Х18Н10Т")
        self.assertEqual(parsed["thickness_min"], Decimal("8"))

    def test_unknown_mark_not_replaced_by_similar_mark(self):
        self.assertNotIn("material", parse_query("12Х18Н10П"))

    def test_part_number_is_not_thickness(self):
        self.assertEqual(parse_query("деталь АБВ-123"), {})

    def test_range_without_unit(self):
        self.assertEqual(parse_query("2-10"), {
            "thickness_min": Decimal("2"),
            "thickness_max": Decimal("10"),
        })

    def test_number_in_part_code_not_a_range(self):
        self.assertEqual(parse_query("АБВ-123-45"), {})
        self.assertEqual(parse_query("ВТ1-0"), {"material": "ВТ1-0"})


class WeldingCardSearchApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.steel = Material.objects.create(marka="12Х18Н10Т")
        cls.titanium = Material.objects.create(marka="ВТ1-0")
        cls.vns25 = Material.objects.create(marka="03Х12Н10МТР (ВНС-25)")
        cls.tig = WeldingMethod.objects.create(
            id="tig1", name="Ручная аргонодуговая сварка неплавящимся электродом", process="tig"
        )
        cls.mig = WeldingMethod.objects.create(
            id="mig1", name="Полуавтоматическая", process="mig"
        )
        cls.ewm = Equipment.objects.create(name="EWM Tetrix", method=cls.tig)

        def make_card(number, mat1, mat2, t1, t2, method, *, released=False, equipment=None):
            part = Part.objects.create(number=number, name=f"Деталь {number}")
            seam = SeamSpec.objects.create(
                part=part, number="1", material_1=mat1, material_2=mat2,
                thickness_1=Decimal(t1), thickness_2=Decimal(t2),
            )
            operation = Operation.objects.create(part=part, seam=seam, number="10")
            return WeldingCard.objects.create(
                operation=operation, card_no=f"CARD-{number}", method=method,
                equipment=equipment, is_released=released,
            )

        cls.steel_8 = make_card(
            "АБВ-123", cls.steel, cls.steel, "8", "10", cls.tig,
            released=True, equipment=cls.ewm,
        )
        cls.steel_2_8 = make_card(
            "АБВ-200", cls.steel, cls.steel, "2", "8", cls.tig,
            equipment=cls.ewm,
        )
        cls.titanium_4 = make_card(
            "ТИТ-44", cls.titanium, cls.titanium, "4", "4", cls.mig,
        )
        # Сталь толщиной 2 мм + титан толщиной 8 мм.
        # Запрос «сталь 8 мм» НЕ должен считать чужую толщину подходящей.
        cls.mixed = make_card(
            "СМЕШ-20", cls.steel, cls.titanium, "2", "8", cls.tig,
            equipment=cls.ewm,
        )

        cls.vns_card = make_card(
            "ВНС-25", cls.vns25, cls.vns25, "2", "2", cls.tig,
        )

        cls.user = get_user_model().objects.create_user(
            username="search_test_technologist", role="technologist"
        )

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def cards(self, **params):
        response = self.client.get(reverse("welding-card-list"), params)
        self.assertEqual(response.status_code, 200, response.data)
        return {row["id"] for row in response.data}

    def test_material_and_thickness_same_side(self):
        found = self.cards(search="12Х18Н10Т 8 мм")
        self.assertEqual(found, {self.steel_8.id, self.steel_2_8.id})
        self.assertNotIn(self.mixed.id, found)

    def test_search_mark_without_bracketed_alias(self):
        # Ищем по сокращённой марке, хотя в БД есть «(ВНС-25)».
        self.assertEqual(
            self.cards(search="03Х12Н10МТР 2 мм"), {self.vns_card.id}
        )

    def test_search_mark_by_alias(self):
        self.assertEqual(self.cards(search="ВНС-25"), {self.vns_card.id})

    def test_search_mark_with_latin_letters(self):
        self.assertEqual(
            self.cards(search="12X18H10T 8 mm"), {self.steel_8.id, self.steel_2_8.id}
        )

    def test_partial_material_matches_all_variants(self):
        # Пользователь вводит начало марки, не её полный вариант.
        self.assertEqual(
            self.cards(search="12Х"),
            {self.steel_8.id, self.steel_2_8.id, self.mixed.id},
        )
        self.assertEqual(
            self.cards(search="12х"),
            {self.steel_8.id, self.steel_2_8.id, self.mixed.id},
        )

    def test_partial_material_latin_lookalikes(self):
        self.assertEqual(self.cards(search="12X18H"),
                         {self.steel_8.id, self.steel_2_8.id, self.mixed.id})

    def test_partial_material_and_thickness_same_position(self):
        self.assertEqual(self.cards(search="12Х 8 мм"),
                         {self.steel_8.id, self.steel_2_8.id})

    def test_russian_welding_method_name(self):
        self.assertEqual(self.cards(search="ручная"),
                         {self.steel_8.id, self.steel_2_8.id, self.mixed.id, self.vns_card.id})
        self.assertEqual(self.cards(search="аргонодуговая"),
                         {self.steel_8.id, self.steel_2_8.id, self.mixed.id, self.vns_card.id})
        self.assertEqual(self.cards(search="ручная 12Х 8 мм"),
                         {self.steel_8.id, self.steel_2_8.id})

    def test_tig_international_aliases(self):
        """TIG, WIG и GTAW — синонимы группы процесса, не конкретного РИН."""
        tig_cards = {
            self.steel_8.id, self.steel_2_8.id, self.mixed.id, self.vns_card.id,
        }
        for alias in ("TIG", "tig", "WiG", "GTAW"):
            with self.subTest(alias=alias):
                self.assertEqual(self.cards(search=alias), tig_cards)

    def test_international_alias_with_material_thickness(self):
        """Английское обозначение совмещается с маркой и толщиной."""
        self.assertEqual(
            self.cards(search="TIG 12Х18Н10Т 8 мм"),
            {self.steel_8.id, self.steel_2_8.id},
        )
        self.assertEqual(
            self.cards(search="GTAW 12X18H10T 8 mm"),
            {self.steel_8.id, self.steel_2_8.id},
        )

    def test_mig_family_aliases(self):
        """MAG здесь ищет общую группу процесса, а не вид защитного газа."""
        for alias in ("MIG", "mag", "GMAW", "MIG/MAG"):
            with self.subTest(alias=alias):
                self.assertEqual(self.cards(search=alias), {self.titanium_4.id})

    def test_alias_respects_advanced_method_filters(self):
        """Свободный поиск не отменяет точный выбор способа в фильтре."""
        self.assertEqual(
            self.cards(search="TIG", method=self.tig.id, released="1"),
            {self.steel_8.id},
        )
        self.assertEqual(self.cards(search="TIG", method=self.mig.id), set())

    def test_alias_not_a_substring_of_arbitrary_word(self):
        """Слово с вкраплением TIG не распознаётся как процесс."""
        self.assertEqual(self.cards(search="NOTIG123"), set())

    def test_thickness_word_does_not_block_results(self):
        self.assertEqual(self.cards(search="толщина от 4 до 8 мм"),
                         {self.steel_8.id, self.steel_2_8.id, self.titanium_4.id,
                          self.mixed.id})

    def test_range_without_mm(self):
        self.assertEqual(self.cards(search="2-10"),
                         {self.steel_8.id, self.steel_2_8.id, self.titanium_4.id,
                          self.mixed.id, self.vns_card.id})
        self.assertEqual(self.cards(search="2-10 мм"), self.cards(search="2-10"))

    def test_unknown_search_does_not_return_all(self):
        self.assertEqual(self.cards(search="неизвестный_материал"), set())

    def test_search_part_number(self):
        self.assertEqual(self.cards(search="деталь АБВ-123"), {self.steel_8.id})

    def test_filter_by_part_id(self):
        self.assertEqual(
            self.cards(part=str(self.steel_8.operation.part_id)),
            {self.steel_8.id},
        )

    def test_advanced_material_thickness_filters(self):
        found = self.cards(
            material=str(self.steel.id), thickness_from="8", thickness_to="8",
        )
        self.assertEqual(found, {self.steel_8.id, self.steel_2_8.id})

    def test_advanced_filter_process_method_equipment_and_release(self):
        self.assertEqual(self.cards(process="mig"), {self.titanium_4.id})
        self.assertEqual(self.cards(method="tig1", released="1"), {self.steel_8.id})
        self.assertEqual(self.cards(equipment=str(self.ewm.id), released="0"),
                         {self.steel_2_8.id, self.mixed.id})

    def test_combining_search_with_advanced_filter(self):
        self.assertEqual(self.cards(search="12Х18Н10Т", released="1"), {self.steel_8.id})
        # Толщина титановой позиции в смешанном шве не должна считаться
        # толщиной стали, даже если материал указан только в строке поиска.
        self.assertEqual(
            self.cards(search="12Х18Н10Т", thickness_from="8", thickness_to="8"),
            {self.steel_8.id, self.steel_2_8.id},
        )
        self.assertEqual(self.cards(search="8 мм", thickness_from="10"), set())

    def test_invalid_filters_return_400_not_500(self):
        for params in (
            {"part": "bad"},
            {"process": "unknown"},
            {"thickness_from": "not-a-number"},
            {"thickness_from": "10", "thickness_to": "2"},
            {"released": "maybe"},
        ):
            with self.subTest(params=params):
                response = self.client.get(reverse("welding-card-list"), params)
                self.assertEqual(response.status_code, 400)
