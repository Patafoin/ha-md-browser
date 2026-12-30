# MD Browser für Home Assistant

🇬🇧 [Read in English](https://github.com/Patafoin/ha-md-browser/blob/main/README.md) · 🇫🇷 [Lire en français](https://github.com/Patafoin/ha-md-browser/blob/main/README.fr.md)

[![Marketplace (HACS)](https://img.shields.io/badge/Marketplace%20%28HACS%29-default-41BDF5.svg)](https://hacs.xyz/)
[![GitHub release](https://img.shields.io/github/v/release/Patafoin/ha-md-browser)](https://github.com/Patafoin/ha-md-browser/releases)
[![Validate](https://github.com/Patafoin/ha-md-browser/actions/workflows/validate.yml/badge.svg)](https://github.com/Patafoin/ha-md-browser/actions/workflows/validate.yml)
[![Tests](https://github.com/Patafoin/ha-md-browser/actions/workflows/tests.yml/badge.svg)](https://github.com/Patafoin/ha-md-browser/actions/workflows/tests.yml)

Lesen Sie einen Ordner mit **Markdown**-Notizen direkt aus der Seitenleiste von Home Assistant: links der Ordnerbaum, in der Mitte die gewählte Seite, dargestellt in Ihrem Theme. Nur lesend.

![Eine Seite](https://raw.githubusercontent.com/Patafoin/ha-md-browser/main/docs/images/en/page.png)

Die Oberfläche der Integration ist auf Englisch und Französisch verfügbar; bei anderen Sprachen erscheint sie auf Englisch.

## Funktionen

- Ein **Eintrag in der Seitenleiste pro Ordner** (für mehrere Ordner die Integration mehrmals hinzufügen), jeweils mit eigenem Titel und Symbol.
- **Baumansicht** der Ordner und Markdown-Dateien (`.md`, `.markdown`) mit Filter. Ordner ohne Markdown-Datei werden nicht angezeigt.
- Ein Ordner mit einer `README.md` oder `index.md` zeigt diese an; andernfalls wird sein Inhalt aufgelistet.
- **Darstellung**: CommonMark, Tabellen, Aufgabenlisten, Durchstreichungen, Fußnoten, Anker für Überschriften. YAML-Front-Matter (Obsidian, statische Websites) wird ausgeblendet.
- **Relative Links** zwischen Seiten (`../guide/setup.md`, `setup.md#install`, `/index.md` ab dem Stammordner) öffnen sich im Panel; Zurück-Taste und Lesezeichen funktionieren. Externe Links öffnen sich in einem neuen Tab.
- **Bilder** aus dem Ordner (`png`, `jpg`, `gif`, `webp`, `avif`, `svg`…) werden angezeigt.
- Auch auf dem Smartphone nutzbar: Der Baum wird zu einer ausklappbaren Leiste.

## Sicherheit

Die Integration zeigt *nur* das, was Sie ausgewählt haben, und *nur* den Personen, die Sie ausgewählt haben.

- **Auf den Ordner beschränkt.** Der Browser sendet immer nur einen Pfad relativ zum Ordner. `..`, absolute Pfade, Laufwerksbuchstaben, Backslashes sowie versteckte Dateien und Ordner (`.git`, `.obsidian`, `.env`…) werden abgelehnt. Symbolische Links werden aufgelöst und abgelehnt, wenn sie aus dem Ordner herausführen. Unter Linux und macOS wird die tatsächlich geöffnete Datei nach dem Öffnen erneut geprüft.
- **Nur Markdown und Bilder.** Nichts anderes wird je gelesen, auch nicht innerhalb des Ordners — ein Link namens `notes.md`, der auf `secrets.yaml` zeigt, wird abgelehnt.
- **Kein Skript.** Seiten werden auf dem Server dargestellt und mit einer Positivliste bereinigt ([nh3](https://github.com/messense/nh3), der Rust-Sanitizer *ammonia*): Kein `<script>`, kein Event-Handler, kein `javascript:`-Link, kein iframe, kein Formular, kein SVG und kein Inline-Style bleibt übrig. Links zu Dateien außerhalb des Ordners verlieren ihre URL.
- **Bilder** werden über eine authentifizierte Ansicht ausgeliefert, mit URLs, die für den aktuellen Benutzer signiert und eine Stunde gültig sind, sowie mit `X-Content-Type-Options: nosniff` und einer isolierenden `Content-Security-Policy` (ein einzeln geöffnetes SVG führt kein Skript aus).
- **Standardmäßig nur für Administratoren.** Die Option *Administrators only* blendet den Eintrag in der Seitenleiste für andere Benutzer aus **und** lehnt deren Anfragen auf dem Server ab. Deaktivieren Sie sie, um einen Ordner für alle Benutzer freizugeben.
- Der Konfigurationsordner von Home Assistant (oder ein Ordner, der ihn enthält) und das gesamte Laufwerk können nicht gewählt werden.
- Abgelehnte Anfragen werden als Warnung protokolliert, mit dem Namen des Benutzers.

## Installation

[![HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Patafoin&repository=ha-md-browser&category=integration)

1. Einstellungen → **Marketplace** → nach **MD Browser** suchen und installieren. Vor Home Assistant 2026.11 genauso in **HACS**.
2. Starten Sie Home Assistant neu, wenn Sie dazu aufgefordert werden.
3. **Einstellungen → Geräte & Dienste → Integration hinzufügen → MD Browser**.

[![Config flow](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=md_browser)

## Konfiguration

| Feld | |
|---|---|
| *Folder* (Ordner) | Absoluter Pfad, **so wie Home Assistant ihn sieht**. Docker: der Pfad im Container (Volume einbinden). Home Assistant OS: `/share/…`, `/media/…` oder ein Netzwerkspeicher. Windows/macOS (Core): ein vollständiger Pfad wie `C:\Docs` oder `/Users/ich/Docs`. |
| *Sidebar title*, *Icon* | Später in den Optionen änderbar. Die Adresse der Seite (`/md-browser-<titel>`) wird bei der Erstellung festgelegt. |
| *Administrators only* | Standardmäßig aktiviert. |

Um einen Eintrag auf einen anderen Ordner zu richten: ⋮ → *Neu konfigurieren*.

## Grenzen

- Nur lesend: keine Bearbeitung.
- Dateien über 2 MB (Seiten) bzw. 20 MB (Bilder) werden nicht angezeigt; sehr große Ordner (über 10.000 Einträge) werden nur teilweise aufgelistet.
- Bild-URLs laufen nach einer Stunde ab: Öffnen Sie die Seite erneut, um sie zu erneuern.
- Externe Bilder (`https://…`) lädt Ihr Browser von deren Website.

## Lizenz

MIT
