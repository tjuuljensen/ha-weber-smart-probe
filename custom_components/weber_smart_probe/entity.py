"""Shared device identity and updates for Weber Smart Probe entities."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .coordinator import ProbeCoordinator


class WeberProbeEntity(Entity):
    """Subscribe to the coordinator for this probe."""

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
