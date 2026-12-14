# SpacePilot Tray

Macht eine alte **3Dconnexion SpacePilot (SP1, 046d:c625)** unter Windows 10/11 mit dem
**aktuellen 3DxWare 10.9** nutzbar. Die SP1 wird seit 3DxWare 10.5 nicht mehr erkannt –
die App liest sie direkt per HID aus und gibt sie über **USB/IP** als **SpaceMouse Pro (046d:c62b)** aus.
Damit funktionieren FreeCAD 1.x, Onshape, Fusion usw. wie mit einer aktuellen 3D-Maus.

Zusätzlich:
- **Display** der SP1 zeigt Status und die Beschriftung der Tasten 1–6 für das aktive Programm –
  automatisch aus der **3DxWare-Tastenbelegung** übernommen (Standardprofile + eigene Änderungen, deutsche Texte)
- **LED-Ring** folgt dem LED-Befehl des 3DxWare-Treibers
- **Tray-Symbol** mit Status (grün = alles verbunden, orange = halb, grau = SP1 fehlt)
- **Autostart** per Tray-Menü („Mit Windows starten“), ohne Admin-Rechte
- Automatisches Wiederverbinden (SP1 abziehen/anstecken, Host-Verbindung verloren)

## Voraussetzungen
1. [usbip-win2](https://github.com/vadimgrn/usbip-win2) installiert (Neustart nach der Installation)
2. 3DxWare 10 (aktuell) installiert
3. SpacePilot SP1 per USB angeschlossen

## Installation
- Unter **Actions → letzter Lauf → Artifacts** oder unter **Releases** `SpacePilotTray.exe` herunterladen
  und an einen festen Ort legen (z. B. `C:\Tools\SpacePilotTray\`).
- Starten, im Tray-Menü **„Mit Windows starten“** anhaken.
- `SpacePilotTray-Konsole.exe` ist dieselbe App mit Konsolenfenster – zur Fehlersuche.

Ohne EXE (mit Python ≥ 3.9): `pip install -r requirements.txt` und `pythonw SpacePilotTray.py`.

## Tray-Menü
| Eintrag | Funktion |
|---|---|
| Status | SpacePilot verbunden? Host (usbip/3DxWare) verbunden? |
| Neu verbinden | usbip detach + attach |
| Draufsicht-Modus | Kappe wie eine Draufsicht benutzen: Heben/Senken zoomt, vor/zurück verschiebt senkrecht, Drehen dreht um die Blickachse, seitlich Kippen um die Senkrechte (wird gespeichert) |
| Konfiguration öffnen / neu laden | `%APPDATA%\SpacePilotTray\config.json` |
| Protokoll öffnen | `%APPDATA%\SpacePilotTray\log.txt` |
| Mit Windows starten | Eintrag unter `HKCU\...\Run` |
| Beenden | Gerät abhängen, Display „Emulation beendet“, LED aus |

## Konfiguration (`config.json`)
Wird beim ersten Start mit Standardwerten angelegt. Fehlende Schlüssel werden ergänzt.

- `axis_map`: Achszuordnung. Ausgang i (x, y, z, rx, ry, rz) bekommt SP1-Achse `axis_map[i]`
  (0 = x links/rechts, 1 = y vor/zurück, 2 = z heben/senken, 3–5 = Rotationen).
  `[0, 2, 1, 3, 5, 4]` (mit `axis_sign[4] = -1`) entspricht dem „Draufsicht-Modus“ im Tray-Menü.
  Standard (`[0, 1, 2, 3, 4, 5]`) ist das Verhalten einer echten SpaceMouse: 3DxWare bezieht alles auf den Bildschirm,
  Drehen der Kappe dreht um die senkrechte Bildschirmachse.
- `axis_sign`: Vorzeichen für x, y, z, rx, ry, rz (`-1` dreht eine Achse um – global für alle Programme;
  pro Programm besser in den 3DxWare-Einstellungen)
- `axis_scale`: Skalierung (SP1 liefert ca. ±500)
- `button_map`: SP1-Taste → SpaceMouse-Pro-Taste
  - SP1: `1`–`6`, `T`, `L`, `R`, `F`, `Esc`, `Alt`, `Shift`, `Ctrl`, `Fit`, `Panel`, `+`, `-`, `Dom`, `3D`, `Config`
  - Pro: `Menu`, `Fit`, `T`, `L`, `R`, `F`, `Bottom`, `Back`, `RollCW`, `RollCCW`, `ISO1`, `ISO2`,
    `1`–`10`, `Esc`, `Alt`, `Shift`, `Ctrl`, `Rotation`, `PanZoom`, `Dominant`, `Plus`, `Minus`
  - Leerer Wert `""` = Taste nicht weitergeben
- `lcd.import_3dxware`: Beschriftung aus 3DxWare übernehmen (Standard `true`). Gelesen werden die Profile in
  `%ProgramFiles%\3Dconnexion\3DxWare\3DxWinCore\Cfg` samt Vererbung und deine Änderungen in
  `%APPDATA%\3Dconnexion\3DxWare\Cfg` (nur lesend; Änderungen in 3DxWare erscheinen beim nächsten Programmwechsel).
- `labels`: eigene Beschriftung der Tasten 1–6 je Programm, Schlüssel = Prozessname klein (`"freecad.exe"`),
  `"default"` für alle anderen. Nicht leere Einträge überschreiben die importierte Beschriftung.
  Die Beschriftung ist nur Anzeige – die Funktion legst du in 3DxWare fest.
- `app_names`: Anzeigename je Prozess für die Kopfzeile
- `lcd.layout`: `"2x3"` (links 1–3, rechts 4–6) oder `"3x2"` (oben 1–3, unten 4–6)
- `usbip`: Pfad zu `usbip.exe` (leer = automatisch), Port, busid, `auto_attach`

Beispiel:
```json
"labels": {
  "default": ["", "", "", "", "", ""],
  "freecad.exe": ["Skizze", "Block", "Tasche", "Verrund.", "Messen", "Ansicht"]
}
```

## Wie es funktioniert
```
SpacePilot SP1 --HID--> SpacePilotTray --USB/IP (127.0.0.1:3240)--> usbip-win2 --> "SpaceMouse Pro" --> 3DxWare --> FreeCAD ...
     ^  LCD/LED (Feature/Output-Reports)                                                 |
     +----------------------------------------- LED-Befehl (Output-Report 4) <------------+
```
Details zum Protokoll der SP1: [docs/HID_SpacePilot_SP1.md](docs/HID_SpacePilot_SP1.md)

## Entwicklung
```
pip install -r requirements-dev.txt
python -m pytest            # läuft auch unter Linux (ohne Hardware)
python SpacePilotTray.py --fake --no-tray --verbose   # ohne SP1, Testbewegungen
python tools/hid_probe.py record 30                   # SP1-Rohdaten anzeigen
```
Die GitHub-Action testet unter Linux und Windows und baut die EXE.
Ein Tag `v*` (z. B. `v0.1.0`) erzeugt ein Release mit den EXE-Dateien.

## Bekannte Punkte / Ideen
- Tasten, die eine echte SpaceMouse Pro nicht hat (L, 5, 6, +/−, ISO1), werden übertragen;
  in der 3DxWare-Oberfläche tauchen sie evtl. nicht auf → Belegung ggf. per XML in
  `%APPDATA%\3Dconnexion\3DxWare\Cfg`
- FreeCAD schaltet in 3DxWare je Workbench eigene Belegungen (Button Banks) – angezeigt wird derzeit die
  Standardbelegung, weil die aktive Workbench von außen nicht sichtbar ist (Idee: kleines FreeCAD-Makro,
  das die Workbench meldet)
- LCD-Lauflängenkodierung (Report 0x0E) für noch schnellere Updates
- 3DxWare fragt den Produktnamen sehr häufig ab (~60/s) – harmlos, wird nicht protokolliert

## Lizenz
MIT. LCD-Protokoll nach [3dxdisp](https://github.com/jtsiomb/3dxdisp) (MIT).
3Dconnexion, SpacePilot und SpaceMouse sind Marken von 3Dconnexion; dieses Projekt steht in keiner Verbindung zu 3Dconnexion.
