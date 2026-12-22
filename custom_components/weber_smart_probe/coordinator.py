"""Maintain a local Bluetooth connection to a Weber Smart Probe."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant, callback

from .const import TEMPERATURE_CHARACTERISTIC
from .protocol import probe_temperature_celsius

_LOGGER = logging.getLogger(__name__)
_RECONNECT_DELAY = 30
_READ_INTERVAL = 60


class ProbeCoordinator:
    """Keep the latest probe temperature and notify entities of changes."""

    def __init__(self, hass: HomeAssistant, address: str) -> None:
        self.hass = hass
        self.address = address
        self.temperature: float | None = None
        self.connected = False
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
        temperature = probe_temperature_celsius(payload)
        if temperature is None:
            _LOGGER.debug("Ignoring unrecognized temperature frame from %s", self.address)
            return
        if self.temperature != temperature or not self.connected:
            self.temperature = temperature
            self.connected = True
            self._notify_listeners()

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
            if self.connected:
                self.connected = False
                self._notify_listeners()
            await asyncio.sleep(_RECONNECT_DELAY)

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
