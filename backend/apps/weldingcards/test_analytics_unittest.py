"""Быстрые тесты расчётов без Django/PostgreSQL.

Запуск из backend: python -m unittest apps.weldingcards.test_analytics_unittest
"""

import unittest
from decimal import Decimal
from types import SimpleNamespace

from .analytics import build_analysis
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


if __name__ == "__main__":
    unittest.main()
