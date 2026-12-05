# Mobile Alerts Local for Home Assistant

**Public beta 0.1.0-beta.1 — unofficial, with live rainfall validation still pending.**

Receive supported Mobile Alerts sensor telegrams from your existing gateway over
your local network. No cloud API account, FHEM server or MQTT broker is required.
The original radio gateway is still necessary. This is not a generic radio receiver.

[Deutsche Anleitung](docs/INSTALL-DE.md) · [Testing and release status](docs/VALIDATION.md)

## Why this exists

On **4 December 2026**, a frustrating cloud failure interrupted the Mobile Alerts
API used by our Home Assistant installation: requests returned **HTTP 500**, while
the same sensors continued delivering local readings through FHEM. This project
keeps supported measurements available independently of that cloud endpoint.
This describes our observed incident, not a confirmed service-wide outage or an
official statement about its root cause.

**Deutsch:** Anlass war der ärgerliche Serverfehler am **4. Dezember 2026**:
Die Cloud-API lieferte HTTP 500, während die lokale Verarbeitung über FHEM weiter
funktionierte. Die neue Integration empfängt direkt vom vorhandenen Gateway und
benötigt selbst kein FHEM. Eine allgemeine Störung aller Nutzer ist damit nicht
belegt. Dies ist ein unabhängiges Community-Projekt.

## Supported devices

| Sensor | ID prefix | Entities | Evidence |
|---|---|---|---|
| MA10200-compatible temperature/humidity | `03` | Temperature, humidity, low battery, measurement time | 19 real sensors validated in the precursor receiver; standalone HA lifecycle tested in isolation |
| MA10650 rain gauge | `08` | Temperature, cumulative rain, raw tips, low battery, measurement time | Decoder and synthetic regression tests; a new live rain event remains to be validated |

Other models are deliberately rejected rather than guessed. Sensor IDs must be
entered explicitly; nearby neighbours' sensors are not automatically added.

## Behaviour

- Local **push** updates; no integration polling, scanning or per-sensor timers.
- One hub per integration entry, separate listener port for each additional hub.
- German/English setup and options: hub IPv4, MAC, sensor IDs, port, rain calibration.
- Real measurement times survive duplicates, out-of-order uploads and restarts.
- Values are cached in HA storage. Unknown is never replaced with an invented zero.
- An event-driven rain gauge may remain silent throughout a dry spell. Silence
  alone never expires its last total or creates a rain-sensor failure.
- Hub connectivity is separate: after 20 minutes without a valid upload, the hub
  connectivity sensor switches off. Cached sensor values and their timestamps remain.
  A hub used only with event-driven devices may also be silent; this indicator means
  "no recent upload", not proof of hardware failure. No alarm notifications are sent.
- Optional manufacturer-cloud forwarding, disabled by default. Local updates do
  not wait for the cloud. The bounded queue has no retry storm.
- Diagnostics omit IPs, MACs, sensor IDs, raw packets and household measurements.

## Installation (for a separate beta test)

1. Back up HA and record the hub's current proxy/server settings. Stop any previous
   receiver on the selected port before enabling this one. Do not remove its data.
2. Copy `custom_components/mobile_alerts_local` to your HA `custom_components`
   directory. Restart HA **yourself** after installation, when convenient.
3. Add **Mobile Alerts Local** under Settings → Devices & services. Reserve a fixed
   DHCP lease for the hub. Enter its IP/MAC and the sensor IDs from their labels.
4. Choose an unused TCP port (default `8090`). Expose that port to the hub on the
   LAN; container installations need host networking or an explicit port mapping.
5. Set the hub's **HTTP proxy** to the LAN IPv4 address of HA and this port. Keep
   the original data-server setting. See [the configuration helper](docs/GATEWAY.md).
   Setup itself never changes/reboots the hub. Some hubs need a user-initiated
   power cycle after changing their proxy; verify actual uploads first.
6. Wait for genuine measurements. Rain may require actual rain. The integration
   creates no fake rain pulse or initial zero to make the status look complete.

HACS custom-repository metadata is included. This is **not a default HACS listing**.
Add `https://github.com/Docter77/ha-mobile-alerts-local` as an Integration custom
repository in HACS; enable pre-release versions for this beta.

## Existing installations and migration

This uses the new domain `mobile_alerts_local`, with new entity IDs. It does not
silently replace `mobile_alerts`, inherit old statistics or rewrite automations.
First compare sensor values, rain totals and timestamps. Then migrate dashboards,
automations and statistics deliberately. Keep the old setup and its backup until
the comparison is complete. A single hub has one proxy destination; two listeners
do not independently receive its uploads without an explicitly configured relay.

To roll back: restore the previous hub proxy settings, disable the new integration,
then re-enable the previous receiver. Do not factory-reset the hub or the sensors.

## Rain semantics

Default conversion: **one tip = 0.258 mm** for the supported MA10650 profile. Confirm
the calibration for your model. The exposed counter is the hardware counter times
this setting, not a calendar-day total or a rain forecast. Use HA Utility Meter for
daily totals. Changing calibration changes the displayed total; do it before using
long-term statistics. Counter decreases are exposed as resets (`total_increasing`);
the integration does not guess whether this was battery replacement or rollover.
Exact rainfall across a 16-bit rollover / missing packets cannot be reconstructed.

## Local-network security and privacy

The hub protocol is plaintext HTTP. IP/MAC checks limit accepted senders but are
**not cryptographic authentication**. Never expose the listener to the Internet.
Use a trusted LAN or firewall rules allowing the hub only. It is not an open proxy:
incoming target URLs cannot select a forwarding destination.

Cloud forwarding is opt-in and forwards **all uploaded hub packets**, including
devices not listed for HA. The manufacturer app/cloud will not receive new data
through this receiver while forwarding is off. No cloud availability is promised.

## Development

Protocol/HTTP tests (Python 3.12+):

```sh
python -m pip install -r requirements-test.txt
python -m unittest tests.test_protocol tests.test_receiver tests.test_gateway -v
```

Full integration tests (real HA 2026.11.3 / Python 3.14 in an isolated environment):

```sh
python -m unittest discover -s tests -t . -v
```

HA tests skip if HA is absent. A skipped suite is **not** a passed HA test. The tests
use temporary configuration directories and loopback ports; no real hub is needed.
CI definitions include the test suites, hassfest and HACS validation; see the
repository's Actions tab for current results. Minimum declared HA version: 2026.11.0; exact tested
runtime and remaining checks are listed in [VALIDATION.md](docs/VALIDATION.md).

License: [GPL-2.0-only](LICENSE). Protocol and upstream credits: [NOTICE.md](NOTICE.md).
