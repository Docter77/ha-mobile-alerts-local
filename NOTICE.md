# Provenance and third-party acknowledgements

This package is a standalone implementation under GPL-2.0-only (see LICENSE).
It grew out of a private local-receiver experiment. It does not bundle the
existing cloud integration, FHEM modules, upstream documentation or packet captures.
All included test telegrams are generated using synthetic sensor IDs and MACs.

Protocol facts and interoperability references:

- [sarnau/MMMMobileAlerts](https://github.com/sarnau/MMMMobileAlerts): documented
  gateway upload and UDP configuration formats. No explicit repository license was
  identified in the metadata reviewed on 2026-12-05; no source files, prose or
  fixtures from that repository are redistributed here.
- [markusfeist/FhemMobileAlerts](https://github.com/markusfeist/FhemMobileAlerts):
  Markus Feist's FHEM receiver and decoders, published under GPL-2.0. Used as an
  interoperability reference for measurement interpretation and the acknowledgement.
- [CestLaGalere/mobilealerts](https://github.com/CestLaGalere/mobilealerts): existing
  Home Assistant cloud integration (Apache-2.0 according to repository metadata).
  The private prototype initially extended it. This standalone package uses a
  different domain and does not redistribute its code or claim upstream endorsement.

The upstream projects and Mobile Alerts/WeatherHub manufacturers are not responsible
for this unofficial integration. Public repository:
https://github.com/Docter77/ha-mobile-alerts-local

