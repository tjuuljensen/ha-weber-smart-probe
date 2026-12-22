# Weber Smart Probe for Home Assistant

![Red Weber kettle icon](custom_components/weber_smart_probe/brand/icon.png)

Read the probe-tip temperature from a Weber Connect Smart Probe and Grate Sensor over local Bluetooth. The integration creates a temperature sensor in degrees Celsius and a diagnostic sensor for the last advertised signal strength. It does not require the Weber app or a cloud account.

This is an unofficial community integration and is not affiliated with Weber.

<!-- ha-marketplace:exclude-start -->
## Installation

On Home Assistant 2026.12 or later, add `https://github.com/tjuuljensen/ha-weber-smart-probe` as a custom **Integration** repository in the Marketplace, then install **Weber Smart Probe**. The repository must be public on GitHub before this method is available.

For a manual installation, copy `custom_components/weber_smart_probe` to `/config/custom_components/weber_smart_probe` on the Home Assistant host and restart Home Assistant Core.
<!-- ha-marketplace:exclude-end -->

Keep the probe near a connectable Bluetooth adapter or ESPHome Bluetooth proxy. In **Settings > Devices & services**, add **Weber Smart Probe** and select the discovered probe. Home Assistant may also propose it automatically.

The probe must be awake and advertising during setup. If another device holds its Bluetooth connection, the temperature may stay unavailable until that connection is released. The integration reconnects automatically after a lost connection.

## Supported device and behavior

The observed device is model 3400590, firmware 2.0.7. It advertises Weber manufacturer ID `0x0df2` and service UUID `0xfc76`. The temperature comes from a read and notify GATT characteristic; advertisements alone did not contain the changing temperature in our tests.

The sensor may be unavailable while the probe is out of range, asleep, or connected to another Bluetooth client. The body temperature, battery state, LED behavior, and other frame fields are not decoded. Use a suitably rated probe placement and follow Weber's temperature limits; this integration does not control the grill.

The temperature sensor includes a `last_measurement_at` UTC timestamp. It updates for every valid probe reading, even if the temperature does not change, and retains the last timestamp while the sensor is unavailable.

The diagnostic signal sensor reports the last Bluetooth advertisement RSSI in dBm and includes a `last_advertisement` timestamp. It is not a continuous measurement of an active connection: the value may remain unchanged while the probe is connected. A value closer to zero generally means a stronger received signal.

## Removal

Remove the integration entry in **Settings > Devices & services**. To uninstall the code, delete `/config/custom_components/weber_smart_probe` and restart Home Assistant Core.
