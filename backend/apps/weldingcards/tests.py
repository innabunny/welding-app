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

from .models import WeldPass, WeldingCard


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


class ModePreviewTests(APITestCase):
    """Режимы строго из выбранной карты, без смешивания сторон шва."""

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="mode_preview_test", role="technologist"
        )
        cls.steel = Material.objects.create(marka="MODE-СТАЛЬ")
        cls.titanium = Material.objects.create(marka="MODE-ТИТАН")
        method = WeldingMethod.objects.create(
            id="mode-tig", name="Тестовый TIG", process="tig"
        )
        part = Part.objects.create(number="MODE-01", name="Тест подбора")
        seam = SeamSpec.objects.create(
            part=part, number="1", material_1=cls.steel,
            thickness_1=Decimal("8"),
        )
        operation = Operation.objects.create(part=part, seam=seam, number="010")
        cls.card = WeldingCard.objects.create(
            operation=operation, method=method, card_no="TEST-MODE", is_released=True,
        )
        WeldPass.objects.create(
            card=cls.card, no=1,
            current_min=Decimal("90"), current_max=Decimal("110"),
            voltage_min=Decimal("11"), voltage_max=Decimal("13"),
        )
        # Ложное совпадение: нужная сталь только в позиции 1 (2 мм),
        # а толщина 8 мм относится к другому материалу в позиции 2.
        mixed_part = Part.objects.create(number="MODE-MIXED", name="Разнородный шов")
        mixed_seam = SeamSpec.objects.create(
            part=mixed_part, number="1",
            material_1=cls.steel, thickness_1=Decimal("2"),
            material_2=cls.titanium, thickness_2=Decimal("8"),
        )
        mixed_operation = Operation.objects.create(
            part=mixed_part, seam=mixed_seam, number="010"
        )
        cls.mixed_card = WeldingCard.objects.create(
            operation=mixed_operation, method=method, card_no="WRONG-SIDE",
            is_released=True,
        )
        WeldPass.objects.create(
            card=cls.mixed_card, no=1, current_min=Decimal("170"),
        )

        # Реальный пример из seed.json: сокращение ВНС-16 содержится
        # внутри полной марки, а фронт передаёт только ВНС-16.
        cls.vns16 = Material.objects.create(marka="06Х15Н6МВФБ (ВНС-16)")
        alias_part = Part.objects.create(number="MODE-ВНС16", name="Пример для поиска")
        alias_seam = SeamSpec.objects.create(
            part=alias_part, number="1", material_1=cls.vns16,
            thickness_1=Decimal("12"),
        )
        alias_operation = Operation.objects.create(
            part=alias_part, seam=alias_seam, number="010"
        )
        cls.vns_card = WeldingCard.objects.create(
            operation=alias_operation, method=method,
            card_no="MODE-VNS-16", is_released=True,
        )
        WeldPass.objects.create(
            card=cls.vns_card, no=1, current_min=Decimal("120"),
        )

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def search(self, **overrides):
        params = {"process": "tig", "material": "MODE-СТАЛЬ", "thickness": "8"}
        params.update(overrides)
        return self.client.get(reverse("welding-card-mode-preview"), params)

    def test_returns_exact_pass_parameters_and_source(self):
        response = self.search()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["source"]["id"], self.card.pk)
        self.assertEqual(response.data["count"], 1)
        self.assertTrue(response.data["source"]["is_released"])
        self.assertEqual(response.data["passes"][0]["current_min"], Decimal("90"))
        self.assertEqual(response.data["passes"][0]["voltage_max"], Decimal("13"))

    def test_returns_all_matching_cards_with_their_own_passes(self):
        """Поиск не должен скрывать вторую карту или объединять её режим с первой."""
        second_part = Part.objects.create(number="MODE-02", name="Вторая деталь")
        second_seam = SeamSpec.objects.create(
            part=second_part, number="1", material_1=self.steel,
            thickness_1=Decimal("8"),
        )
        second_operation = Operation.objects.create(
            part=second_part, seam=second_seam, number="020"
        )
        other = WeldingCard.objects.create(
            operation=second_operation, method=self.card.method,
            card_no="SECOND-MODE", is_released=False,
        )
        WeldPass.objects.create(
            card=other, no=1,
            current_min=Decimal("180"), current_max=Decimal("210"),
            voltage_min=Decimal("15"), voltage_max=Decimal("17"),
        )

        response = self.search()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        cards = response.data["cards"]
        self.assertEqual([card["id"] for card in cards], [self.card.pk, other.pk])
        self.assertEqual(cards[0]["passes"][0]["current_min"], Decimal("90"))
        self.assertEqual(cards[1]["passes"][0]["current_min"], Decimal("180"))
        self.assertEqual(cards[1]["is_released"], False)
        self.assertEqual(response.data["source"]["id"], self.card.pk)

    def test_no_matching_cards_returns_empty_list(self):
        response = self.search(thickness="50")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["cards"], [])
        self.assertEqual(response.data["count"], 0)

    def test_thickness_does_not_silently_expand(self):
        response = self.search(thickness="10")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["source"])

    def test_another_material_is_not_substituted(self):
        response = self.search(material="MODE-НЕИЗВЕСТНЫЙ")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["source"])

    def test_material_and_thickness_must_be_on_same_side(self):
        response = self.search(thickness="2")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["source"]["id"], self.mixed_card.pk)
        response = self.search(material="MODE-ТИТАН", thickness="8")
        self.assertEqual(response.data["source"]["id"], self.mixed_card.pk)
        # Проверка точного запроса на сталь 8 мм — смешанная карта исключена.
        response = self.search()
        self.assertEqual(response.data["count"], 1)
        self.assertNotEqual(response.data["source"]["id"], self.mixed_card.pk)

    def test_mode_preview_accepts_material_alias_from_catalog(self):
        for name in ("ВНС-16", "06Х15Н6МВФБ", "06Х15Н6МВФБ (ВНС-16)"):
            with self.subTest(name=name):
                response = self.search(material=name, thickness="12")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["count"], 1)
                self.assertTrue(response.data["material_recognized"])
                self.assertEqual(response.data["source"]["id"], self.vns_card.pk)
                self.assertEqual(response.data["source"]["material"], self.vns16.marka)

    def test_mode_preview_ignores_latin_cyrillic_keyboard_lookalikes(self):
        # ВНС набрано с латинскими B/H/C, соответствие однозначно.
        response = self.search(material="BHC-16", thickness="12")
        self.assertEqual(response.data["source"]["id"], self.vns_card.pk)

    def test_unknown_mark_not_replaced_automatically(self):
        response = self.search(material="ВНС-61", thickness="12")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["material_recognized"])
        self.assertIsNone(response.data["source"])
        self.assertIn("ВНС-16", response.data["suggested_materials"])

    def test_suggests_hyphen_only_as_explicit_user_choice(self):
        response = self.search(material="ВНС16", thickness="12")
        self.assertIsNone(response.data["source"])
        self.assertIn("ВНС-16", response.data["suggested_materials"])

    def test_known_mark_without_matching_thickness_is_distinguished(self):
        response = self.search(material="ВНС-16", thickness="9")
        self.assertTrue(response.data["material_recognized"])
        self.assertIsNone(response.data["source"])
        self.assertEqual(response.data["suggested_materials"], [])

    def test_material_suggestions_api_requires_existing_catalog_matches(self):
        response = self.client.get(
            reverse("welding-card-material-suggestions"), {"fragment": "ВНС16"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("ВНС-16", response.data["suggestions"])
        response = self.client.get(
            reverse("welding-card-material-suggestions"), {"fragment": "ВНС-16"}
        )
        self.assertEqual(response.data["suggestions"], [])

    def test_invalid_input_rejected(self):
        for thickness in ("нет", "NaN", "Infinity", "-1"):
            with self.subTest(thickness=thickness):
                self.assertEqual(self.search(thickness=thickness).status_code, 400)

    def test_draft_is_marked_as_not_released(self):
        self.card.is_released = False
        self.card.save(update_fields=["is_released"])
        response = self.search()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["source"]["is_released"])


class EngineeringAnalysisApiTests(APITestCase):
    """Интеграционные проверки формирования инженерного ответа из базы."""

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="engineering_test", role="technologist"
        )
        cls.steel = Material.objects.create(marka="АН-СТАЛЬ")
        cls.titanium = Material.objects.create(marka="АН-ТИТАН")
        cls.manual = WeldingMethod.objects.create(
            id="analyt-tig-1", name="Ручная аргонодуговая сварка неплавящимся электродом",
            process="tig",
        )
        cls.mechanized = WeldingMethod.objects.create(
            id="analyt-tig-2", name="Механизированная аргонодуговая сварка",
            process="tig",
        )
        cls.equipment = Equipment.objects.create(name="Tetrix тест", method=cls.manual)

        def make(no, *, method=None, current="90", thickness="8", other_thickness=None,
                 other_material=None, released=True, extra=None, pulse=False):
            part = Part.objects.create(number=f"ANALYT-{no}", name="Аналитика")
            seam = SeamSpec.objects.create(
                part=part, number="1", joint_type="Стыковое", seam_type="прямой",
                material_1=cls.steel, thickness_1=Decimal(thickness),
                material_2=other_material or cls.steel,
                thickness_2=Decimal(other_thickness or thickness),
            )
            operation = Operation.objects.create(part=part, seam=seam, number="010")
            card = WeldingCard.objects.create(
                operation=operation, card_no=f"ANALYT-{no}",
                method=method or cls.manual,
                equipment=cls.equipment if method is None else None,
                welding_mode="импульсный" if pulse else "непрерывный",
                is_released=released, extra=extra or {},
            )
            for i in (1, 2):
                WeldPass.objects.create(
                    card=card, no=i,
                    current_min=Decimal(current), current_max=Decimal(current) + 10,
                    voltage_min=Decimal("11"), voltage_max=Decimal("13"),
                )
            return card

        cls.first = make("01")
        cls.second = make("02", current="110")
        cls.draft = make("03", current="500", released=False)
        cls.demo = make("04", current="700", extra={"demo": True})
        cls.other_method = make("05", method=cls.mechanized, current="300")
        cls.mixed = make("06", current="900", thickness="2",
                         other_material=cls.titanium, other_thickness="8")
        cls.nearby = make("07", current="200", thickness="9.5")
        cls.pulse = make("08", current="400", pulse=True)

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def analyze(self, **params):
        request = {"process": "tig", "material": "АН-СТАЛЬ", "thickness": "8"}
        request.update(params)
        response = self.client.get(reverse("welding-card-engineering-analysis"), request)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_exact_analysis_uses_released_non_demo_cohort(self):
        data = self.analyze()
        self.assertTrue(data["found"])
        self.assertEqual(data["match_kind"], "exact")
        self.assertEqual(data["basis_count"], 2)
        self.assertEqual(data["source"]["id"], self.first.pk)
        self.assertEqual(data["passes"][0]["medians"][0]["range"], "100–110 А")
        self.assertNotIn("900", str(data["passes"]))
        self.assertEqual(len(data["passes"]), 2)

    def test_same_material_wrong_side_thickness_not_found(self):
        # В карте ANALYT-06 сталь 2 мм и титан 8 мм; она не сталь 8 мм.
        data = self.analyze()
        self.assertNotIn(self.mixed.pk, [row["id"] for row in data["sources"]])

    def test_manual_explicitly_filters_mechanized(self):
        data = self.analyze(method_hint="manual")
        self.assertNotIn(self.other_method.pk, [row["id"] for row in data["sources"]])

    def test_pulse_is_not_mixed_with_continuous(self):
        data = self.analyze(welding_mode="импульсный")
        self.assertEqual(data["source"]["id"], self.pulse.pk)
        self.assertEqual(data["basis_count"], 1)

    def test_nearest_thickness_is_clearly_labeled(self):
        data = self.analyze(thickness="9.8")
        self.assertEqual(data["match_kind"], "nearby")
        self.assertEqual(data["source"]["id"], self.nearby.pk)
        self.assertIn("аналог", data["summary"])

    def test_far_thickness_does_not_invent_regime(self):
        data = self.analyze(thickness="50")
        self.assertFalse(data["found"])
        self.assertIsNone(data["source"])

    def test_unknown_material_not_replaced(self):
        data = self.analyze(material="АН-НЕСУЩЕСТВУЕТ")
        self.assertFalse(data["found"])
        self.assertFalse(data["material_recognized"])

    def test_rejects_bad_filter(self):
        response = self.client.get(reverse("welding-card-engineering-analysis"), {
            "process": "tig", "material": "АН-СТАЛЬ", "thickness": "8",
            "method_hint": "invented",
        })
        self.assertEqual(response.status_code, 400)


class EngineeringExplorationApiTests(EngineeringAnalysisApiTests):
    """Проверки нового сценария с неполным запросом.

    Наследуем фикстуры и сценарии исходного анализа: все прежние
    регрессии продолжают запускаться и в этом классе.
    """

    def explore(self, **params):
        query = {"goal": "process", "material": "АН-СТАЛЬ", "thickness": "8"}
        query.update(params)
        return self.client.get(reverse("welding-card-engineering-explore"), query)

    def test_process_without_explicit_method_shows_distinct_methods(self):
        data = self.explore().data
        self.assertTrue(data["found"])
        methods = {entry["source"]["method"] for entry in data["examples"]}
        self.assertIn(self.manual.name, methods)
        self.assertIn(self.mechanized.name, methods)
        self.assertNotIn(self.mixed.pk, [entry["source"]["id"] for entry in data["examples"]])

    def test_root_requires_matching_groove_and_does_not_invent_standard(self):
        self.first.groove_type = "С21"
        self.first.save(update_fields=["groove_type"])
        response = self.explore(goal="root", thickness="", groove_type="C21", standard="ОСТ 92-1021")
        self.assertEqual(response.status_code, 200, response.data)
        data = response.data
        self.assertFalse(data["found"])
        data = self.explore(goal="root", thickness="", groove_type="C21").data
        self.assertTrue(data["found"])
        self.assertEqual(data["examples"][0]["source"]["id"], self.first.pk)
        self.assertIn("корневым", " ".join(data["limitations"]))
        unmatched = self.explore(goal="root", groove_type="С22")
        self.assertFalse(unmatched.data["found"])

    def test_speed_without_thickness_keeps_actual_thickness(self):
        self.first.passes.filter(no=1).update(speed_min=Decimal("10"), speed_max=Decimal("12"))
        response = self.explore(goal="speed", thickness="")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["found"])
        self.assertIn("10–12 м/ч", str(response.data["examples"]))
        self.assertIn("Толщина не указана", " ".join(response.data["limitations"]))

    def test_filler_diameter_does_not_verify_leg_size(self):
        seam = self.first.operation.seam
        seam.joint_type = "Т1"
        seam.save(update_fields=["joint_type"])
        self.first.passes.filter(no=1).update(filler_diameter=Decimal("1.6"))
        response = self.explore(goal="wire_diameter", thickness="", joint_type="Т1", leg_size="3+2")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["found"])
        self.assertIn("1,6 мм", str(response.data["examples"]))
        self.assertIn("Катет 3+2", " ".join(response.data["limitations"]))

    def test_no_filled_speed_does_not_forge_speed(self):
        response = self.explore(goal="speed", thickness="")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data["found"])

    def test_invalid_goal_fails_validation(self):
        response = self.explore(goal="arbitrary")
        self.assertEqual(response.status_code, 400)

    def test_general_mode_filters_manual_and_returns_group_medians(self):
        response = self.explore(goal="mode", process="tig", method_hint="manual", welding_mode="непрерывный")
        self.assertEqual(response.status_code, 200, response.data)
        data = response.data
        self.assertTrue(data["found"])
        self.assertEqual(len(data["examples"]), 1)
        group = data["examples"][0]
        self.assertEqual(group["comparable_count"], 2)
        self.assertEqual(group["orientations"][0]["parameters"][0]["range"], "100–110 А")
        self.assertEqual({source["id"] for source in group["sources"]}, {self.first.pk, self.second.pk})
