"""Temperature sensor for the Weber Smart Probe."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_ADDRESS, DOMAIN
from .coordinator import ProbeCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Create the probe-tip temperature entity."""
    async_add_entities([WeberProbeTemperature(entry.runtime_data, entry.data[CONF_ADDRESS])])


class WeberProbeTemperature(SensorEntity):
    """Temperature measured at the metal probe tip."""

    _attr_has_entity_name = True
    _attr_name = "Probe temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_should_poll = False

    def __init__(self, coordinator: ProbeCoordinator, address: str) -> None:
        self._coordinator = coordinator
        self._attr_unique_id = f"{address}_probe_temperature"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, address)},
            manufacturer="Weber",
            model="Connect Smart Probe and Grate Sensor",
            name="Weber Smart Probe",
        )

    @property
    def native_value(self) -> float | None:
        """Return the most recently received temperature."""
        return self._coordinator.temperature

    @property
    def available(self) -> bool:
        """Mark the sensor unavailable when no live Bluetooth reading exists."""
        return self._coordinator.connected and self._coordinator.temperature is not None

    async def async_added_to_hass(self) -> None:
        """Listen for temperature or connection changes."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._coordinator.async_add_listener(self.async_write_ha_state)
        )
