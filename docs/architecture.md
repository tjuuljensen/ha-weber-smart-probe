# How Weber Smart Probe works

Home Assistant uses two Bluetooth data sources for the same probe. A broadcast
identifies the device and supplies the signal strength. An active connection
delivers the tip and body temperatures, battery level, measurement interval and firmware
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
and groups the [sensors](../custom_components/weber_smart_probe/sensor.py) and
[connectivity binary sensor](../custom_components/weber_smart_probe/binary_sensor.py)
under one device.

## Battery and temperature readings

Each entry has a [coordinator](../custom_components/weber_smart_probe/coordinator.py)
that asks Home Assistant for a connectable Bluetooth device. It subscribes to
notifications on GATT characteristic `a0eb972a-6386-4f84-abf2-bcdb9b463908`,
reads it immediately and reads it again every 60 seconds while connected.
The integration does not change probe settings.

The [decoder](../custom_components/weber_smart_probe/protocol.py) accepts
ten-byte frames. It uses byte 4 (counting from zero) as an estimated battery
percentage. Values above 100 make only the battery sensor unavailable.
At 0%, the coordinator keeps the connection active, clears both temperatures
and resets the trend without advancing `last_measurement_at`.

The decoder reads bytes 6–7 for the tip and 8–9 for the housing.
Both are interpreted as signed little-endian integers
in tenths of a degree Celsius. The decoder applies the existing sanity bounds
of absolute zero to 421 °C to each field separately. These bounds do not
define safe operating temperatures for either part.

Each valid tip reading updates `last_measurement_at`, even when the value
stays the same. A malformed body field makes only Body temperature unavailable.
Frames with an invalid length or an out-of-range tip reading are ignored
during normal operation. On disconnect, the coordinator marks the battery,
both temperatures, trend and interval unavailable,
discards the trend history, keeps the previous measurement timestamp in memory
and waits 30 seconds before trying again.

## Temperature trend

The [trend calculation](../custom_components/weber_smart_probe/trend.py)
fits a line to the last 60 seconds of valid tip readings. It uses monotonic
arrival times to account for uneven Bluetooth delivery. It needs at least
three readings spanning 30 seconds. The housing temperature and display
unit have no effect on the result.

Heating starts at +0.30 °C/min and cooling at −0.30 °C/min. A smaller
threshold of 0.15 °C/min in the same direction keeps an established trend
from flickering. When the rate drops to that threshold or below, the sensor
shows Stabilizing for 20 seconds before reporting Stable. A new heating or
cooling trend can interrupt this wait.

## Connection diagnostics

Connectivity starts off, turns on with the first recognized frame (including
a depleted battery) and turns off when the Bluetooth session ends. The entity stays available while
disconnected. It uses the existing Bluetooth timeout without adding a timer
or relying on cached advertisements.

While connected, the coordinator looks for the probe address in the current
Bluetooth scanners' connection slot allocations. It reports the scanner's
source address as `connection_source` only when exactly one scanner lists
the probe. Checking the in-memory allocations on state updates lets a late
slot report appear without reconnecting. The scanner selected for discovery
can differ from the one that ultimately connects.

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
(RSSI) in dBm and `advertisement_source` from the same service info record.
It uses the age of the advertisement to calculate
`last_advertisement` in UTC. Checking the cache does not generate a new
measurement. The last signal value can remain visible after a disconnect.

## Source and runtime

This repository maintains [the integration](../custom_components/weber_smart_probe).
Home Assistant loads it from `custom_components/weber_smart_probe` in its
configuration folder. HomeAssistantConfig can reference the entities and does
not keep a separate copy of the integration. Dashboards and automations have
their own configuration and may need changes when a probe is removed.
