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

    def test_double_bevel_area_and_finished_width(self):
        from apps.technology.geometry import nominal_outline
        for shape, angle2 in (('X', 30), ('K', 0)):
            with self.subTest(shape=shape):
                p = dict(gap=1, angle_1=30, angle_2=angle2, root_1=2, root_2=2 if angle2 else 0,
                         weld_width=12, reinforcement=1, root_reinforcement=2)
                section = build_section(shape, 12, 12, p)
                depth = 5
                expected_area = 12 + depth**2*math.tan(math.pi/6)*(2 if angle2 else 1)
                self.assertAlmostEqual(section['groove_area_mm2'], expected_area)
                outline, _ = nominal_outline(section)
                self.assertAlmostEqual(outline['top_right'][0]-outline['top_left'][0], 12)
                self.assertAlmostEqual(outline['root_right'][0]-outline['root_left'][0], 12)
                self.assertAlmostEqual(outline['root_control'][1], -4)
                ElementTree.fromstring(section_svg(section))
                with self.assertRaises(GeometryError):
                    build_section(shape, 12, 10, p)

    def test_curved_edges_exact_radius_area_and_root_width(self):
        from apps.technology.geometry import nominal_outline
        for shape, r1, a1, c1 in (('U', 8, 12, 2), ('J', 0, 0, 0)):
            with self.subTest(shape=shape):
                p = dict(gap=2, angle_1=a1, angle_2=12, root_1=c1, root_2=2,
                         radius_1=r1, radius_2=8, weld_width=34, root_width=10,
                         reinforcement=2, root_reinforcement=2)
                section = build_section(shape, 30, 30, p)
                area = 2*30
                for side, points, segments in zip((-1, 1), section['edge_points'], section['edge_segments']):
                    for segment in segments:
                        if segment['kind'] == 'arc':
                            self.assertAlmostEqual(math.dist(segment['start'], segment['center']), 8)
                            self.assertAlmostEqual(math.dist(segment['end'], segment['center']), 8)
                    # Independent trapezoidal integration of sampled profile.
                    area += sum((side*(a[0]+b[0])/2-1)*(b[1]-a[1]) for a,b in zip(points,points[1:]))
                self.assertAlmostEqual(area, section['groove_area_mm2'], delta=.03)
                outline, _ = nominal_outline(section)
                self.assertEqual(outline['root_right'][0]-outline['root_left'][0], 10)
                ElementTree.fromstring(section_svg(section))
                with self.assertRaises(GeometryError):
                    build_section(shape, 30, 30, {**p, 'radius_2': 100})

    def test_suggested_width_does_not_change_nominal(self):
        from apps.technology.geometry import suggested_parameters
        p = dict(gap=2, angle_1=12, angle_2=12, root_1=2, root_2=2, radius_1=8, radius_2=8,
                 weld_width=40, root_width=12, reinforcement=2, root_reinforcement=2)
        limits = {key: {'nominal': value} for key,value in p.items()}
        limits['weld_width'].update(minimum=34, maximum=46)
        actual = suggested_parameters('U', 63, 63, limits)
        self.assertEqual(actual['weld_width'], 40.89)
        self.assertEqual(limits['weld_width']['nominal'], 40)
        self.assertGreaterEqual(actual['weld_width'], build_section('U', 63, 63, actual)['opening_mm'])
        limits['weld_width']['maximum'] = 40
        self.assertIsNone(suggested_parameters('U', 63, 63, limits)['weld_width'])

    def test_double_fillets_and_corner_offset(self):
        from apps.technology.geometry import nominal_outline
        for shape, extra in (('tee_double', {}), ('lap_double', {'overlap': 16}),
                             ('corner_offset_double', {'edge_offset': 4.5})):
            with self.subTest(shape=shape):
                section = build_section(shape, 8, 6, dict(gap=0, leg_1=2, leg_2=3,
                                    leg_3=4, leg_4=2, **extra))
                outline, _ = nominal_outline(section)
                self.assertEqual(len(outline['polygons']), 2)
                self.assertEqual(len(section['display_plates']), 2)
                ElementTree.fromstring(section_svg(section))
                with self.assertRaises(GeometryError):
                    build_section(shape, 8, 6, dict(gap=0, leg_1=2, leg_2=3, leg_3=4, **extra))

    def test_explicit_reverse_seam_width(self):
        from apps.technology.geometry import nominal_outline
        for shape, a1, a2, c1, c2 in (('I_double', 0, 0, 0, 0),
              ('V_double_weld', 20, 20, 1, 1), ('bevel_double_weld', 0, 50, 0, 1)):
            p = dict(gap=1, angle_1=a1, angle_2=a2, root_1=c1, root_2=c2,
                     weld_width=12, root_width=6, reinforcement=1, root_reinforcement=1)
            section = build_section(shape, 6, 6, p)
            outline, _ = nominal_outline(section)
            self.assertAlmostEqual(outline['root_right'][0]-outline['root_left'][0], 6)
            ElementTree.fromstring(section_svg(section))
            with self.assertRaises(GeometryError):
                build_section(shape, 6, 6, {**p, 'root_width': .5})

    def test_removable_and_integral_backing(self):
        from apps.technology.geometry import nominal_outline
        p = dict(gap=1,angle_1=0,angle_2=0,root_1=0,root_2=0,weld_width=8,
                 reinforcement=1,root_reinforcement=0,backing_width=12,backing_thickness=3,backing_gap=0)
        permanent=build_section('I_backing',4,4,p)
        self.assertEqual(permanent['backing_kind'],'backing')
        self.assertTrue(permanent['backing_plate'])
        removable=build_section('I_removable',4,4,{**p,'root_width':4,'recess_width':6,'recess_depth':1})
        self.assertEqual(removable['backing_kind'],'removable')
        self.assertIsNotNone(nominal_outline(removable)[0])
        lock=build_section('I_lock',4,4,p)
        self.assertEqual(lock['backing_kind'],'lock')
        self.assertFalse(lock.get('backing_plate'))
        self.assertLess(min(y for x,y in lock['display_plates'][1]),0)
        with self.assertRaises(GeometryError):
            build_section('I_removable',4,4,{**p,'root_width':4,'recess_width':13,'recess_depth':1})

    def test_flange_radius_and_reference_dimensions(self):
        from apps.technology.geometry import nominal_outline
        p=dict(gap=.2,radius_1=1,radius_2=1,flange_height_1=1.5,flange_height_2=1.5,weld_width=4,reinforcement=.1)
        section=build_section('flange_both',1,1,p)
        for side in section['edge_segments']:
            for seg in side:
                self.assertAlmostEqual(math.dist(seg['start'],seg['center']),seg['radius'])
                self.assertAlmostEqual(math.dist(seg['end'],seg['center']),seg['radius'])
        self.assertIsNone(section['groove_area_mm2'])
        self.assertIsNotNone(nominal_outline(section)[0])
        with self.assertRaises(GeometryError):
            build_section('flange_both',1,1,{**p,'flange_height_1':.5})

    def test_stepped_and_broken_preparation(self):
        p=dict(gap=0,angle_1=20,angle_2=20,root_1=3,root_2=3,radius_1=1,radius_2=1,
               shoulder_1=1.5,shoulder_2=1.5,weld_width=10,root_width=5,reinforcement=1,root_reinforcement=0)
        section=build_section('stepped_v',8,8,p)
        self.assertAlmostEqual(section['opening_mm'],2*(1.5+5*math.tan(math.radians(20))),places=7)
        self.assertGreater(section['groove_area_mm2'],0)
        p=dict(gap=2,angle_1=12,angle_2=12,root_1=2,root_2=2,inner_angle_1=30,inner_angle_2=30,step_depth=10)
        section=build_section('broken_x',30,30,p)
        self.assertAlmostEqual(section['opening_mm'],2+2*(4*math.tan(math.radians(30))+10*math.tan(math.radians(12))))

    def test_small_offset_limits_and_nominal_outline(self):
        from apps.technology.geometry import nominal_outline
        p=dict(gap=.2,edge_offset=2,weld_width=7,reinforcement=1,leg_1=2,leg_2=2)
        section=build_section('corner_offset_small2',6,6,p)
        outline,_=nominal_outline(section)
        self.assertEqual(len(outline['polygons']),2)
        self.assertAlmostEqual(max(y for x,y in outline['polygons'][0]),1)
        with self.assertRaises(GeometryError):
            build_section('corner_offset_small2',6,6,{**p,'edge_offset':3.1})
