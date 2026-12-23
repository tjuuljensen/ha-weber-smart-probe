"""Temperature and diagnostic sensors for the Weber Smart Probe."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_ADDRESS, DOMAIN
from .coordinator import ProbeCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Create the probe temperature and diagnostic entities."""
    coordinator = entry.runtime_data
    address = entry.data[CONF_ADDRESS]
    async_add_entities(
        [
            WeberProbeTemperature(coordinator, address),
            WeberProbeBodyTemperature(coordinator, address),
            WeberProbeMeasurementInterval(coordinator, address),
            WeberProbeSignal(coordinator, address),
        ]
    )


class WeberProbeSensor(SensorEntity):
    """Share the probe's device identity and coordinator subscription."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _key: str

    def __init__(self, coordinator: ProbeCoordinator, address: str) -> None:
        self._coordinator = coordinator
        self._attr_unique_id = f"{address}_{self._key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, address)},
            manufacturer="Weber",
            model="Connect Smart Probe and Grate Sensor",
            name="Weber Smart Probe",
        )

    async def async_added_to_hass(self) -> None:
        """Listen for changes until the entity is removed."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._coordinator.async_add_listener(self.async_write_ha_state)
        )


class WeberProbeTemperature(WeberProbeSensor):
    """Temperature measured at the metal probe tip."""

    _key = "probe_temperature"
    _attr_name = "Probe temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | None:
        """Return the most recently received temperature."""
        return self._coordinator.temperature

    @property
    def available(self) -> bool:
        """Mark the sensor unavailable when no live Bluetooth reading exists."""
        return self._coordinator.connected and self._coordinator.temperature is not None

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Expose the time of the most recent valid temperature reading."""
        if (last_measurement_at := self._coordinator.last_measurement_at) is None:
            return None
        return {"last_measurement_at": last_measurement_at.isoformat()}


class WeberProbeBodyTemperature(WeberProbeSensor):
    """Temperature of the probe's electronics housing."""

    _key = "body_temperature"
    _attr_name = "Body temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | None:
        """Return the housing temperature from the latest measurement."""
        return self._coordinator.body_temperature

    @property
    def available(self) -> bool:
        """Require a live frame with a valid body field."""
        return self._coordinator.connected and self.native_value is not None


class WeberProbeMeasurementInterval(WeberProbeSensor):
    """Sampling interval reported by the probe."""

    _key = "measurement_interval"
    _attr_name = "Measurement interval"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS

    @property
    def native_value(self) -> int | None:
        """Return the current session's interval in seconds."""
        return self._coordinator.measurement_interval

    @property
    def available(self) -> bool:
        """Only show intervals read during this connection."""
        return self.native_value is not None


class WeberProbeSignal(WeberProbeSensor):
    """Signal strength of the most recently received Bluetooth advertisement."""

    _key = "last_advertised_signal_strength"
    _attr_name = "Last advertised signal strength"
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int | None:
        """Return the last advertised RSSI in dBm."""
        return self._coordinator.advertisement_rssi

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Expose when the signal strength was observed."""
        if (last_advertisement := self._coordinator.last_advertisement) is None:
            return None
        return {"last_advertisement": last_advertisement.isoformat()}
