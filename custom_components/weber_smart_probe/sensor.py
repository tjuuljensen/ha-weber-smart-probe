"""Temperature and diagnostic sensors for the Weber Smart Probe."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_ADDRESS
from .entity import WeberProbeEntity
from .trend import Trend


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
            WeberProbeTemperatureTrend(coordinator, address),
            WeberProbeBattery(coordinator, address),
        ]
    )


class WeberProbeSensor(WeberProbeEntity, SensorEntity):
    """Share the probe's device identity and coordinator subscription."""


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


class WeberProbeTemperatureTrend(WeberProbeSensor):
    """Direction of recent changes at the probe tip."""

    _key = "temperature_trend"
    _attr_translation_key = _key
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(Trend)

    @property
    def native_value(self) -> str:
        """Return the trend for this session."""
        return self._coordinator.trend.state

    @property
    def available(self) -> bool:
        """Only report a trend while the tip has a live reading."""
        return self._coordinator.connected and self._coordinator.temperature is not None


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


class WeberProbeBattery(WeberProbeSensor):
    """Estimated battery level in the latest measurement frame."""

    _key = "battery"
    _attr_name = "Battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int | None:
        """Return the reported percentage, including zero."""
        return self._coordinator.battery

    @property
    def available(self) -> bool:
        """Require a live frame with a valid battery field."""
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
        """Report when and where the displayed signal was observed."""
        if (last_advertisement := self._coordinator.last_advertisement) is None:
            return None
        attributes = {"last_advertisement": last_advertisement.isoformat()}
        if source := self._coordinator.advertisement_source:
            attributes["advertisement_source"] = source
        return attributes
