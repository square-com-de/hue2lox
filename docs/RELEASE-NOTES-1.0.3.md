# Hue2Lox 1.0.3

Use versioned assets only after the publication workflow succeeds. / Versionierte Dateien erst nach erfolgreichem Veröffentlichungsworkflow verwenden.

## Deutsch

**Sicherheit:** Das Image aktualisiert musl und musl-utils auf 1.2.6-r3 (CVE-2026-107891, HIGH). Das gepinnte Basis-Image bleibt unverändert; Quellen-, Lizenz- und Inventarnachweise sind für AMD64 und ARM64 nachgezogen.

**Oberfläche:**

- Anmeldung im gemeinsamen kompakten Layout mit DE/EN-Umschalter, Passwort-anzeigen-Schalter und der tatsächlich installierten Version in der Fußzeile. Anmeldung, Passwortregeln und APIs sind unverändert.
- Kopfzeile mit sachlichen Seitentiteln, kurzer Unterzeile, DE/EN-Umschalter und Symbolen für Aktualisieren, Passwort ändern und Abmelden.
- Sidebar im gemeinsamen Suite-Layout; die Fußzeile zeigt angemeldeten Benutzer und laufende Version (`hue2lox · 1.0.3`). Das Hue-Favicon ist wieder da.

**Werkzeuge und Dokumentation:**

- Das Quell-ZIP wird unabhängig von der Zeitzone des Build-Rechners byte-identisch erzeugt ([Issue 44](https://github.com/square-com-de/hue2lox/issues/44)).
- HTTP/HTTPS-, Traefik-, Docker-, Podman- und native Installation sind klarer erklärt; README mit Produktüberblick und Schnellstart.
- Python wird mit Ruff, JavaScript mit Prettier einheitlich formatiert; die CI setzt beides durch. Keine Funktionsänderung.

Szenen-Ein/Aus, RGB/Lumitech/Weiß/Dimmen, Installer, Discovery-Hilfe und alle Daten bleiben unverändert. Keine Zustandsrückmeldung an Loxone hinzugefügt. Docker auf Linux bleibt der bevorzugte Weg, nativ bleibt experimentell/amd64.

**Geprüfter Umfang:** Automatisierte CI an diesem Quellstand: Unit-Tests, HTTP/HTTPS-Container- und Installertests, native Paket-/systemd-Lebenszyklen auf Debian 12/13 und Ubuntu 24.04/26.04, Image-Inventar und Schwachstellenscan für AMD64/ARM64. Für 1.0.3 wurde keine neue Hardware- oder manuelle Browserabnahme durchgeführt; frühere Hardwareabnahmen bleiben 1.0.0/1.0.1 zugeordnet.

Vor Updates Datenvolume, Compose/env und bisherige exakte Image-ID kalt sichern und dasselbe Volume weiterverwenden. [Update und Rollback](UPDATE-DOCKER.de.md).

## English

**Security:** The image upgrades musl and musl-utils to 1.2.6-r3 (CVE-2026-107891, HIGH). The pinned base image is unchanged; source, license and inventory evidence is updated for AMD64 and ARM64.

**Interface:**

- Login in the shared compact layout with a DE/EN switch, a show-password toggle and the actual installed version in the footer. Authentication, password policy and APIs are unchanged.
- Header with factual page titles, a short subtitle, a DE/EN switch and icons for refresh, change password and sign out.
- Sidebar in the shared suite layout; its footer shows the signed-in user and running version (`hue2lox · 1.0.3`). The Hue favicon is restored.

**Tooling and documentation:**

- The source ZIP is byte-identical regardless of the build host timezone ([issue 44](https://github.com/square-com-de/hue2lox/issues/44)).
- Clearer HTTP/HTTPS, Traefik, Docker, Podman and native installation guidance; product-first README with quick start.
- Python is formatted with Ruff and JavaScript with Prettier, enforced by CI. No behavior change.

Scene on/off, RGB/Lumitech/white/dimming, the installer, discovery help and all data are unchanged. No Loxone state feedback is added. Linux Docker remains preferred; native remains experimental/amd64.

**Validated scope:** Automated CI at this source: unit tests, HTTP/HTTPS container and installer tests, native package/systemd lifecycles on Debian 12/13 and Ubuntu 24.04/26.04, image inventory and vulnerability scan for AMD64/ARM64. No new hardware or manual browser acceptance was performed for 1.0.3; earlier hardware acceptance remains tied to 1.0.0/1.0.1.

Before updating, take a cold backup of the data volume, Compose/env and exact current image and keep using the same volume. [Update and rollback](UPDATE-DOCKER.md).
