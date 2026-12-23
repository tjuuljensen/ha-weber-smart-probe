"""Exercise tip trends without requiring Home Assistant or a Bluetooth adapter."""

import importlib.util
from pathlib import Path
import unittest

MODULE_PATH = Path(__file__).resolve().parents[1] / "custom_components/weber_smart_probe/trend.py"
spec = importlib.util.spec_from_file_location("weber_probe_trend", MODULE_PATH)
assert spec is not None and spec.loader is not None
trend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trend)


class TestTemperatureTrend(unittest.TestCase):
    def setUp(self) -> None:
        self.trend = trend.TemperatureTrend()

    def test_waits_for_three_samples_over_thirty_seconds(self) -> None:
        for second in (0, 7, 29):
            self.trend.update(second, 20.0)
            self.assertEqual(self.trend.state, "initializing")
        self.trend.update(30, 20.0)
        self.assertEqual(self.trend.state, "stable")
        for second in (100, 140):
            self.trend.update(second, 60.0)
            self.assertEqual(self.trend.state, "initializing")

    def test_uneven_readings_and_reversal(self) -> None:
        for second in (0, 1, 2, 15, 30):
            self.trend.update(second, 20 + second / 60)
        self.assertEqual(self.trend.state, "heating")
        for second in (38, 50, 60, 75, 90):
            self.trend.update(second, 20.5 - (second - 30) / 60)
        self.assertEqual(self.trend.state, "cooling")

    def test_small_fluctuations_stay_stable(self) -> None:
        for second in range(0, 121, 2):
            self.trend.update(second, 20.0 if second % 4 else 20.1)
            if second >= 30:
                self.assertEqual(self.trend.state, "stable")

    def test_hysteresis_and_settling_in_both_directions(self) -> None:
        for direction, state in ((1, "heating"), (-1, "cooling")):
            with self.subTest(state=state):
                tracker = trend.TemperatureTrend()
                for second in range(0, 61, 2):
                    tracker.update(second, 20 + direction * second / 60)
                self.assertEqual(tracker.state, state)
                # 0.2 °C/min sustains an existing trend but cannot start one.
                for second in range(62, 121, 2):
                    tracker.update(second, 20 + direction * (1 + (second - 60) / 300))
                self.assertEqual(tracker.state, state)
                for second in range(122, 181, 2):
                    tracker.update(second, 20 + direction * 1.2)
                    if tracker.state == "stabilizing":
                        break
                self.assertEqual(tracker.state, "stabilizing")
                tracker.update(second + 19, 20 + direction * 1.2)
                self.assertEqual(tracker.state, "stabilizing")
                tracker.update(second + 20, 20 + direction * 1.2)
                self.assertEqual(tracker.state, "stable")
                for elapsed in range(22, 101, 2):
                    tracker.update(second + elapsed, 20 + direction * (1.2 + (elapsed - 20) / 300))
                    self.assertEqual(tracker.state, "stable")
