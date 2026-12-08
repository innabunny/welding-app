"""Integration checks: run in the portal's Django test environment."""
from decimal import Decimal as D
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.equipment.models import Equipment, SpeedUnit
from apps.materials.models import FillerMaterial, GasFlux, Material, MaterialGroup
from apps.methods.models import WeldingMethod
from apps.technology.models import JointGeometry, Part
from apps.weldingcards.engineering import card_record
from apps.weldingcards.exploratory import explore_records
from apps.weldingcards.models import WeldingCard


class SeedSearchCardsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        steel_group = MaterialGroup.objects.create(code='Стали и никелевые сплавы')
        cls.vns = Material.objects.create(marka='06Х15Н6МВФБ (ВНС-16)', group=steel_group)
        unit = SpeedUnit.objects.create(code='m_per_h', name='м/ч', to_m_per_h=D(1))
        for code in ('tig1', 'tig2', 'tig3'):
            method = WeldingMethod.objects.create(pk=code, name=code, process='tig')
            eq = Equipment.objects.create(name=code, method=method, has_pulse=True)
            eq.speed_units.add(unit)
        FillerMaterial.objects.create(marka='Св-06Х15Н60М15', kind=FillerMaterial.Kind.WIRE, diameter=D('1.6'))
        FillerMaterial.objects.create(marka='ЭВИ-1', kind=FillerMaterial.Kind.TUNGSTEN, diameter=D('3'))
        GasFlux.objects.create(kind=GasFlux.Kind.GAS, value='Аргон')

    def seed(self, count=5, **kwargs):
        call_command('seed_search_cards', count=count, stdout=StringIO(), **kwargs)

    def test_group_data_and_search_median(self):
        self.seed()
        cards = list(WeldingCard.objects.all())
        self.assertEqual(len(cards), 5)
        for card in cards:
            self.assertEqual(card.geometry.context['normative']['designation'], 'С17')
            self.assertEqual(card.groove_root, D(1))
            self.assertTrue(card.groove_svg)
            self.assertTrue(card.filler_text)
            self.assertTrue(card.tungsten_text)
            self.assertTrue(card.shield_gas_text)
            self.assertTrue(card.is_released)
            self.assertTrue(all(p.filler_diameter and p.speed_min and p.gas_flow_min for p in card.passes.all()))
            self.assertNotIn('учеб', card.part.name.casefold())
        records = [card_record(c, material_id=self.vns.pk) for c in cards]
        result = explore_records(records, material=self.vns.marka, goal='mode', thickness=D(8))
        self.assertEqual(len(result['examples']), 1)
        self.assertEqual(result['examples'][0]['comparable_count'], 5)
        self.assertEqual(len(set(c.passes.get(no=1).current_min for c in cards)), 5)

    def test_repeat_does_not_change_existing_records(self):
        self.seed(count=1)
        card = WeldingCard.objects.get()
        WeldingCard.objects.filter(pk=card.pk).update(heat_treatment='Особая обработка')
        self.seed(count=1)
        card.refresh_from_db()
        self.assertEqual(card.heat_treatment, 'Особая обработка')
        self.assertEqual(WeldingCard.objects.count(), 1)
        self.assertEqual(JointGeometry.objects.count(), 1)

    def test_check_only_rolls_back(self):
        self.seed(check_only=True)
        self.assertFalse(WeldingCard.objects.exists())
        self.assertFalse(JointGeometry.objects.exists())
        self.assertFalse(Part.objects.exists())
