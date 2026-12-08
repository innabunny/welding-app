from decimal import Decimal as D
from unittest import TestCase
from xml.etree import ElementTree as ET

from apps.demo.search_card_data import gost_butt_dimensions, groove_dimensions, groove_svg


class SearchCardGeometryTests(TestCase):
    def test_thin_butt(self):
        values = groove_dimensions(D('1.5'), D('1.5'))
        self.assertEqual(values['groove_type'], 'I')
        self.assertEqual(values['groove_angle'], 0)
        self.assertEqual(values['groove_root'], 0)
        self.assertTrue(groove_svg(D('1.5'), D('1.5'), values))

    def test_target_12mm_root_2mm(self):
        values = groove_dimensions(D('12'), D('12'))
        self.assertEqual(values['groove_type'], 'V')
        self.assertEqual(values['groove_root'], 2)
        svg = ET.fromstring(groove_svg(D('12'), D('12'), values))
        self.assertEqual(svg.tag, '{http://www.w3.org/2000/svg}svg')
        self.assertIn('c=2.0 мм', ''.join(svg.itertext()))

    def test_unequal_thicknesses(self):
        values = groove_dimensions(D('8'), D('10'))
        svg = ET.fromstring(groove_svg(D('8'), D('10'), values))
        self.assertIn('s1=8 мм; s2=10 мм', ''.join(svg.itertext()))
        plates = svg.findall('.//{http://www.w3.org/2000/svg}polygon')
        self.assertEqual(len(plates), 2)
        self.assertNotEqual(plates[0].get('points').split()[0].split(',')[1],
                            plates[1].get('points').split()[0].split(',')[1])

    def test_preserve_existing_i_type_on_thick_plate(self):
        values = groove_dimensions(D('8'), D('8'), 'I')
        self.assertEqual(values['groove_type'], 'I')
        self.assertEqual(values['groove_angle'], 0)

    def test_invalid_or_unsupported_geometry_has_no_svg(self):
        values = groove_dimensions(D('8'), D('8'))
        self.assertEqual(groove_svg(D('8'), D('8'), {**values, 'groove_type': 'X'}), '')
        self.assertEqual(groove_svg(D('8'), D('8'), {**values, 'groove_root': D('8')}), '')


class GostGeometryTests(TestCase):
    def test_c17_8mm(self):
        for method in ('ИНп', 'ИП'):
            values, reference = gost_butt_dimensions(D(8), D(8), method)
            self.assertEqual(reference['joint'], 'С17')
            self.assertEqual(reference['table'], 19)
            self.assertEqual(values['groove_angle'], 40)
            self.assertEqual(values['groove_root'], 1)
            self.assertEqual(values['groove_gap'], 1)
            self.assertEqual(values['groove_cap'], 1)
            self.assertTrue(groove_svg(D(8), D(8), values))

    def test_c2_no_filler(self):
        values, reference = gost_butt_dimensions(D('1.5'), D('1.5'), 'ИН')
        self.assertEqual(reference['joint'], 'С2')
        self.assertEqual(reference['e_kind'], 'max')
        self.assertEqual(values['groove_gap'], 0)
        self.assertEqual(values['groove_cap'], 0)

    def test_outside_supported_table(self):
        for a,b,method in ((12,12,'ИНп'), (8,8,'ИН'), (8,10,'ИП'), (8,8,None)):
            self.assertIsNone(gost_butt_dimensions(D(a), D(b), method))
