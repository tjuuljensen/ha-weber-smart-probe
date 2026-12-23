# How Weber Smart Probe works

Home Assistant uses two Bluetooth data sources for the same probe. A broadcast
identifies the device and supplies the signal strength. An active connection
delivers the tip and body temperatures, measurement interval and firmware
revision. Signal strength can update independently of temperature.

For setup and connection problems, see the [user guide](../README.md).
The [Bluetooth observations](bluetooth.md) record the tested hardware, captured
frames and limits of the available evidence.

## Discovery and device identity

The [integration manifest](../custom_components/weber_smart_probe/manifest.json)
and [setup flow](../custom_components/weber_smart_probe/config_flow.py) match
connectable advertisements containing both Weber manufacturer ID `3570`
(`0x0df2`) and service UUID `0000fc76-0000-1000-8000-00805f9b34fb`.
Checking both identifiers avoids offering unrelated Weber devices.

Automatic discovery and manual selection use the same Bluetooth address as
the unique ID. Home Assistant stores that address in the configuration entry
and groups all four [sensor entities](../custom_components/weber_smart_probe/sensor.py)
under one device.

## Temperature readings

Each entry has a [coordinator](../custom_components/weber_smart_probe/coordinator.py)
that asks Home Assistant for a connectable Bluetooth device. It subscribes to
notifications on GATT characteristic `a0eb972a-6386-4f84-abf2-bcdb9b463908`,
reads it immediately and reads it again every 60 seconds while connected.
The integration does not change probe settings.

The [decoder](../custom_components/weber_smart_probe/protocol.py) accepts
ten-byte frames. It reads bytes 6–7 for the tip and 8–9 for the housing,
counting from zero. Both are interpreted as signed little-endian integers
in tenths of a degree Celsius. The decoder applies the existing sanity bounds
of absolute zero to 421 °C to each field separately. These bounds do not
define safe operating temperatures for either part.

Each valid tip reading updates `last_measurement_at`, even when the value
stays the same. A malformed body field makes only Body temperature unavailable.
Frames with an invalid length or tip reading are ignored. On disconnect,
the coordinator marks both temperatures and the interval unavailable, keeps
the previous timestamp in memory and waits 30 seconds before trying again.

## Connection diagnostics

After the first temperature read on each connection, the coordinator reads
Measurement Interval (`2A21`) as unsigned little-endian seconds. Zero or a
missing value leaves the interval unavailable. This is the probe's sampling
interval. The 60-second fallback read runs independently.

Firmware Revision (`2A26`) supplies the device registry's `sw_version`.
An unreadable or empty revision leaves the last known version intact.
Each optional read has its own timeout and can fail independently.

## Signal strength

A separate task checks Home Assistant's Bluetooth cache every 15 seconds.
When it finds a new advertisement, it records the received signal strength
(RSSI) in dBm and uses the age of the advertisement to calculate
`last_advertisement` in UTC. Checking the cache does not generate a new
measurement. The last signal value can remain visible after a disconnect.

## Source and runtime

This repository maintains [the integration](../custom_components/weber_smart_probe).
Home Assistant loads it from `custom_components/weber_smart_probe` in its
configuration folder. HomeAssistantConfig can reference the entities and does
not keep a separate copy of the integration. Dashboards and automations have
their own configuration and may need changes when a probe is removed.
