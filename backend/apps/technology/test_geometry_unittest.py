import math
import unittest
from xml.etree import ElementTree

from apps.technology.geometry import GeometryError, build_section, section_svg


class SectionTests(unittest.TestCase):
    def test_symmetric_v(self):
        p = dict(gap=1, angle_1=20, angle_2=20, root_1=1, root_2=1)
        section = build_section('V', 8, 8, p)
        self.assertAlmostEqual(section['groove_area_mm2'], 8+49*math.tan(math.radians(20)))
        self.assertAlmostEqual(section['opening_mm'], 1+14*math.tan(math.radians(20)))
        ElementTree.fromstring(section_svg(section))

    def test_unequal_thickness_not_invented(self):
        p = dict(gap=1, angle_1=30, angle_2=0, root_1=1, root_2=0)
        section = build_section('bevel', 8, 5, p)
        self.assertIsNone(section['groove_area_mm2'])
        self.assertEqual(max(y for x,y in section['display_plates'][1]), 5)

    def test_invalid_inputs(self):
        p = dict(gap=0, angle_1=20, angle_2=20, root_1=1, root_2=1)
        for change in (dict(gap=-1), dict(angle_1=90), dict(root_1=8), dict(gap=float('nan')), dict(weld_width=0)):
            with self.subTest(change=change), self.assertRaises(GeometryError):
                build_section('V', 8, 8, {**p, **change})
        with self.assertRaises(GeometryError):
            build_section('V', None, 8, p)

    def test_zero_gap_and_zero_reinforcement(self):
        p = dict(gap=0, angle_1=0, angle_2=0, root_1=0, root_2=0, reinforcement=0, root_reinforcement=0)
        section = build_section('I', 2, 2, p)
        self.assertEqual(section['groove_area_mm2'], 0)
        self.assertEqual(section['parameters']['reinforcement'], 0)
        ElementTree.fromstring(section_svg(section))

    def test_nominal_butt_dimensions(self):
        import json
        from apps.technology.geometry import nominal_outline
        p = dict(gap=1, angle_1=20, angle_2=20, root_1=1, root_2=1,
                 weld_width=12, reinforcement=1, root_reinforcement=1)
        section = json.loads(json.dumps(build_section('V', 8, 8, p)))
        contour, _ = nominal_outline(section)
        self.assertAlmostEqual(contour['top_right'][0] - contour['top_left'][0], 12)
        self.assertEqual(contour['top_control'][1], 10)
        self.assertEqual(contour['root_control'][1], -2)
        svg = section_svg(section)
        self.assertIn('Готовое сварное соединение', svg)
        self.assertIn('e=12', svg)
        ElementTree.fromstring(svg)

    def test_incomplete_or_unsupported_contour(self):
        from apps.technology.geometry import nominal_outline
        p = dict(gap=1, angle_1=20, angle_2=20, root_1=1, root_2=1,
                 weld_width=12, reinforcement=1, root_reinforcement=1)
        for s2, changes in ((8, {'weld_width': None}), (8, {'reinforcement': -1}), (12, {})):
            with self.subTest(s2=s2, changes=changes):
                section = build_section('V', 8, s2, {**p, **changes})
                self.assertIsNone(nominal_outline(section)[0])
                ElementTree.fromstring(section_svg(section))

    def test_fillet_and_schematic_panels(self):
        from apps.technology.geometry import SUPPORTED_SHAPES, nominal_outline, schematic_svg
        for shape in SUPPORTED_SHAPES:
            with self.subTest(shape=shape):
                svg = schematic_svg(shape)
                self.assertIn('Готовое сварное соединение', svg)
                self.assertNotIn('>e=', svg)
                ElementTree.fromstring(svg)
        section = build_section('tee', 8, 6, dict(gap=.5, leg_1=3, leg_2=4))
        outline, _ = nominal_outline(section)
        self.assertEqual(outline['points'], [(-3, 0), (0, 0), (0, 4.5)])
        self.assertIn('fill="none" stroke="#344554" stroke-width="1.2" stroke-dasharray', section_svg(section))
