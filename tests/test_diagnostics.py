"""Exercise sensor and connection behavior when Home Assistant is installed."""

import asyncio
from importlib.util import find_spec
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

if find_spec("homeassistant") is None:
    raise unittest.SkipTest("Requires Home Assistant with Bluetooth dependencies")

from bleak.exc import BleakError
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfTime
from homeassistant.helpers.entity import EntityCategory

from custom_components.weber_smart_probe import binary_sensor, coordinator, sensor
from custom_components.weber_smart_probe.const import (
    CONF_ADDRESS,
    DOMAIN,
    FIRMWARE_REVISION_CHARACTERISTIC,
    MEASUREMENT_INTERVAL_CHARACTERISTIC,
    TEMPERATURE_CHARACTERISTIC,
)

ADDRESS = "00:11:22:33:44:55"
LOCAL = "00:11:22:33:44:66"
PROXY = "00:11:22:33:44:77"
FRAME = bytearray.fromhex("46 02 00 00 64 02 f9 00 0e 01")
DEPLETED = bytearray.fromhex("89 00 00 30 00 00 00 00 00 00")
RESTORED = bytearray.fromhex("40 00 00 20 64 02 f0 00 1b 01")


class TestDiagnostics(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.probe = coordinator.ProbeCoordinator(Mock(), ADDRESS, "entry")
        entry = SimpleNamespace(runtime_data=self.probe, data={CONF_ADDRESS: ADDRESS})
        entities = []
        await sensor.async_setup_entry(self.probe.hass, entry, entities.extend)
        self.tip, self.body, self.interval, self.signal, self.trend, self.battery = entities
        # SensorEntity.state checks the platform for translated units.
        self.trend.platform_data = SimpleNamespace(
            domain="sensor", platform_name=DOMAIN, default_language_platform_translations={}
        )
        binaries = []
        await binary_sensor.async_setup_entry(self.probe.hass, entry, binaries.extend)
        (self.connectivity,) = binaries

    async def test_connectivity_and_tip_trend(self) -> None:
        self.assertEqual(self.connectivity.unique_id, f"{ADDRESS}_connectivity")
        self.assertEqual(self.connectivity.device_class, BinarySensorDeviceClass.CONNECTIVITY)
        self.assertEqual(self.connectivity.entity_category, EntityCategory.DIAGNOSTIC)
        self.assertTrue(self.connectivity.available)
        self.assertEqual(self.trend.unique_id, f"{ADDRESS}_temperature_trend")
        self.assertEqual(self.trend.device_class, SensorDeviceClass.ENUM)
        self.assertCountEqual(
            self.trend.options, ["initializing", "heating", "cooling", "stabilizing", "stable"]
        )
        for entity in (self.connectivity, self.trend):
            self.assertEqual(entity.device_info, self.tip.device_info)
            self.assertFalse(entity.should_poll)
        self.probe._handle_frame(None, FRAME[:5])
        self.assertFalse(self.connectivity.is_on)
        self.assertFalse(self.trend.available)
        with patch.object(coordinator, "monotonic", side_effect=[0, 15, 30]):
            self.probe._handle_frame(None, FRAME)
            self.assertTrue(self.connectivity.is_on)
            self.assertTrue(self.trend.available)
            self.assertEqual(self.trend.native_value, "initializing")
            self.probe._handle_frame(None, FRAME)
            self.probe._handle_frame(None, FRAME[:6] + b"\x03\x01\xff\x7f")
            self.assertEqual(self.trend.state, "heating")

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

    async def test_depleted_battery_on_first_frame(self) -> None:
        self.assertEqual(self.battery.unique_id, f"{ADDRESS}_battery")
        self.assertEqual(self.battery.device_class, SensorDeviceClass.BATTERY)
        self.assertEqual(self.battery.state_class, SensorStateClass.MEASUREMENT)
        self.assertEqual(self.battery.native_unit_of_measurement, PERCENTAGE)
        self.assertEqual(self.battery.entity_category, EntityCategory.DIAGNOSTIC)
        self.assertFalse(self.battery.available)
        self.probe._handle_frame(None, DEPLETED)
        self.assertTrue(self.battery.available)
        self.assertEqual(self.battery.native_value, 0)
        self.assertTrue(self.connectivity.is_on)
        self.assertIsNone(self.tip.extra_state_attributes)
        for entity in (self.tip, self.body, self.trend):
            self.assertFalse(entity.available)

    async def test_depletion_and_recovery(self) -> None:
        with patch.object(coordinator, "monotonic", side_effect=[0, 15, 30, 45]):
            for _ in range(3):
                self.probe._handle_frame(None, FRAME)
            self.assertEqual(self.trend.state, "stable")
            last_valid = self.probe.last_measurement_at
            listener = Mock()
            self.probe.async_add_listener(listener)
            self.probe._handle_frame(None, DEPLETED)
            listener.assert_called_once_with()
            self.assertEqual(self.probe.last_measurement_at, last_valid)
            self.assertEqual(self.battery.native_value, 0)
            for entity in (self.tip, self.body, self.trend):
                self.assertFalse(entity.available)
            self.probe._handle_frame(None, RESTORED)
        for entity in (self.tip, self.body, self.trend, self.battery):
            self.assertTrue(entity.available)
        self.assertEqual(self.battery.native_value, 100)
        self.assertEqual(self.tip.native_value, 24.0)
        self.assertEqual(self.body.native_value, 28.3)
        self.assertEqual(self.trend.state, "initializing")

    async def test_invalid_battery_only_affects_battery_sensor(self) -> None:
        self.probe._handle_frame(None, FRAME)
        invalid = FRAME.copy()
        invalid[4] = 255
        self.probe._handle_frame(None, invalid)
        self.assertFalse(self.battery.available)
        self.assertTrue(self.tip.available)
        self.assertTrue(self.body.available)

    async def test_advertisement_and_connection_can_use_different_adapters(self) -> None:
        local = Mock(source=LOCAL)
        proxy = Mock(source=PROXY)
        local.get_allocations.return_value = SimpleNamespace(allocated=[])
        proxy.get_allocations.return_value = SimpleNamespace(allocated=[ADDRESS])
        received = coordinator.monotonic()
        with (
            patch.object(coordinator.bluetooth, "async_last_service_info") as latest,
            patch.object(
                coordinator.bluetooth, "async_current_scanners", return_value=[local, proxy]
            ),
        ):
            self.assertIsNone(self.signal.extra_state_attributes)
            self.assertIsNone(self.connectivity.extra_state_attributes)
            latest.return_value = SimpleNamespace(time=received, source=LOCAL, rssi=-78)
            self.probe.async_update_signal()
            self.probe._handle_frame(None, FRAME)
            self.assertEqual(self.signal.native_value, -78)
            self.assertEqual(
                self.signal.extra_state_attributes,
                {
                    "last_advertisement": self.probe.last_advertisement.isoformat(),
                    "advertisement_source": LOCAL,
                },
            )
            self.assertEqual(
                self.connectivity.extra_state_attributes, {"connection_source": PROXY}
            )

            # A different scanner can report the same packet at the same time.
            latest.return_value = SimpleNamespace(time=received, source=PROXY, rssi=-55)
            self.probe.async_update_signal()
            latest.return_value = None
            self.probe.async_update_signal()
            self.assertEqual(self.signal.native_value, -55)
            self.assertEqual(self.signal.extra_state_attributes["advertisement_source"], PROXY)

    async def test_missing_and_ambiguous_connection_slots(self) -> None:
        local = Mock(source=LOCAL)
        proxy = Mock(source=PROXY)
        local.get_allocations.return_value = None
        proxy.get_allocations.return_value = SimpleNamespace(allocated=[LOCAL])
        with patch.object(
            coordinator.bluetooth, "async_current_scanners", return_value=[local, proxy]
        ):
            self.probe._handle_frame(None, FRAME)
            self.assertTrue(self.connectivity.is_on)
            self.assertIsNone(self.connectivity.extra_state_attributes)
            local.get_allocations.return_value = SimpleNamespace(allocated=[ADDRESS])
            self.assertEqual(
                self.connectivity.extra_state_attributes, {"connection_source": LOCAL}
            )
            proxy.get_allocations.return_value = SimpleNamespace(allocated=[ADDRESS])
            self.assertIsNone(self.connectivity.extra_state_attributes)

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
        # Deliver two notifications before the first explicit read, so the
        # first session has a trend that must be cleared on disconnect.
        async def start_notify(characteristic, callback):
            if client.start_notify.await_count == 1:
                callback(characteristic, FRAME)
                callback(characteristic, FRAME)

        client.start_notify.side_effect = start_notify
        states = []
        connections = []
        sources = []
        scanner = Mock(source=PROXY)
        scanner.get_allocations.return_value = SimpleNamespace(allocated=[ADDRESS])
        self.probe.async_add_listener(
            lambda: sources.append(self.connectivity.extra_state_attributes)
        )
        self.probe.async_add_listener(
            lambda: connections.append(
                (self.connectivity.state, self.trend.state if self.trend.available else None)
            )
        )
        self.probe.async_add_listener(
            lambda: states.append(
                (self.tip.available, self.body.available, self.interval.native_value)
            )
        )

        async def connect(*args, disconnected_callback, **kwargs):
            scanner.source = LOCAL if connections else PROXY
            asyncio.get_running_loop().call_soon(disconnected_callback, client)
            return client

        with (
            patch.object(coordinator.bluetooth, "async_ble_device_from_address"),
            patch.object(coordinator.bluetooth, "async_current_scanners", return_value=[scanner]),
            patch.object(coordinator, "establish_connection", connect),
            patch.object(coordinator, "monotonic", side_effect=[0, 15, 30, 45]),
            patch.object(
                coordinator.asyncio, "sleep", side_effect=[None, asyncio.CancelledError]
            ),
            self.assertRaises(asyncio.CancelledError),
        ):
            async with asyncio.timeout(2):
                await self.probe.async_run()

        self.assertEqual(
            sources,
            [{"connection_source": PROXY}] * 4 + [None, {"connection_source": LOCAL}, None],
        )
        self.assertEqual(
            connections,
            [
                ("on", "initializing"),
                ("on", "initializing"),
                ("on", "stable"),
                ("on", "stable"),
                ("off", None),
                ("on", "initializing"),
                ("off", None),
            ],
        )
        self.assertTrue(self.connectivity.available)
        self.assertFalse(self.battery.available)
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
                (True, True, None),
                (True, True, None),
                (True, True, 2),
                (False, False, None),
                (True, True, None),
                (False, False, None),
            ],
        )
