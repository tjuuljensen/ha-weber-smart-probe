"""Bluetooth connectivity for the Weber Smart Probe."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_ADDRESS
from .entity import WeberProbeEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add the connectivity diagnostic to the probe device."""
    async_add_entities([WeberProbeConnectivity(entry.runtime_data, entry.data[CONF_ADDRESS])])


class WeberProbeConnectivity(WeberProbeEntity, BinarySensorEntity):
    """Report whether the current Bluetooth session has delivered a reading."""

    _key = "connectivity"
    _attr_translation_key = _key
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self) -> bool:
        """Remain available when the probe disconnects."""
        return self._coordinator.connected

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Identify the adapter holding the connection when known."""
        if source := self._coordinator.connection_source:
            return {"connection_source": source}
        return None
