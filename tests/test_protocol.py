"""Tests based on frames observed from a Weber Smart Probe."""

import importlib.util
from pathlib import Path
import unittest

MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components/weber_smart_probe/protocol.py"
)
spec = importlib.util.spec_from_file_location("weber_probe_protocol", MODULE_PATH)
assert spec is not None and spec.loader is not None
protocol = importlib.util.module_from_spec(spec)
spec.loader.exec_module(protocol)


class TestProbeTemperature(unittest.TestCase):
    """Verify the observed temperature offset and byte order."""

    def test_room_temperature_frame(self) -> None:
        self.assertEqual(
            protocol.probe_temperature_celsius(bytes.fromhex("c9 00 00 b0 64 02 11 01 09 01")),
            27.3,
        )

    def test_warmed_tip_frame(self) -> None:
        self.assertEqual(
            protocol.probe_temperature_celsius(bytes.fromhex("c9 00 00 b0 64 02 5e 01 09 01")),
            35.0,
        )

    def test_rejects_unknown_frame_length_and_out_of_range_value(self) -> None:
        self.assertIsNone(protocol.probe_temperature_celsius(b"\x00" * 9))
        self.assertIsNone(protocol.probe_temperature_celsius(b"\x00" * 11))
        self.assertIsNone(
            protocol.probe_temperature_celsius(bytes.fromhex("c9 00 00 b0 64 02 ff 7f 09 01"))
        )


if __name__ == "__main__":
    unittest.main()
