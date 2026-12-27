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

    def test_body_temperature_tracks_housing_independently(self) -> None:
        for frame, tip, body in (
            ("c9 00 00 b0 64 02 5e 01 09 01", 35.0, 26.5),
            ("b5 01 00 00 64 02 ff 00 f8 00", 25.5, 24.8),
            ("46 02 00 00 64 02 f9 00 0e 01", 24.9, 27.0),
        ):
            with self.subTest(frame=frame):
                payload = bytearray.fromhex(frame)
                self.assertEqual(protocol.probe_temperature_celsius(payload), tip)
                self.assertEqual(protocol.body_temperature_celsius(payload), body)

    def test_invalid_body_does_not_invalidate_tip(self) -> None:
        payload = bytes.fromhex("46 02 00 00 64 02 f9 00 ff 7f")
        self.assertIsNone(protocol.body_temperature_celsius(payload))
        self.assertEqual(protocol.probe_temperature_celsius(payload), 24.9)
        self.assertIsNone(protocol.body_temperature_celsius(payload[:-1]))
        self.assertIsNone(protocol.body_temperature_celsius(payload + b"\x00"))

    def test_rejects_unknown_frame_length_and_out_of_range_value(self) -> None:
        self.assertIsNone(protocol.probe_temperature_celsius(b"\x00" * 9))
        self.assertIsNone(protocol.probe_temperature_celsius(b"\x00" * 11))
        self.assertIsNone(
            protocol.probe_temperature_celsius(bytes.fromhex("c9 00 00 b0 64 02 ff 7f 09 01"))
        )


class TestBattery(unittest.TestCase):
    """Compare depleted and full battery captures with boundary cases."""

    def test_battery_swap(self) -> None:
        depleted = bytes.fromhex("89 00 00 30 00 00 00 00 00 00")
        restored = bytes.fromhex("40 00 00 20 64 02 f0 00 1b 01")
        self.assertEqual(protocol.battery_percentage(depleted), 0)
        self.assertIsNone(protocol.probe_temperature_celsius(depleted))
        self.assertIsNone(protocol.body_temperature_celsius(depleted))
        self.assertEqual(protocol.battery_percentage(restored), 100)
        self.assertEqual(protocol.probe_temperature_celsius(restored), 24.0)
        self.assertEqual(protocol.body_temperature_celsius(restored), 28.3)

    def test_zero_degrees_and_invalid_battery(self) -> None:
        frame = bytearray.fromhex("40 00 00 20 01 02 00 00 00 00")
        self.assertEqual(protocol.battery_percentage(frame), 1)
        self.assertEqual(protocol.probe_temperature_celsius(frame), 0.0)
        self.assertEqual(protocol.body_temperature_celsius(frame), 0.0)
        self.assertIsNone(protocol.battery_percentage(frame[:4]))
        self.assertIsNone(protocol.battery_percentage(frame + b"\x00"))
        frame[4] = 101
        self.assertIsNone(protocol.battery_percentage(frame))
        self.assertEqual(protocol.probe_temperature_celsius(frame), 0.0)


class TestDeviceCharacteristics(unittest.TestCase):
    """Verify optional GATT values independently of the notification frame."""

    def test_interval_is_unsigned_little_endian_seconds(self) -> None:
        self.assertEqual(protocol.measurement_interval_seconds(b"\x02\x00"), 2)
        self.assertEqual(protocol.measurement_interval_seconds(b"\x00\x01"), 256)
        for value in (b"", b"\x02", b"\x00\x00", b"\x02\x00\x00"):
            self.assertIsNone(protocol.measurement_interval_seconds(value))

    def test_firmware_revision(self) -> None:
        self.assertEqual(protocol.firmware_revision(b"2.0.7"), "2.0.7")
        self.assertEqual(protocol.firmware_revision(bytearray(b"2.1.0\x00")), "2.1.0")
        for value in (b"", b" ", b"\xff", b"\x00", b"2\x00.7"):
            self.assertIsNone(protocol.firmware_revision(value))


if __name__ == "__main__":
    unittest.main()
