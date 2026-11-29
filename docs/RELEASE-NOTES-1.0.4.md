# Hue2Lox 1.0.4

Use versioned assets only after the publication workflow succeeds. / Versionierte Dateien erst nach erfolgreichem Veröffentlichungsworkflow verwenden.

## Deutsch

**Fehlerbehebungen:**

- **Übersicht unter Last:** Schaltet Loxone häufig Szenen, zeigte die Übersicht teils „Verbindung unterbrochen“ (HTTP 503), weil jeder Szenenbefehl eine laufende Aktualisierung abbrach. Die Aktualisierung wird jetzt bis zu dreimal wiederholt; ändert sich weiter etwas, werden die frischen Daten ohne Zwischenspeichern ausgeliefert.
- **Steuerbefehle:** Das Steuer-Token wird geprüft, bevor der Lampen- oder Szenenpfad aufgelöst wird. Ohne Token antworten bekannte und unbekannte Pfade gleich (401); Namen lassen sich nicht mehr durch Ausprobieren ermitteln. Mit gültigem Token ändert sich nichts.

**Dokumentation:** Vollständig überarbeitet: aktueller Stand und historische Berichte sind getrennt ([Übersicht](INDEX.md)), Szenen-Ein/Aus und reiner Szenenaufruf sind in Handbüchern und Tutorial erklärt, Sicherungen von Named Volumes, Installationsordnern und nativen Installationen sind unterschieden, Konfigurationsorte und direktes HTTPS sind beschrieben. Der README-Screenshot zeigt die aktuelle Oberfläche.

**Intern:** Das Routing in `app.py` läuft über Tabellen, Konfiguration (`config.py`), statische Dateien (`static_assets.py`) und Loxone-Steuerung (`control_api.py`) sind eigene Module; im Web-UI teilen sich Anfragen und Downloads gemeinsame Hilfsfunktionen. Kein geändertes Verhalten außer den Fehlerbehebungen oben.

Oberfläche, Szenen-Ein/Aus, RGB/Lumitech/Weiß/Dimmen, Installer und alle Daten bleiben unverändert. Docker auf Linux bleibt der bevorzugte Weg, nativ bleibt experimentell/amd64.

**Geprüfter Umfang:** Automatisierte CI an diesem Quellstand: Unit-Tests, HTTP/HTTPS-Container- und Installertests, Docker-Update und Rollback, native Paket-/systemd-Lebenszyklen auf Debian 12/13 und Ubuntu 24.04/26.04, Image-Inventar und Schwachstellenscan für AMD64/ARM64. Der Screenshot stammt aus einem lokalen Start dieses Quellstands. Keine neue Hardwareabnahme; frühere Hardwareabnahmen bleiben 1.0.0/1.0.1 zugeordnet.

Vor Updates Datenvolume, Compose/env und bisherige exakte Image-ID kalt sichern und dasselbe Volume weiterverwenden. [Update und Rollback](UPDATE-DOCKER.de.md).

## English

**Fixes:**

- **Overview under load:** With frequent Loxone scene commands, the overview could show "connection interrupted" (HTTP 503) because every scene command aborted a running refresh. The refresh is now retried up to three times; if it keeps changing, the fresh read is served without caching it.
- **Control commands:** The control token is checked before the light or scene path is resolved. Without the token, known and unknown paths answer the same (401), so names can no longer be probed. Authorized requests are unchanged.

**Documentation:** Fully revised: current instructions are separated from historical reports ([index](INDEX.md)); scene on/off versus recall is explained in manuals and tutorial; named-volume, installation-folder and native backups are distinguished; configuration locations and direct HTTPS are described. The README screenshot shows the current interface.

**Internal:** `app.py` routes through tables; configuration (`config.py`), static assets (`static_assets.py`) and Loxone control (`control_api.py`) are separate modules; the web UI shares request and download helpers. No behaviour change beyond the fixes above.

Interface, scene on/off, RGB/Lumitech/white/dimming, the installer and all data are unchanged. Linux Docker remains preferred; native remains experimental/amd64.

**Validated scope:** Automated CI at this source: unit tests, HTTP/HTTPS container and installer tests, Docker update and rollback, native package/systemd lifecycles on Debian 12/13 and Ubuntu 24.04/26.04, image inventory and vulnerability scan for AMD64/ARM64. The screenshot comes from a local run of this source. No new hardware acceptance; earlier hardware evidence remains tied to 1.0.0/1.0.1.

Before updating, take a cold backup of the data volume, Compose/env and exact current image and keep using the same volume. [Update and rollback](UPDATE-DOCKER.md).
