"""Exercise sensor and connection behavior when Home Assistant is installed."""

import asyncio
from importlib.util import find_spec
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

if find_spec("homeassistant") is None:
    raise unittest.SkipTest("Requires Home Assistant with Bluetooth dependencies")

from bleak.exc import BleakError
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import UnitOfTime
from homeassistant.helpers.entity import EntityCategory

from custom_components.weber_smart_probe import coordinator, sensor
from custom_components.weber_smart_probe.const import (
    CONF_ADDRESS,
    DOMAIN,
    FIRMWARE_REVISION_CHARACTERISTIC,
    MEASUREMENT_INTERVAL_CHARACTERISTIC,
    TEMPERATURE_CHARACTERISTIC,
)

ADDRESS = "00:11:22:33:44:55"
FRAME = bytearray.fromhex("46 02 00 00 64 02 f9 00 0e 01")


class TestDiagnostics(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.probe = coordinator.ProbeCoordinator(Mock(), ADDRESS, "entry")
        entry = SimpleNamespace(runtime_data=self.probe, data={CONF_ADDRESS: ADDRESS})
        entities = []
        await sensor.async_setup_entry(self.probe.hass, entry, entities.extend)
        self.tip, self.body, self.interval, self.signal = entities

    async def test_entity_identity_and_body_data(self) -> None:
        self.assertEqual(self.tip.unique_id, f"{ADDRESS}_probe_temperature")
        self.assertEqual(
            self.signal.unique_id, f"{ADDRESS}_last_advertised_signal_strength"
        )
        for entity in (self.body, self.interval):
            self.assertEqual(entity.device_info, self.tip.device_info)
            self.assertEqual(entity.entity_category, EntityCategory.DIAGNOSTIC)
            self.assertFalse(entity.available)
        self.assertEqual(self.body.device_class, SensorDeviceClass.TEMPERATURE)
        self.assertEqual(self.interval.device_class, SensorDeviceClass.DURATION)
        self.assertEqual(self.interval.native_unit_of_measurement, UnitOfTime.SECONDS)
        self.probe._handle_frame(None, FRAME)
        self.assertTrue(self.body.available)
        self.assertEqual(self.body.native_value, 27.0)
        self.probe._handle_frame(None, FRAME[:8] + b"\xff\x7f")
        self.assertFalse(self.body.available)
        self.assertTrue(self.tip.available)
        self.assertEqual(self.tip.native_value, 24.9)

    async def test_optional_reads_fail_independently(self) -> None:
        client = AsyncMock()
        client.read_gatt_char.side_effect = [
            BleakError("missing interval"),
            b"2.0.7",
            b"\x02\x00",
            TimeoutError(),
        ]
        with patch.object(coordinator.dr, "async_get") as get_registry:
            registry = get_registry.return_value
            registry.async_get_device_by_identifier.return_value = SimpleNamespace(
                id="device", sw_version=None
            )
            await self.probe._async_read_diagnostics(client)
            self.assertFalse(self.interval.available)
            registry.async_get_device_by_identifier.assert_called_once_with(
                (DOMAIN, ADDRESS), "entry"
            )
            await self.probe._async_read_diagnostics(client)
            self.assertTrue(self.interval.available)
            self.assertEqual(self.interval.native_value, 2)
            registry.async_update_device.assert_called_once_with("device", sw_version="2.0.7")

    async def test_reconnect_with_missing_interval_and_unreadable_firmware(self) -> None:
        client = AsyncMock()
        client.read_gatt_char.side_effect = [
            FRAME, b"\x02\x00", b"", FRAME, BleakError("missing"), TimeoutError()
        ]
        states = []
        self.probe.async_add_listener(
            lambda: states.append(
                (self.tip.available, self.body.available, self.interval.native_value)
            )
        )

        async def connect(*args, disconnected_callback, **kwargs):
            asyncio.get_running_loop().call_soon(disconnected_callback, client)
            return client

        with (
            patch.object(coordinator.bluetooth, "async_ble_device_from_address"),
            patch.object(coordinator, "establish_connection", connect),
            patch.object(
                coordinator.asyncio, "sleep", side_effect=[None, asyncio.CancelledError]
            ),
            self.assertRaises(asyncio.CancelledError),
        ):
            async with asyncio.timeout(2):
                await self.probe.async_run()

        self.assertEqual(
            [call.args[0] for call in client.read_gatt_char.await_args_list],
            [
                TEMPERATURE_CHARACTERISTIC,
                MEASUREMENT_INTERVAL_CHARACTERISTIC,
                FIRMWARE_REVISION_CHARACTERISTIC,
            ] * 2,
        )
        self.assertEqual(
            states,
            [
                (True, True, None),
                (True, True, 2),
                (False, False, None),
                (True, True, None),
                (False, False, None),
            ],
        )
