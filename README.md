# Weber Smart Probe for Home Assistant

![Red Weber kettle icon](custom_components/weber_smart_probe/brand/icon.png)

Track the temperature at the metal tip of a **Weber Connect Smart Probe and Grate Sensor**
in Home Assistant. Readings arrive over local Bluetooth without the Weber app
or a Weber account.

This community integration is independent of Weber and does not control
the grill. Follow Weber's guidance on probe placement and
temperature limits.

## Before you start

- Use Home Assistant **2026.12 or later** with an administrator account.
- Set up [Bluetooth](https://www.home-assistant.io/integrations/bluetooth/)
  with an adapter or ESPHome Bluetooth proxy that supports active connections.
  Home Assistant can discover the probe from a broadcast, but it needs a
  connection to read the temperature.
- Wake the probe and keep it near the adapter or proxy.

<!-- ha-marketplace:exclude-start -->
## Install the integration

### Home Assistant Marketplace

1. Open **Settings > Marketplace**. If **Weber Smart Probe** is already listed,
   skip to step 3. Otherwise, select **Add from link**.
2. Enter `https://github.com/tjuuljensen/ha-weber-smart-probe` and select **Add**.
   Connect GitHub if prompted. If asked for the repository type, choose **Integration**.
3. Open **Weber Smart Probe** and select **Install**. Restart Home Assistant if prompted.

### Manual installation

1. Download and extract this repository using **Code > Download ZIP** on GitHub.
2. In your Home Assistant configuration folder (the one containing
   `configuration.yaml`), create `custom_components` if needed.
3. Copy the entire [weber_smart_probe](custom_components/weber_smart_probe)
   folder from the archive's `custom_components` directory into yours.
   Check that `custom_components/weber_smart_probe/manifest.json` exists.
4. Restart Home Assistant.

<!-- ha-marketplace:exclude-end -->

## Add your probe

1. Open **Settings > Devices & services**.
2. If the probe appears under **Discovered**, select **Add** and confirm.
   Otherwise, select **Add integration**, search for **Weber Smart Probe**
   and select your probe from the list.
3. Open the **Weber Smart Probe** device. **Probe temperature** should show
   a reading once Home Assistant receives the first measurement.

## Use the sensors

Add **Probe temperature** to your dashboard or use it to trigger a notification
when the tip temperature rises above a target you choose. If you use an
automation, consider a separate alert when **Connectivity** changes from
`on` to `off`.

**Temperature trend** follows the metal tip whether you use it in food or
at grate level. It uses up to one minute of readings. You can use these
states in automations.

| State | Meaning |
| --- | --- |
| `initializing` | Collecting at least three readings spanning 30 seconds after connecting or a gap in readings. |
| `heating` | The tip temperature is rising. |
| `cooling` | The tip temperature is falling. |
| `stabilizing` | Heating or cooling has slowed. The trend waits 20 seconds before settling on Stable if neither direction resumes. |
| `stable` | The temperature is changing slowly or staying steady. |
| `unavailable` | There is no live reading. The trend starts fresh when readings resume. |

### Device information and diagnostics

Open the probe's device page to see its **Firmware** version when available.
Under **Diagnostics**, **Connectivity** turns on with the first recognized
measurement frame and off when the Bluetooth session ends. In a test on Home Assistant
Yellow, the disconnect took about 11 seconds after the last signal. Timing
can vary. An off state can also mean the probe is out of range.

**Battery** shows the probe's estimated charge while connected. We observed
0% with a depleted battery and 100% with a full one. Intermediate percentages
are [unverified](docs/bluetooth.md#battery). At 0%, **Probe temperature**,
**Body temperature** and **Temperature trend** become unavailable even if
**Connectivity** stays on. Replace the battery to resume readings.

**Body temperature** shows the estimated temperature
inside the round electronics housing. Use the metal tip for food or grate
temperature.

**Measurement interval** shows the probe's configured time between samples
in seconds. The tested probe reported 2 seconds. Bluetooth delivery times can
vary. Home Assistant reads the interval and firmware each time it connects.
If either value is missing, the temperature sensors can still work.

### Check that readings are current

In [Settings > Tools > States](https://www.home-assistant.io/docs/tools/dev-tools/#states-tab),
find the two entities below and look at their timestamps. Both use UTC.

| Entity | What to look for |
| --- | --- |
| **Probe temperature** | `last_measurement_at` advances with each valid reading, even when the temperature stays the same. The probe reports in °C. |
| **Last advertised signal strength** | `last_advertisement` tells you when Home Assistant last heard a Bluetooth broadcast. Values closer to zero indicate a stronger signal. For example, −55 dBm is stronger than −80 dBm. |

The signal reading can stay unchanged throughout a cook while the probe is
connected. If `last_measurement_at` keeps advancing, Home Assistant is still
receiving temperatures.

### Which Bluetooth adapter is in use?

In **Settings > Tools > States**, compare these attributes with the adapter
addresses in **Settings > Connectivity > Bluetooth > Adapters**.

| Entity | Attribute | What it identifies |
| --- | --- | --- |
| **Last advertised signal strength** | `advertisement_source` | The adapter or proxy that measured the displayed signal strength. It stays with the last broadcast even after a disconnect. |
| **Connectivity** | `connection_source` | The adapter or proxy carrying live temperature readings. The attribute is absent while disconnected or when Home Assistant cannot identify a single source. |

For example, the built-in adapter may hear a broadcast at −78 dBm while
an ESPHome proxy handles the connection. In that case, the −78 dBm reading
tells you nothing about the signal at the proxy.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| The probe is missing from the list | Wake it, move it closer and check that the adapter or proxy can make active connections. Open **Add integration** again to refresh the list. |
| The probe is connected but both temperatures are **Unavailable** | Check **Battery** under **Diagnostics**. Replace the battery if it reads 0%. |
| The temperature stays **Unavailable** | Check that the probe is awake and in range. Home Assistant retries automatically after a 30-second pause. If a phone may be connected to the probe, try disconnecting the probe in the Weber app or briefly turning off Bluetooth on that phone to see whether readings resume. |
| Home Assistant says the probe is already configured | Open the existing **Weber Smart Probe** entry in **Settings > Devices & services** to find its device and sensors. |

## Update or remove the integration

Back up Home Assistant before updating. For a [Marketplace](https://www.home-assistant.io/integrations/marketplace/)
installation, use **Settings > Updates**. For a manual installation, replace
the `weber_smart_probe` folder with the new copy. Restart Home Assistant and
[check for fresh readings](#check-that-readings-are-current). If the update
fails, restore the backup.

To remove a probe, first review any dashboards and automations that use it.
Delete its entry under **Settings > Devices & services > Weber Smart Probe**.
After removing the last probe, you can also uninstall the integration.

- **Marketplace** — Open **Weber Smart Probe** in the Marketplace, select
  **Uninstall** from the three-dot menu and restart Home Assistant if prompted.
- **Manual installation** — Delete only `custom_components/weber_smart_probe`
  and restart Home Assistant.

## Further reading

- [How the integration works](docs/architecture.md)
- [Bluetooth measurements and tested hardware](docs/bluetooth.md)
- [MIT license](LICENSE) and [Weber artwork attribution](docs/brand-assets.md)
