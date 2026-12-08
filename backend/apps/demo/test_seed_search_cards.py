"""Integration checks: run in the portal's Django test environment."""
from decimal import Decimal as D
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.equipment.models import Equipment, SpeedUnit
from apps.materials.models import FillerMaterial, GasFlux, Material
from apps.methods.models import WeldingMethod
from apps.weldingcards.engineering import card_record
from apps.weldingcards.exploratory import explore_records
from apps.weldingcards.models import WeldingCard


class SeedSearchCardsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.steel = Material.objects.create(marka='12Х18Н10Т')
        cls.vns = Material.objects.create(marka='06Х15Н6МВФБ (ВНС-16)')
        unit = SpeedUnit.objects.create(code='m_per_h', name='м/ч', to_m_per_h=D(1))
        for code in ('tig1', 'tig2', 'tig3', 'mig'):
            method = WeldingMethod.objects.create(pk=code, name=code, process='mig' if code == 'mig' else 'tig')
            eq = Equipment.objects.create(name=code, method=method, has_pulse=True)
            eq.speed_units.add(unit)
        for mark in ('Св-04Х19Н11М3', 'Св-08Х20Н9Г7Т', 'Св-06Х15Н60М15'):
            FillerMaterial.objects.create(marka=mark, kind=FillerMaterial.Kind.WIRE, diameter=D('1.6'))
        FillerMaterial.objects.create(marka='ЭВИ-1', kind=FillerMaterial.Kind.TUNGSTEN, diameter=D('2'))
        GasFlux.objects.create(kind=GasFlux.Kind.GAS, value='Аргон')

    def seed(self, **kwargs):
        call_command('seed_search_cards', count=1, stdout=StringIO(), **kwargs)

    def test_group_data_and_search_median(self):
        self.seed(groups=True)
        self.assertEqual(WeldingCard.objects.count(), 31)
        cards = WeldingCard.objects.filter(card_no__in=[f'QA-TK-{i:04d}' for i in range(316, 321)])
        self.assertEqual(cards.count(), 5)
        for card in cards:
            self.assertEqual(card.groove_root, D(2))
            self.assertTrue(card.groove_svg)
            self.assertTrue(card.filler_text)
            self.assertTrue(card.tungsten_text)
            self.assertTrue(card.shield_gas_text)
            self.assertTrue(all(p.filler_diameter and p.speed_min and p.gas_flow_min for p in card.passes.all()))
        records = [card_record(c, material_id=self.steel.pk) for c in cards]
        result = explore_records(records, material=self.steel.marka, goal='mode', thickness=D(12))
        self.assertEqual(len(result['examples']), 1)
        self.assertEqual(result['examples'][0]['comparable_count'], 5)
        self.assertEqual(len(set(c.passes.get(no=1).current_min for c in cards)), 5)
        self.seed(groups=True, refresh=True)
        self.assertEqual(WeldingCard.objects.count(), 31)

    def test_refresh_fills_missing_but_preserves_existing_values(self):
        self.seed()
        card = WeldingCard.objects.get(card_no='QA-TK-0001')
        WeldingCard.objects.filter(pk=card.pk).update(is_released=False, filler=None, filler_text='', heat_treatment='Особая обработка')
        card.passes.update(filler_diameter=None)
        self.seed(refresh=True)
        card.refresh_from_db()
        self.assertTrue(card.filler_text)
        self.assertEqual(card.heat_treatment, 'Особая обработка')
        self.assertTrue(all(p.filler_diameter for p in card.passes.all()))
