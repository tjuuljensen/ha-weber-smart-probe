"""Weber Connect Smart Probe integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_ADDRESS
from .coordinator import ProbeCoordinator

PLATFORMS = ["sensor", "binary_sensor"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the probe sensors and their Bluetooth readers."""
    coordinator = ProbeCoordinator(hass, entry.data[CONF_ADDRESS], entry.entry_id)
    entry.runtime_data = coordinator
    coordinator.async_update_signal()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(
        hass, coordinator.async_run(), f"weber_smart_probe_{entry.entry_id}"
    )
    entry.async_create_background_task(
        hass, coordinator.async_monitor_signal(), f"weber_smart_probe_signal_{entry.entry_id}"
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the entities and let Home Assistant cancel the reader tasks."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
