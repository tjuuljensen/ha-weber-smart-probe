"""Config flow for Weber Smart Probe."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components import bluetooth
from homeassistant.data_entry_flow import FlowResult

from .const import ADVERTISEMENT_UUID, CONF_ADDRESS, DOMAIN, MANUFACTURER_ID


def _is_supported(info: bluetooth.BluetoothServiceInfoBleak) -> bool:
    """Require both observed identifiers to avoid claiming other Weber devices."""
    return (
        MANUFACTURER_ID in info.manufacturer_data
        and ADVERTISEMENT_UUID in (uuid.lower() for uuid in info.service_uuids)
    )


class WeberSmartProbeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Discover a locally reachable Smart Probe."""

    VERSION = 1

    def __init__(self) -> None:
        self._address: str | None = None
        self._name = "Weber Smart Probe"

    async def async_step_bluetooth(
        self, discovery_info: bluetooth.BluetoothServiceInfoBleak
    ) -> FlowResult:
        """Handle a matching Bluetooth advertisement."""
        if not discovery_info.connectable or not _is_supported(discovery_info):
            return self.async_abort(reason="unsupported_device")

        self._address = discovery_info.address.upper()
        self._name = discovery_info.name or self._name
        await self.async_set_unique_id(self._address)
        self._abort_if_unique_id_configured()
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm a Bluetooth discovery."""
        if self._address is None:
            return self.async_abort(reason="no_devices_found")
        if user_input is not None:
            return self.async_create_entry(
                title=self._name, data={CONF_ADDRESS: self._address}
            )
        return self.async_show_form(step_id="bluetooth_confirm")

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Offer matching probes seen by Home Assistant's Bluetooth scanner."""
        devices = {
            info.address.upper(): info
            for info in bluetooth.async_discovered_service_info(self.hass, connectable=True)
            if _is_supported(info)
        }
        if not devices:
            return self.async_abort(reason="no_devices_found")

        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            if address in devices:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=devices[address].name or "Weber Smart Probe",
                    data={CONF_ADDRESS: address},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_ADDRESS): vol.In(
                    {address: f"{info.name or 'Weber Smart Probe'} ({address})"
                     for address, info in devices.items()}
                )}
            ),
        )
