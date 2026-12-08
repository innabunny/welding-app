"""Быстрые тесты расчётов без Django/PostgreSQL.

Запуск из backend: python -m unittest apps.weldingcards.test_analytics_unittest
"""

import unittest
from decimal import Decimal
from types import SimpleNamespace

from .analytics import build_analysis
from .exploratory import explore_records
from .engineering import card_record


def record(id, *, method="tig1", released=True, demo=False, current="90",
           count=2, equipment=1, joint="Стыковое", mode="непрерывный",
           t1="8", t2="8", mat1=1, mat2=1):
    return {
        "id": id, "card_no": f"TEST-{id}", "revision": 1,
        "is_released": released, "is_demo": demo,
        "method_id": method, "method_name": method,
        "equipment_id": equipment, "equipment_name": "Tetrix",
        "welding_mode": mode, "joint_type": joint,
        "seam_type": "прямой", "groove_type": "",
        "material_1_id": mat1, "material_2_id": mat2,
        "material_1": "Материал A", "material_2": "Материал A",
        "thickness_1": Decimal(t1), "thickness_2": Decimal(t2),
        "matched_thickness": Decimal(t1),
        "passes": [{"no": no, "current_min": Decimal(current),
                    "current_max": Decimal(current) + Decimal(10),
                    "voltage_min": Decimal("11"),
                    "voltage_max": Decimal("13")}
                   for no in range(1, count + 1)],
    }


def analyze(records, kind="exact"):
    return build_analysis(records, material="Материал A", thickness=Decimal("8"),
                          process="tig", match_kind=kind)


class EngineeringAnalyticsTests(unittest.TestCase):
    def test_one_released_card_is_a_whole_source_not_made_up_statistics(self):
        data = analyze([record(1)])
        self.assertEqual(data["source"]["id"], 1)
        self.assertEqual(len(data["passes"]), 2)
        self.assertEqual(data["passes"][0]["medians"], [])
        self.assertIn("Ток: 90–100 А", data["passes"][0]["details"])
        self.assertIn("недостаточно", data["statistics"][0])

    def test_medians_only_with_same_conditions_and_with_sample_count(self):
        data = analyze([record(1, current="90"), record(2, current="110")])
        self.assertEqual(data["basis_count"], 2)
        self.assertEqual(data["passes"][0]["medians"][0], {
            "label": "Ток", "range": "100–110 А", "samples": 2,
        })
        self.assertIn("2 из 2", data["statistics"][0])

    def test_drafts_do_not_change_medians(self):
        data = analyze([record(1), record(2, current="110"),
                        record(3, current="999", released=False)])
        self.assertEqual(data["basis_count"], 2)
        self.assertEqual(data["passes"][0]["medians"][0]["range"], "100–110 А")
        self.assertEqual(data["released_count"], 2)

    def test_demo_cannot_distort_production_statistics(self):
        data = analyze([record(1, current="90"), record(2, current="110"),
                        record(3, current="999", demo=True)])
        self.assertEqual(data["basis_count"], 2)
        self.assertFalse(data["is_demo"])
        self.assertIn("Учебных карт", " ".join(data["statistics"]))

    def test_separates_methods_geometry_equipment_pulse(self):
        data = analyze([record(1), record(2, method="tig2"),
                        record(3, joint="Угловое"), record(4, equipment=2),
                        record(5, mode="импульсный")])
        self.assertEqual(data["basis_count"], 1)
        self.assertEqual(data["passes"][0]["medians"], [])
        self.assertEqual(len(data["sources"]), 5)

    def test_different_other_material_and_thickness_cannot_be_averaged(self):
        data = analyze([record(1), record(2, t2="10"), record(3, mat2=2)])
        self.assertEqual(data["basis_count"], 1)

    def test_pass_count_is_mode_not_average(self):
        data = analyze([record(1, count=2), record(2, count=2), record(3, count=3)])
        self.assertEqual(len(data["passes"]), 2)
        self.assertIn("2-проходная", data["statistics"][0])

    def test_missing_geometry_prevents_statistics(self):
        a, b = record(1), record(2, current="110")
        b["joint_type"] = ""
        data = analyze([a, b])
        self.assertEqual(data["basis_count"], 1)
        self.assertEqual(data["passes"][0]["medians"], [])

    def test_only_drafts_no_production_proposal(self):
        data = analyze([record(1, released=False)])
        self.assertTrue(data["is_draft_only"])
        self.assertIn("черновик", data["conclusion"])

    def test_demo_is_not_production_experience(self):
        data = analyze([record(1, demo=True)])
        self.assertTrue(data["is_demo"])
        self.assertIn("учебная", data["conclusion"])

    def test_missing_one_boundary_does_not_invent_full_range(self):
        a, b = record(1), record(2)
        b["passes"][0]["current_max"] = None
        data = analyze([a, b])
        self.assertNotIn("Ток", [m["label"] for m in data["passes"][0]["medians"]])
        self.assertEqual(data["passes"][0]["details"][0], "Ток: 90–100 А")

    def test_empty(self):
        data = analyze([])
        self.assertFalse(data["found"])
        self.assertEqual(data["sources"], [])

    def test_nearby_not_mislabelled_exact(self):
        data = analyze([record(1)], kind="nearby")
        self.assertEqual(data["match_kind"], "nearby")
        self.assertIn("аналог", data["summary"])

    def test_orm_adapter_preserves_same_side_and_pulse(self):
        seam = SimpleNamespace(
            material_1_id=1, material_2_id=2,
            material_1=SimpleNamespace(marka="Материал A"),
            material_2=SimpleNamespace(marka="Материал B"),
            thickness_1=Decimal("2"), thickness_2=Decimal("8"),
            joint_type="Стыковое", seam_type="кольцевой",
        )
        row_values = dict.fromkeys((
            "current_min", "current_max", "voltage_min", "voltage_max",
            "speed_min", "speed_max", "wire_speed_min", "wire_speed_max",
            "gas_flow_min", "gas_flow_max", "backing_flow_min", "backing_flow_max",
            "plasma_flow_min", "plasma_flow_max", "filler_diameter",
            "pulse_current", "pulse_time", "pause_current", "pause_time",
            "beam_current",
        ), None)
        row = SimpleNamespace(no=1, filler_text="", **{
            **row_values, "pulse_current": Decimal("220")
        })
        obj = SimpleNamespace(
            pk=42, card_no="QA-TK-0042", revision=1,
            is_released=True, extra={"demo": True},
            method_id="tig", method=SimpleNamespace(name="Ручная TIG"),
            equipment_id=None, welding_mode="импульсный",
            groove_type="", groove_angle=None, groove_gap=None,
            groove_root=None, groove_width=None, filler_text="", filler_id=None,
            tungsten_text="", tungsten_id=None, shield_gas_text="", shield_gas_id=None,
            backing_gas_text="", backing_gas_id=None, plasma_gas_text="", plasma_gas_id=None,
            flux_text="", flux_id=None, heat_treatment="",
            operation=SimpleNamespace(
                seam=seam, part=SimpleNamespace(note="")
            ),
            passes=SimpleNamespace(all=lambda: [row]),
        )
        record = card_record(obj, material_id=2, target_thickness=Decimal("8"))
        self.assertEqual(record["matched_thickness"], Decimal("8"))
        self.assertTrue(record["is_demo"])
        self.assertEqual(record["passes"][0]["pulse_current"], Decimal("220"))
        self.assertIsNone(card_record(obj, material_id=3, target_thickness=Decimal("8")))


class ExploratoryAnswersTests(unittest.TestCase):
    """Вопросы из файла: без Django и подстановки придуманных режимов."""

    @staticmethod
    def _record(id=1, **changes):
        row = record(id)
        row.update({"filler": "Св-08Г2С", "groove_type": "С21",
                    "joint_type": "Т1", "matched_thickness": Decimal("5")})
        row["passes"][0].update({"filler_diameter": Decimal("1.6"),
                                 "speed_min": Decimal("10"), "speed_max": Decimal("12")})
        row.update(changes)
        return row

    def test_select_process_does_not_mix_methods(self):
        a, b = self._record(1), self._record(2, method_id="mig1", method_name="MIG")
        answer = explore_records([a, b], material="09Г2С", goal="process", thickness=Decimal("5"))
        self.assertTrue(answer["found"])
        self.assertEqual(len(answer["examples"]), 2)
        self.assertIn("Св-08Г2С", str(answer["examples"]))

    def test_root_pass_not_assumed_and_standard_not_claimed(self):
        rec = self._record()
        answer = explore_records([rec], material="ВНС-25", goal="root",
                                 groove_type="C21", standard="ОСТ 92-1021")
        self.assertFalse(answer["found"])
        answer = explore_records([rec], material="ВНС-25", goal="root", groove_type="C21")
        self.assertTrue(answer["found"])
        self.assertIn("не задано", str(answer["examples"]))

    def test_wrong_groove_never_offers_a_regime(self):
        answer = explore_records([self._record()], material="ВНС-25", goal="root",
                                 groove_type="С22")
        self.assertFalse(answer["found"])
        self.assertEqual(answer["examples"], [])

    def test_passes_distribution_is_integer_not_average(self):
        a, b = self._record(1), self._record(2, passes=[{"no": 1}])
        answer = explore_records([a, b], material="СТ20", goal="passes")
        self.assertIn("2 — в 1", answer["findings"][0])
        self.assertIn("1 — в 1", answer["findings"][0])

    def test_wire_diameter_does_not_certify_unstored_leg_size(self):
        answer = explore_records([self._record()], material="СТ20", goal="wire_diameter",
                                 joint_type="Т1", leg_size="3+2")
        self.assertTrue(answer["found"])
        self.assertIn("1,6 мм", str(answer["examples"]))
        self.assertIn("Катет 3+2", " ".join(answer["limitations"]))

    def test_missing_wire_diameter_is_not_invented(self):
        rec = self._record()
        rec["passes"][0]["filler_diameter"] = None
        answer = explore_records([rec], material="СТ20", goal="wire_diameter")
        self.assertFalse(answer["found"])

    def test_groove_query_respects_missing_groove(self):
        rec = self._record(groove_type="")
        answer = explore_records([rec], material="ВНС-16", goal="groove")
        self.assertFalse(answer["found"])

    def test_speed_includes_thickness_and_does_not_invent_one_universal_speed(self):
        rec = self._record()
        answer = explore_records([rec], material="ВНС-25", goal="speed")
        self.assertIn("10–12 м/ч", str(answer["examples"]))
        self.assertIn("Толщина не указана", " ".join(answer["limitations"]))

    def test_draft_and_demo_are_not_authoritative(self):
        rec = self._record(is_demo=True)
        answer = explore_records([rec], material="СТ20", goal="speed")
        self.assertIn("учебные карты", " ".join(answer["limitations"]))

    def test_incomplete_standard_and_joint_filters_cannot_be_ignored(self):
        rec = self._record(joint_type="Т2")
        answer = explore_records([rec], material="СТ20", goal="wire_diameter",
                                 joint_type="Т1")
        self.assertFalse(answer["found"])


    def test_root_median_and_nearest_whole_source(self):
        a, b, c = self._record(1), self._record(2), self._record(3)
        for row, current in ((a, 90), (b, 110), (c, 300)):
            row["passes"][0].update(current_min=Decimal(current), current_max=Decimal(current + 10))
        answer = explore_records([a, b, c], material="ВНС-16", goal="root")
        example = answer["examples"][0]
        self.assertEqual(example["source"]["id"], 2)
        self.assertEqual([p["no"] for p in example["orientations"]], [1])
        self.assertEqual(example["orientations"][0]["parameters"][0], {
            "label": "Ток", "value": "115 А", "range": "110–120 А", "samples": 3, "kind": "bounds",
        })
        self.assertEqual({source["id"] for source in example["sources"]}, {1, 2, 3})
        self.assertIn("Разделка в запросе не указана", answer["findings"][0])

    def test_grouping_preserves_all_methods_and_excludes_demo_and_draft_from_real_group(self):
        a, b = self._record(1), self._record(2)
        demo, draft = self._record(3, is_demo=True), self._record(4, is_released=False)
        for row in (demo, draft):
            row["passes"][0].update(current_min=Decimal("900"), current_max=Decimal("999"))
        mig = self._record(5, method_id="mig", method_name="MIG", is_demo=True)
        answer = explore_records([a, b, demo, draft, mig], material="ВНС-16", goal="mode")
        self.assertEqual(len(answer["examples"]), 2)
        tig = next(e for e in answer["examples"] if e["source"]["method"] == "tig1")
        self.assertEqual(tig["comparable_count"], 2)
        self.assertEqual(tig["orientations"][0]["parameters"][0]["value"], "95 А")
        self.assertTrue(next(e for e in answer["examples"] if e["source"]["method"] == "MIG")["source"]["is_demo"])

    def test_different_thickness_geometry_diameter_and_scheme_are_separate(self):
        a = self._record(1)
        variants = [self._record(2, thickness_2=Decimal("10")),
                    self._record(3, groove_gap=Decimal("1")),
                    self._record(4, passes=[{"no": 1, "current_min": 90, "current_max": 100}]),
                    self._record(5), self._record(6, equipment_id=None),
                    self._record(7, equipment_id=None)]
        variants[3]["passes"][0]["filler_diameter"] = Decimal("1.2")
        answer = explore_records([a, *variants], material="ВНС-16", goal="mode")
        self.assertEqual(len(answer["examples"]), 7)
        self.assertTrue(all(e["comparable_count"] == 1 for e in answer["examples"]))
        self.assertNotIn("1,4 мм", str(answer["examples"]))

    def test_partial_ranges_not_combined_and_missing_speed_not_invented(self):
        a, b = self._record(1), self._record(2)
        a["passes"][0].update(speed_min=Decimal("10"), speed_max=None)
        b["passes"][0].update(speed_min=None, speed_max=Decimal("12"))
        answer = explore_records([a, b], material="ВНС-16", goal="speed")
        self.assertEqual(answer["examples"][0]["orientations"][0]["parameters"], [])

    def test_empty_first_pass_is_not_a_root_answer(self):
        row = self._record(filler="", passes=[{"no": 1}, {"no": 2, "current_min": 90, "current_max": 100}])
        self.assertFalse(explore_records([row], material="ВНС-16", goal="root")["found"])



if __name__ == "__main__":
    unittest.main()
