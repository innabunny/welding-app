"""Чистые unit-тесты модели импульса, без БД и Django."""
import unittest

from apps.demo.pulse_waveform import current_at, samples, BASE_A, PEAK_A, SAMPLE_HZ


class PulseWaveformTests(unittest.TestCase):
    def test_base_and_peak_are_visible_in_a_period(self):
        values = [current_at(i / SAMPLE_HZ) for i in range(SAMPLE_HZ)]
        self.assertAlmostEqual(min(values), BASE_A)
        self.assertAlmostEqual(max(values), PEAK_A)

    def test_one_minute_contains_expected_number_of_points(self):
        data = list(samples(60))
        self.assertEqual(len(data), 600)
        self.assertEqual(data[0][0], 0)
        self.assertAlmostEqual(data[-1][0], 59.9)

    def test_peak_is_not_lost_before_database(self):
        data = list(samples(5))
        readings = [row[1] for row in data]
        self.assertGreater(max(readings), 215)
        self.assertLess(min(readings), 75)

    def test_other_frequency(self):
        self.assertAlmostEqual(current_at(0.1, 2), PEAK_A)
        self.assertAlmostEqual(current_at(0.4, 2), BASE_A)


if __name__ == "__main__":
    unittest.main()
