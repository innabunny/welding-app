import unittest
from mqtt_probe import ProbeStats


def packet(seq, ts, ack=0, rtt=0):
    return {"seq": seq, "sample_ms": ts, "ack_seq": ack, "rtt_ms": rtt}


class ProbeStatsTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(ProbeStats().summary(), {"received": 0})

    def test_missing_and_duplicate(self):
        s = ProbeStats()
        for p in (packet(11, 100), packet(13, 300, 11, 20), packet(13, 300, 11, 20)):
            s.add(p)
        r = s.summary()
        self.assertEqual((r["received"], r["missing"], r["duplicates"]), (2, 1, 1))
        self.assertEqual(r["max_sample_gap_ms"], 200)
        self.assertEqual((r["rtt_count"], r["rtt_p95_ms"]), (1, 20))

    def test_late_packet_fills_gap(self):
        s = ProbeStats()
        for p in (packet(1, 100), packet(3, 300), packet(2, 200)):
            s.add(p)
        self.assertEqual(s.summary()["missing"], 0)
        self.assertEqual(s.summary()["last_seq"], 3)

    def test_ack_outside_test_ignored_and_uptime_wrap(self):
        s = ProbeStats()
        s.add(packet(20, 2**32-50))
        s.add(packet(21, 50, 19, 3))
        self.assertEqual(s.summary()["max_sample_gap_ms"], 100)
        self.assertIsNone(s.summary()["rtt_p95_ms"])

    def test_rtt_percentile(self):
        s = ProbeStats()
        for n in range(1, 22):
            s.add(packet(n, n*100, n-1, n-1))
        self.assertEqual(s.summary()["rtt_p95_ms"], 19)
        self.assertEqual(s.summary()["rtt_max_ms"], 20)
