# Changelog

## 0.1.0-beta.1 — 2026-12-05

- Standalone `mobile_alerts_local` integration with local push reception.
- Config flow and reloadable options in German and English.
- MA10200 temperature/humidity and MA10650 rain-counter profiles.
- Stable measurement timestamps, persistent cache and independent hub connectivity.
- Event-driven rain: retain values through dry spells, no sensor-silence alarm.
- Optional bounded cloud forwarding, disabled by default.
- Redacted diagnostics, multiple entries on separate ports, deterministic cleanup.
- Read-only-by-default proxy helper with explicit apply, backup and readback.
- Synthetic protocol/HTTP tests and isolated real Home Assistant lifecycle tests.
- Documented motivation: observed cloud API HTTP 500 on 2026-12-04 while local
  FHEM reception continued; no claim of an independently confirmed global outage.
