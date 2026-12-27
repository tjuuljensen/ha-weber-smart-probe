"""Maintain a local Bluetooth connection to a Weber Smart Probe."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from time import monotonic

from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .const import (
    DOMAIN,
    FIRMWARE_REVISION_CHARACTERISTIC,
    MEASUREMENT_INTERVAL_CHARACTERISTIC,
    TEMPERATURE_CHARACTERISTIC,
)
from .protocol import (
    battery_percentage,
    body_temperature_celsius,
    firmware_revision,
    measurement_interval_seconds,
    probe_temperature_celsius,
)
from .trend import TemperatureTrend

_LOGGER = logging.getLogger(__name__)
_RECONNECT_DELAY = 30
_READ_INTERVAL = 60
_SIGNAL_INTERVAL = 15


class ProbeCoordinator:
    """Keep the latest probe temperature and notify entities of changes."""

    def __init__(self, hass: HomeAssistant, address: str, entry_id: str) -> None:
        self.hass = hass
        self.address = address
        self._entry_id = entry_id
        self.battery: int | None = None
        self.temperature: float | None = None
        self.trend = TemperatureTrend()
        self.body_temperature: float | None = None
        self.measurement_interval: int | None = None
        self.last_measurement_at: datetime | None = None
        self.connected = False
        self.advertisement_rssi: int | None = None
        self.advertisement_source: str | None = None
        self.last_advertisement: datetime | None = None
        self._advertisement_time: float | None = None
        self._listeners: set[Callable[[], None]] = set()

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Subscribe to temperature and connection changes."""
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    @callback
    def _notify_listeners(self) -> None:
        for listener in self._listeners:
            listener()

    @callback
    def _handle_frame(self, _characteristic: object, payload: bytearray) -> None:
        battery = battery_percentage(payload)
        temperature = probe_temperature_celsius(payload)
        if temperature is None and battery != 0:
            _LOGGER.debug("Ignoring unrecognized temperature frame from %s", self.address)
            return
        self.battery = battery
        self.temperature = temperature
        self.body_temperature = body_temperature_celsius(payload)
        if temperature is None:
            self.trend = TemperatureTrend()
        else:
            self.trend.update(monotonic(), temperature)
            self.last_measurement_at = datetime.now(timezone.utc)
        self.connected = True
        self._notify_listeners()

    @property
    def connection_source(self) -> str | None:
        """Identify the live connection from the scanners' in-memory slot lists."""
        if not self.connected:
            return None

        # HA can route a connection through a different scanner than the one
        # that heard the advertisement. Slot reports can also arrive late.
        sources = {
            scanner.source
            for scanner in bluetooth.async_current_scanners(self.hass)
            if (slots := scanner.get_allocations()) and self.address in slots.allocated
        }
        return sources.pop() if len(sources) == 1 else None

    @callback
    def async_update_signal(self) -> None:
        """Record the latest advertisement seen by a connectable scanner."""
        service_info = bluetooth.async_last_service_info(
            self.hass, self.address, connectable=True
        )
        if service_info is None or (
            service_info.time == self._advertisement_time
            and service_info.source == self.advertisement_source
        ):
            return
        age = max(0.0, monotonic() - service_info.time)
        self._advertisement_time = service_info.time
        self.advertisement_rssi = service_info.rssi
        self.advertisement_source = service_info.source
        self.last_advertisement = datetime.now(timezone.utc) - timedelta(seconds=age)
        self._notify_listeners()

    async def async_monitor_signal(self) -> None:
        """Check cached advertisements, including RSSI-only updates."""
        while True:
            self.async_update_signal()
            await asyncio.sleep(_SIGNAL_INTERVAL)

    async def async_run(self) -> None:
        """Reconnect after temporary loss of the device or Bluetooth adapter."""
        while True:
            device = bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
            if device is not None:
                try:
                    await self._async_session(device)
                except (BleakError, OSError, TimeoutError) as err:
                    _LOGGER.debug("Could not read Weber Smart Probe %s: %s", self.address, err)
            if self.connected or self.measurement_interval is not None:
                self.connected = False
                self.trend = TemperatureTrend()
                self.measurement_interval = None
                self._notify_listeners()
            await asyncio.sleep(_RECONNECT_DELAY)

    async def _async_read_optional(
        self, client: BleakClientWithServiceCache, uuid: str
    ) -> bytes | bytearray:
        """Keep missing or unresponsive diagnostics from breaking the session."""
        try:
            async with asyncio.timeout(10):
                return await client.read_gatt_char(uuid)
        except (BleakError, OSError, TimeoutError) as err:
            _LOGGER.debug("Could not read %s from %s: %s", uuid, self.address, err)
            return b""

    async def _async_read_diagnostics(self, client: BleakClientWithServiceCache) -> None:
        """Refresh connection settings and the registered device's firmware."""
        interval = measurement_interval_seconds(
            await self._async_read_optional(client, MEASUREMENT_INTERVAL_CHARACTERISTIC)
        )
        if interval != self.measurement_interval:
            self.measurement_interval = interval
            self._notify_listeners()

        version = firmware_revision(
            await self._async_read_optional(client, FIRMWARE_REVISION_CHARACTERISTIC)
        )
        if version is not None:
            registry = dr.async_get(self.hass)
            device = registry.async_get_device_by_identifier(
                (DOMAIN, self.address), self._entry_id
            )
            if device is not None and device.sw_version != version:
                registry.async_update_device(device.id, sw_version=version)

    async def _async_session(self, device: BLEDevice) -> None:
        disconnected = asyncio.Event()
        client = await establish_connection(
            BleakClientWithServiceCache,
            device,
            name=f"Weber Smart Probe {self.address}",
            disconnected_callback=lambda _client: disconnected.set(),
            max_attempts=3,
            timeout=15,
        )
        try:
            await client.start_notify(TEMPERATURE_CHARACTERISTIC, self._handle_frame)
            self._handle_frame(
                TEMPERATURE_CHARACTERISTIC,
                await client.read_gatt_char(TEMPERATURE_CHARACTERISTIC),
            )
            await self._async_read_diagnostics(client)
            while not disconnected.is_set():
                try:
                    await asyncio.wait_for(disconnected.wait(), timeout=_READ_INTERVAL)
                except TimeoutError:
                    self._handle_frame(
                        TEMPERATURE_CHARACTERISTIC,
                        await client.read_gatt_char(TEMPERATURE_CHARACTERISTIC),
                    )
        finally:
            await client.disconnect()
