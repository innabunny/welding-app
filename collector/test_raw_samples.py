import unittest
from unittest.mock import Mock
from raw_samples import RawIngest, parse_packet


def packet():
    return {"v": 1, "node": "node-01", "boot_id": "a" * 32,
            "points": [[0, 10000, 11000, None, 123, 456, 5.2, 10.4, 5.1, 10.3,
                        True, True, True, False]]}


class RawTests(unittest.TestCase):
    def test_power_and_unsynced_clock(self):
        key, rows = parse_packet("node-01", packet())
        self.assertEqual(key, ("node-01", "a" * 32, 0, 0))
        self.assertIsNone(rows[0][5])
        self.assertAlmostEqual(rows[0][12], 54.08)

    def test_invalid_channel_preserved(self):
        data = packet()
        data["points"][0][4] = None
        data["points"][0][6] = None
        data["points"][0][11] = False
        self.assertIsNone(parse_packet("node-01", data)[1][0][12])

    def test_reject_mismatch_and_nan(self):
        with self.assertRaises(ValueError):
            parse_packet("other", packet())
        data = packet()
        data["points"][0][6] = float("nan")
        with self.assertRaises(ValueError):
            parse_packet("node-01", data)

    def test_ack_only_after_insert_and_retry(self):
        client, ack = Mock(), Mock()
        ingest = RawIngest(client)
        key, rows = parse_packet("node-01", packet())
        self.assertTrue(ingest.enqueue(key, rows))
        self.assertTrue(ingest.enqueue(key, rows))
        client.execute.side_effect = [None, RuntimeError("database unavailable"), None]
        with self.assertLogs("raw_samples", "ERROR"):
            self.assertEqual(ingest.flush(ack), 0)
        ack.assert_not_called()
        self.assertEqual(ingest.flush(ack), 1)
        ack.assert_called_once_with("node-01", {"v": 1, "boot_id": "a" * 32,
                                               "first_seq": 0, "last_seq": 0, "count": 1})
        self.assertEqual(len(ingest.pending), 0)

    def test_bounded_queue(self):
        ingest = RawIngest(Mock(), max_packets=1)
        key, rows = parse_packet("node-01", packet())
        self.assertTrue(ingest.enqueue(key, rows))
        data = packet()
        data["points"][0][0] = 1
        self.assertFalse(ingest.enqueue(*parse_packet("node-01", data)))


if __name__ == "__main__":
    unittest.main()
