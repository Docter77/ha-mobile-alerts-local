# Mobile Alerts lokal in Home Assistant

Öffentliche, inoffizielle Beta. Der vorhandene MA-Hub bleibt nötig;
FHEM und die Cloud-Abfrage sind für diese eigenständige Integration nicht nötig.

Anlass war der ärgerliche Cloud-Serverfehler vom 4. Dezember 2026: Bei uns lieferte
die API HTTP 500, während FHEM lokal weiterhin Messwerte empfing. Das belegt den
beobachteten Ausfall unserer Cloud-Abfrage, nicht eine bestätigte weltweite Störung.
Der neue Regen-Livevergleich steht noch aus; Trockenheit ist kein Sensorfehler.

## Einrichtung

1. HA sichern und aktuelle Hub-Proxy-Einstellungen notieren. Einen bisherigen
   Empfänger auf demselben Port vor einem Wechsel deaktivieren.
2. Ordner `custom_components/mobile_alerts_local` nach HA kopieren. Einen nötigen
   HA-Neustart selbst zu einem passenden Zeitpunkt durchführen.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → **Mobile Alerts Local**.
4. Hub-IP, MAC-Adresse und Sensor-IDs eintragen. Im Router die Hub-IP fest reservieren.
   Unterstützt werden derzeit Sensor-IDs mit `03` und `08`. Keine automatische
   Aufnahme fremder Sensoren. Standardport: `8090`.
5. Den HTTP-Proxy des Hubs auf die LAN-Adresse von HA und diesen Port einstellen.
   Der mitgelieferte [Helfer](GATEWAY.md) kann die Änderung vorbereiten und sichern.
   Die HA-Einrichtung selbst verändert den Hub nicht und startet ihn nicht neu.
6. Tatsächliche Meldungen abwarten. Temperatur-/Feuchtewerte, Messzeiten und
   Regenzähler mit dem bisherigen System vergleichen.

## Regenmesser

Der Regenmesser wird als ereignisgesteuert behandelt. Ohne Regen darf er schweigen.
Der letzte gültige Zählerstand bleibt gespeichert, der Messzeitpunkt wird nicht
künstlich erneuert. Nach einer Neuinstallation ohne bisherigen Messwert steht
zunächst „nicht verfügbar“ statt einer erfundenen Null.

„Hub verbunden“ ist eine separate Anzeige für einen Upload innerhalb der letzten
20 Minuten. Auch wenn sie aus ist, bleiben gespeicherte Messwerte erhalten. Bei
einem Hub ausschließlich mit ereignisgesteuerten Geräten kann längere Stille normal
sein. Es werden keine automatischen Fehlermeldungen an Telegram oder HA gesendet.

Regenmenge ist der Hardwarezähler × Kalibrierung, standardmäßig 0,258 mm je Kippung.
Das ist kein Tagesverbrauch. Für Tagesmengen einen Verbrauchszähler/Utility Meter
verwenden. Rückgänge nach Reset oder Zählerüberlauf werden nicht verdeckt.

## Einstellungen und Datenschutz

IP, Sensorliste, Port, Regenfaktor und Cloudweiterleitung sind nachträglich über
„Konfigurieren“ änderbar. Die Integration lädt sich danach neu; ein HA-Neustart
ist dafür nicht nötig. Für eine andere Hub-MAC einen neuen Eintrag anlegen.

Die Cloudweiterleitung ist anfangs aus. Wird sie aktiviert, werden alle Hub-Pakete
an den Hersteller weitergegeben, einschließlich nicht in HA angelegter Sensoren.
Ohne Weiterleitung erhält die Hersteller-App über diesen Weg keine neuen Werte.
Nur im eigenen LAN betreiben; der Hub nutzt unverschlüsseltes HTTP.

Die neue Integration übernimmt bestehende Entitätsnamen, Statistiken und
Automationen nicht automatisch. Die laufende private Installation wurde durch
diese Vorbereitung nicht umgestellt. Erst getrennt testen, dann gezielt migrieren.
