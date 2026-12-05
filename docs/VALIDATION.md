# Beta validation and release gates

Beta prepared for publication on 2026-12-05. Publication does not install this
package or migrate the author's production Home Assistant installation.

Completed: **41 tests passed** in the isolated HA 2026.11.3 / Python 3.14.10
environment (31 protocol/HTTP/helper + 10 real HA tests), with no skipped HA cases.
The 31 standalone tests also passed on Windows/Python 3.12.10. Ruff lint and
format checks passed. These local results do not imply GitHub CI or HACS approval.

## Evidence boundaries

- The precursor receiver processed genuine telegrams from 19 temperature/humidity
  sensors; values, low-battery flags and measurement times matched the old FHEM
  receiver. This is evidence for the protocol, not a multi-day live test of this
  newly packaged integration.
- The rain gauge is event-driven. No new rain event was available in that live
  comparison. Synthetic decoding, long dry spells, retained totals and timestamp
  behaviour are tested; a live rainfall comparison is still pending. Dry weather
  alone is not considered a failed test or a broken sensor.
- The standalone package is tested using real Home Assistant 2026.11.3 with Python
  3.14.10 in a separate process, temporary HA directories and ephemeral loopback
  listeners. No running HA entries, hub routing, production ports or devices are
  changed. Real HA config flows, entity creation, options, unload/reload and storage
  are exercised. Only the shared HTTP session and listener binding are substituted
  to avoid LAN discovery and production-port conflicts in tests.
- Protocol/HTTP/helper tests also run on Windows with Python 3.12.10.

## Publication and beta checks

- [x] Confirm public repository `Docter77/ha-mobile-alerts-local` and manifest URLs.
- [x] Restrict publication to the reviewed clean repository, excluding live
  configuration, captures and private backups.
- GitHub Actions results are visible in the repository's Actions tab. Local tests
  alone do not certify hassfest or HACS validation.
- [ ] Inspect first installation on a separate beta HA instance through the UI.
- [x] Clearly mark the live-rain test and extended hardware coverage as pending.

## Required before calling the integration stable

- [ ] A real rainfall event matches the hardware counter and previous receiver.
- [ ] A user-controlled cold HA restart and a hub power cycle are observed in a
  beta installation; verify routing, retained measurements and DHCP reservation.
- [ ] Several days of operation including dry weather and temporarily blocked
  optional cloud forwarding, without resource growth or false freshness updates.
- [ ] Validate an additional independent user's hub and supported sensor models.

## Deliberate limitations

- Supported binary profiles only: ID03/MA10200 and ID08/MA10650.
- IPv4 only. Hub MAC is the entry identity; replacement requires a new entry.
- No automatic hub write, restart, sensor discovery, alarm automation, old-entity
  migration or statistics-history rewriting.
- Existing measurements remain visible with their actual timestamp during hub
  outages. Automations requiring fresh temperature/humidity must check that time.
- Abrupt power loss can lose up to 10 seconds of delayed cache writes. Graceful
  unload/stop flushes the cache.
- Counter resets/rollovers are exposed, not reconstructed. Changing rain calibration
  changes the cumulative value; set it correctly before collecting statistics.
- Removing a sensor ID stops updates and removes it from the restored cache on
  reload. HA may retain the old unavailable registry entities until explicitly
  deleted by the user; no bulk registry deletion is performed.
