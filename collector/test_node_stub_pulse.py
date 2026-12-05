"""Тесты импульсного демо, не запускают HTTP-сервер и аппаратуру."""
import unittest
from node_stub import Node, SCENARIO, PULSE_BASE_A, PULSE_PEAK_A, pulse_amperes


class NodeStubPulseTests(unittest.TestCase):
    def test_wave_reaches_peak_and_base(self):
        values = [pulse_amperes(i * 0.5) for i in range(8)]
        self.assertAlmostEqual(max(values), PULSE_PEAK_A)
        self.assertAlmostEqual(min(values), PULSE_BASE_A)

    def test_pulsed_arc_has_different_current_levels(self):
        node = Node(pulse=True)
        peak, _ = node.reading(SCENARIO[2], 0.5)
        base, _ = node.reading(SCENARIO[2], 2.0)
        self.assertGreater(peak, 205)
        self.assertLess(base, 85)

    def test_regular_mode_remains_available(self):
        node = Node(pulse=False)
        current, _ = node.reading(SCENARIO[2], 1.0)
        self.assertGreater(current, 120)
        self.assertLess(current, 180)


if __name__ == '__main__':
    unittest.main()
