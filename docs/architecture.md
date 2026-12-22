# Ownership and protocol notes

This repository is the authoritative source for the `weber_smart_probe` custom integration. HomeAssistantConfig may reference its entities but does not vendor this source. Deployment target is `/config/custom_components/weber_smart_probe`; no deployment or runtime configuration is performed by repository creation. If installed manually, rollback is to remove the integration entry and deployed directory, then restart Core. Any automations built on the temperature entity must be reviewed separately before removal.

The integration reads a ten-byte value from GATT characteristic `a0eb972a-6386-4f84-abf2-bcdb9b463908`. Bytes 6 and 7 (zero based) are an observed little-endian signed integer in tenths of a degree Celsius. A room-temperature frame with `11 01` decoded to 27.3 °C; warming the probe yielded `5e 01`, or 35.0 °C. These readings were compared with the Weber iPhone app. Other bytes have no assigned meaning here. The decoder rejects unknown frame lengths, values below absolute zero, and values above the package's documented maximum.

Discovery requires both Weber manufacturer ID 3570 and advertised service UUID `0000fc76-0000-1000-8000-00805f9b34fb`. Bluetooth is managed by Home Assistant. The integration maintains one read/notify connection, retries after loss, and does not write GATT values. Concurrent operation with the Weber app has not been verified. This protocol was observed on one physical unit and should be tested on additional firmware and devices before claiming broader support. Decoder bounds use absolute zero and the package's documented 421 °C maximum; they do not establish the probe's minimum operating temperature.

## First live validation

On 2026-12-22, the component was copied to an HA Yellow running Core 2026.12.3, `ha core check` passed, and Core restarted. The Bluetooth config entry created one temperature sensor. With iPhone Bluetooth off, the sensor reported about 26 °C at room temperature and 35.1 °C while the metal tip was held by hand. With iPhone Bluetooth on during initial setup, the sensor was unavailable; whether both clients can operate concurrently is still unverified.

## Publication state

The repository is prepared for HACS and the Home Assistant Marketplace but has no GitHub remote or release yet. Installation from the Marketplace requires a public GitHub repository. Before publishing, confirm the repository name in `manifest.json` and the README, enable GitHub issues, set a description and relevant topics, then run the HACS and hassfest workflows. A release is recommended for installation and required for catalog submission. The red Weber brand asset is documented in [brand-assets.md](brand-assets.md) and is excluded from the MIT license.
