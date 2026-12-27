# Bluetooth observations

## Tested hardware

These observations cover one Weber Connect Smart Probe and Grate Sensor,
model **3400590**, running firmware **2.0.7**. Other models and firmware
revisions may behave differently. See [how the integration works](architecture.md)
for the fields Home Assistant uses today.

## Tip temperature and phone connection

On 2026-12-22, a manual installation on Home Assistant Yellow running Core
2026.12.3 passed `ha core check`. After a restart, adding the probe over
Bluetooth created a temperature sensor. With Bluetooth turned off on the
nearby iPhone, the sensor showed about 26 °C at room temperature and 35.1 °C
when the tester held the metal tip.

During setup, the tester initially saw no temperature reading, but one appeared
almost immediately afterward. We could not tell whether Bluetooth on the
nearby iPhone affected the timing. Simultaneous use with the Weber app
remains unverified.

The changing temperature appeared in the connected measurement characteristic.
We saw no corresponding change in the advertisements. Two
[recorded frames](../tests/test_protocol.py) illustrate the values compared
with the Weber Connect app.

| Condition | Bytes 6–7 (hex) | Decoded tip temperature |
| --- | --- | ---: |
| Room temperature | `11 01` | 27.3 °C |
| Warmed tip | `5e 01` | 35.0 °C |

## Power-off timing

On 2026-12-23, we switched off the connected probe while monitoring BlueZ
and Home Assistant Yellow. BlueZ reported `org.bluez.Reason.Timeout` 10.68
seconds after the last observed signal strength update. Home Assistant marked
the tip temperature unavailable about 7 milliseconds later. We saw no explicit
power-off message. The time of the physical button press was not recorded.

## GATT inventory

On 2026-12-23, we inspected the services that BlueZ reported on Home Assistant
Yellow, read characteristic values and observed the existing notification stream.
We left all settings unchanged. Use UUIDs to identify characteristics across
connections because handles can vary.

The probe advertised `FC76` for discovery. The connected device exposed five primary services and thirteen characteristics. The two vendor services were:

- Probe measurements and controls, `a9ad69c3-ef84-490c-9749-b93f9165b477`
- Firmware update, `1d14d6ee-fd63-4fa1-bfa4-8f47b42119f0`

| Service | Characteristic UUID | Access | Observation |
| --- | --- | --- | --- |
| Generic Attribute (`1801`) | `2A05` | Indicate | Service Changed |
| | `2B2A` | Read | Database Hash |
| | `2B29` | Read, write | Client Supported Features, `01` |
| Generic Access (`1800`) | `2A00` | Read, write | Device Name, Weber Connect Smart Probe and Grate Sensor |
| | `2A01` | Read | Appearance, `00 00` |
| Device Information (`180A`) | `2A29` | Read | Manufacturer Name, Weber |
| | `2A23` | Read | System ID, skipped |
| | `2A26` | Read | Firmware Revision, 2.0.7 |
| Probe | `f58a87b5-0059-42aa-b842-e3cba19d02d2` | Write with or without response | Unknown |
| | `a0eb972a-6386-4f84-abf2-bcdb9b463908` | Read, notify | Ten-byte measurement frame |
| | `2A21` | Read, write | Measurement Interval, `02 00`, consistent with a sample every two seconds |
| | `f915030a-81dd-417d-9406-91c15632ca7f` | Read, write | Unknown, `00` |
| Firmware update | `f7bf3564-fb6d-4e53-88a4-5e37e0326063` | Write | Matches [Silicon Labs OTA Control](https://docs.silabs.com/btmesh/9.1.0/using-gecko-bootloader-with-bluetooth-apps/03-bluetooth-ota-upgrade) |

Both Service Changed and the measurement characteristic had a Client Characteristic Configuration descriptor (`2902`). Only the measurement characteristic was notifying.

## Measurement frame

Offsets are zero-based. The integration decodes the battery, tip and housing fields.

| Bytes | Interpretation | Evidence |
| --- | --- | --- |
| 0–1 | Likely sample counter | Increments by one per sample, including when both temperatures stay constant. The rollover from `ff 01` to `00 02` shows little-endian order. The full counter width is unknown. |
| 2–3 | Unknown | Byte 3 varied even with the same full battery. |
| 4 | Estimated battery percentage | `64` hex (100 decimal) with a full battery and `00` with a depleted one. |
| 5 | Unknown | `02` with valid temperatures and `00` with the depleted battery. |
| 6–7 | Tip temperature | Signed little-endian integer in tenths of a degree Celsius, previously compared with Weber Connect. |
| 8–9 | Likely housing temperature | Interpreted as little-endian tenths of a degree Celsius. Only positive readings observed. |

### Housing test

In the [tip test](#tip-temperature-and-phone-connection), bytes 8–9 stayed
at 26.5 °C as the tip warmed from 27.3 to 35.0 °C. To test the reverse,
the tester held only the round housing for about 90 seconds starting around
05:20:45 and left the metal tip untouched. Times below are local to the host.
The last row comes from the BlueZ cache while notifications were active.

| Time | Frame (hex) | Tip | Suspected housing |
| --- | --- | ---: | ---: |
| 05:20:41 | `b5 01 00 00 64 02 ff 00 f8 00` | 25.5 °C | 24.8 °C |
| 05:21:37 | `d1 01 00 00 64 02 ff 00 fb 00` | 25.5 °C | 25.1 °C |
| 05:22:15 | `e5 01 00 00 64 02 00 01 ff 00` | 25.6 °C | 25.5 °C |
| 05:22:45 | `f5 01 00 00 64 02 ff 00 03 01` | 25.5 °C | 25.9 °C |
| 05:23:47 | `15 02 00 00 64 02 fd 00 09 01` | 25.3 °C | 26.5 °C |
| 05:25:24 | `46 02 00 00 64 02 f9 00 0e 01` | 24.9 °C | 27.0 °C |

Across 123 consecutive sample numbers (411–533), the tip stayed between 25.1 and 25.8 °C. The last field rose gradually and crossed from `ff 00` to `00 01`, consistent with 25.5 to 25.6 °C. [Weber's E41 warning](https://consumer-care.weber.com/s/article/Smart-Probe-Error-Codes---Weber-Connect-App?language=en_US) independently documents body temperature monitoring. The evidence supports a housing diagnostic. We did not independently measure absolute accuracy or establish where inside the housing the sensor sits. This field should not be used as a grill ambient reading.

### Battery

The probe exposed no standard Battery Service (`180F`), Battery Level
characteristic (`2A19`) or BlueZ Battery1 interface. On 2026-12-25 we
compared the measurement frames before and after swapping batteries.

| Battery | Frame (hex) | Byte 4 (decimal) | Tip | Housing |
| --- | --- | ---: | ---: | ---: |
| Full | `74 03 00 70 64 02 fb 00 fc 00` | 100 | 25.1 °C | 25.2 °C |
| Depleted | `89 00 00 30 00 00 00 00 00 00` | 0 | Unavailable | Unavailable |
| Full battery reinserted | `40 00 00 20 64 02 f0 00 1b 01` | 100 | 24.0 °C | 28.3 °C |

With the depleted battery, Weber Connect showed a nearly empty battery
icon and dashes for temperature. The counter kept advancing while bytes
4–9 stayed at zero. Home Assistant had reported 1% for that battery in
a different device. We have no independent measurements of intermediate
levels or evidence that the scale is linear.
