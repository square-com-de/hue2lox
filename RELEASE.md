# Hue2Lox 1.0.4

[Release and downloads / Release und Downloads](https://github.com/square-com-de/hue2lox/releases/tag/v1.0.4) · [Release notes / Hinweise](docs/RELEASE-NOTES-1.0.4.md) · [English installation](INSTALL.md) · [Deutsche Installation](INSTALL.de.md)

This patch keeps the dashboard working during frequent Loxone scene commands, hides light/scene names from callers without the control token and overhauls the documentation. The 1.0.3 musl security update and interface are retained. Native deployment remains experimental and amd64-only. See the release notes for tested scope, update instructions and limits.

Dieser Patch hält die Übersicht auch bei häufigen Loxone-Szenenbefehlen verfügbar, verbirgt Lampen- und Szenennamen vor Aufrufen ohne Steuer-Token und überarbeitet die Dokumentation. Das musl-Sicherheitsupdate und die Oberfläche aus 1.0.3 bleiben enthalten. Nativ bleibt experimentell und auf amd64 beschränkt. Geprüfter Umfang, Update-Anleitungen und Grenzen stehen in den Release-Hinweisen.

Docker Hub: `docker.io/dubctrl/hue2lox:1.0.4` · GHCR: `ghcr.io/square-com-de/hue2lox:1.0.4` (AMD64/ARM64). Prefer a fixed version. / Eine feste Version bevorzugen.

Historical releases and their packages remain unchanged: [RC6](https://github.com/square-com-de/hue2lox/releases/tag/v1.0.0-rc.6), [RC5](https://github.com/square-com-de/hue2lox/releases/tag/v1.0.0-rc.5), and earlier releases. / Historische Releases und Pakete bleiben unverändert.

Maintainers: [publication runbook](docs/GHCR-RELEASE.md).

Release links become usable after successful publication. Prior hardware acceptance remains scoped to 1.0.0/1.0.1. / Release-Links erst nach erfolgreichem Veröffentlichungsabschluss verwenden; frühere Hardwareabnahmen bleiben1.0.0/1.0.1 zugeordnet.
