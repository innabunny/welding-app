import unittest
from dataclasses import replace
from .arc_analysis import Sample, associate, analyze_match


def trace(boot='a', offset=1000, low=False):
    rows=[]
    for k in range(1201):
        t=k/100
        arc=1<=t<=11
        s=t-1
        i=(20+80*s/2 if s<2 else 100 if s<8 else 100-80*(s-8)/2) if arc else 0
        u=2.5 if low and 5<s<7 else 10
        rows.append(Sample(boot,k,t,offset+t+.1,None,i,u,i,u,1,int(arc)))
    return rows


class ArcAnalysisTests(unittest.TestCase):
    def test_dc_and_low_voltage(self):
        data=analyze_match(associate(trace(low=True),1001,1011),'tig_dc')
        self.assertAlmostEqual(data['cycle']['main_current'],100)
        self.assertAlmostEqual(data['cycle']['rise_seconds'],2,delta=.2)
        self.assertAlmostEqual(data['cycle']['fall_seconds'],2,delta=.2)
        self.assertEqual(len(data['anomalies']),1)
        self.assertEqual(data['missing_sequence'],0)
        self.assertGreater(data['energy_j'],0)

    def test_generic_does_not_guess_physical_process(self):
        data=analyze_match(associate(trace(low=True),1001,1011),'generic')
        self.assertIsNone(data['cycle'])
        self.assertIsNone(data['energy_j'])
        self.assertEqual(data['anomalies'],[])

    def test_ambiguous_boots(self):
        self.assertIsNone(associate(trace()+trace(boot='b'),1001,1011))

    def test_no_visible_end(self):
        self.assertIsNone(associate(trace()[:1101],1001,1011))

    def test_delayed_packets(self):
        self.assertIsNone(associate([replace(p,received=p.received+10) for p in trace()],1001,1011))

    def test_gap_not_integrated(self):
        rows=[p for p in trace() if not 400<=p.seq<=420]
        data=analyze_match(associate(rows,1001,1011),'tig_dc')
        self.assertEqual(data['missing_sequence'],21)
        self.assertIsNone(data['cycle'])
        self.assertLess(data['covered_seconds'],data['duration'])

    def test_pulse_not_misclassified(self):
        rows=[replace(p,i=30,fi=30) if p.arc and p.seq%100<50 else p for p in trace()]
        self.assertIsNone(analyze_match(associate(rows,1001,1011),'tig_dc')['cycle'])

    def test_ignition_voltage_is_signed_and_diagnostic(self):
        rows=[replace(p,u=15,fu=15) if not p.arc else p for p in trace()]
        data=analyze_match(associate(rows,1001,1011),'generic')
        self.assertEqual(data['ignition']['before_voltage'],15)
        self.assertEqual(data['ignition']['after_voltage'],10)
        self.assertEqual(data['ignition']['delta_voltage'],-5)
        self.assertEqual(data['anomalies'],[])

    def test_ignition_requires_valid_pre_history(self):
        rows=[replace(p,u=None) if .7<p.t<.8 else p for p in trace()]
        data=analyze_match(associate(rows,1001,1011),'generic')
        self.assertIsNone(data['ignition'])

    def test_ignition_requires_source_on(self):
        rows=[replace(p,source=0) if p.t<.9 else p for p in trace()]
        data=analyze_match(associate(rows,1001,1011),'generic')
        self.assertIsNone(data['ignition'])
