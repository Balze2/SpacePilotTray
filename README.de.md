# SpacePilot Tray

[English version → README.md](README.md)

> 🤖 **Dieses Projekt wurde von Claude entwickelt, einem KI-Modell von Anthropic.**
> Siehe [Wie dieses Projekt entstanden ist](#wie-dieses-projekt-entstanden-ist).

<p align="center">
  <img src="docs/img/photo-freecad.jpg" alt="SpacePilot SP1 mit der FreeCAD-Tastenbelegung im Display" width="400">
  <img src="docs/img/photo-status.jpg" alt="SpacePilot SP1 mit Verbindungsstatus im Display" width="400"><br>
  <sub>Links: Belegung für FreeCAD, aus 3DxWare übernommen. Rechts: Status beim Verbinden.</sub>
</p>

Macht eine alte **3Dconnexion SpacePilot (SP1, 046d:c625)** unter Windows 10/11 mit dem
**aktuellen 3DxWare 10.9** nutzbar. Die SP1 wird seit 3DxWare 10.5 nicht mehr erkannt –
die App liest sie direkt per HID aus und gibt sie über **USB/IP** als **SpaceMouse Pro (046d:c62b)** aus.
Damit funktionieren FreeCAD 1.x, Onshape, Fusion usw. wie mit einer aktuellen 3D-Maus.

Zusätzlich:
- **Display** der SP1 zeigt Status und die Beschriftung der Tasten 1–6 für das aktive Programm (auch Onshape im Browser) –
  automatisch aus der **3DxWare-Tastenbelegung** übernommen (Standardprofile + eigene Änderungen, deutsche Texte)
- **LED-Ring** folgt dem LED-Befehl des 3DxWare-Treibers
- **Tasten, die eine SpaceMouse Pro nicht hat**, erledigt die App selbst: Dom (dominante Achse),
  +/− (Empfindlichkeit 25 … 300 %) und Tastenkürzel je Programm für 6, L und Config
- **Draufsicht-Modus** (Tray-Menü): Heben/Senken zoomt, Drehen dreht um die Blickachse
- **Deutsch / Englisch** umschaltbar im Tray-Menü unter „Sprache / Language“ (Standard: Windows-Sprache)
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
- Für die Beschriftung je FreeCAD-Workbench zusätzlich `SpacePilotTrayBridge-FreeCAD.zip` herunterladen
  (siehe [unten](#aktive-freecad-workbench-auf-dem-display)).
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
| Sprache / Language | Deutsch, English oder Automatisch (Windows-Sprache); gilt auch für die 3DxWare-Befehlsnamen |
| Beenden | Gerät abhängen, Display „Emulation beendet“, LED aus |

## Konfiguration (`config.json`)
Wird beim ersten Start mit Standardwerten angelegt. Fehlende Schlüssel werden ergänzt.

- `language`: `"auto"` (Windows-Sprache), `"de"` oder `"en"` – auch über das Tray-Menü umschaltbar
- `axis_map`: Achszuordnung. Ausgang i (x, y, z, rx, ry, rz) bekommt SP1-Achse `axis_map[i]`
  (0 = x links/rechts, 1 = y vor/zurück, 2 = z heben/senken, 3–5 = Rotationen).
  `[0, 2, 1, 3, 5, 4]` (mit `axis_sign[4] = -1`) entspricht dem „Draufsicht-Modus“ im Tray-Menü.
  Standard (`[0, 1, 2, 3, 4, 5]`) ist das Verhalten einer echten SpaceMouse: 3DxWare bezieht alles auf den Bildschirm,
  Drehen der Kappe dreht um die senkrechte Bildschirmachse.
- `axis_sign`: Vorzeichen für x, y, z, rx, ry, rz (`-1` dreht eine Achse um – global für alle Programme;
  pro Programm besser in den 3DxWare-Einstellungen)
- `axis_scale`: Skalierung (SP1 liefert ca. ±500)
- `button_map`: SP1-Taste → SpaceMouse-Pro-Taste oder eigene Aktion
  - SP1: `1`–`6`, `T`, `L`, `R`, `F`, `Esc`, `Alt`, `Shift`, `Ctrl`, `Fit`, `Panel`, `+`, `-`, `Dom`, `3D`, `Config`
  - **3DxWare wertet bei einer SpaceMouse Pro nur ihre 15 echten Tasten aus:**
    `Menu`, `Fit`, `T`, `R`, `F`, `RollCW`, `1`–`4`, `Esc`, `Alt`, `Shift`, `Ctrl`, `Rotation`.
    Andere Pro-Namen sind erlaubt, kommen aber nicht an.
  - Eigene Aktionen der App: `local:dominant` (nur stärkste Achse), `local:speed+` / `local:speed-`
    (Empfindlichkeit in den Stufen `speed_steps`), `shortcut` (Tastenkürzel aus `shortcuts`)
  - Standard: 5 → `RollCW` (in 3DxWare frei belegbar), 6/L/Config → `shortcut`, Dom/+/− → eigene Aktionen
  - Leerer Wert `""` = Taste nicht weitergeben
- `shortcuts`: Tastenkürzel je Programm (Prozessname klein, oder `"default"`), z. B.
  ```json
  "freecad.exe": { "6": {"keys": "ctrl+z", "label": "Rückgängig"}, "L": {"keys": "6", "label": "Ansicht links"} }
  ```
  Schreibweise: `ctrl`, `shift`, `alt`, `win` + Taste (`a`–`z`, `0`–`9`, `f1`–`f24`, `num0`–`num9`, `esc`, `enter`,
  `tab`, `space`, `delete`, `home`, `end`, `pgup`, `pgdn`, `left`/`right`/`up`/`down`, `plus`, `minus`)
- `speed_steps`: Empfindlichkeitsstufen in Prozent (Standard 25 … 300, Start bei 100)
- `lcd.packed` (Standard `true`): gepackte Display-Übertragung; bei Darstellungsfehlern auf `false` setzen
- `lcd.pipeline` (Standard `1`): so viele Display-Pakete gleichzeitig an Windows übergeben. Ob ein höherer Wert
  schneller ist, misst `SpacePilotTray-Konsole.exe --lcd-bench` (Tray vorher beenden; Ergebnis in `log.txt`)
- `lcd.import_3dxware`: Beschriftung aus 3DxWare übernehmen (Standard `true`). Gelesen werden die Profile in
  `%ProgramFiles%\3Dconnexion\3DxWare\3DxWinCore\Cfg` samt Vererbung und deine Änderungen in
  `%APPDATA%\3Dconnexion\3DxWare\Cfg` (nur lesend; Änderungen in 3DxWare erscheinen beim nächsten Programmwechsel).
- `labels`: eigene Beschriftung der Tasten 1–6 je Programm, Schlüssel = Prozessname klein (`"freecad.exe"`),
  `"default"` für alle anderen. Nicht leere Einträge überschreiben die importierte Beschriftung.
  Die Beschriftung ist nur Anzeige – die Funktion legst du in 3DxWare fest.
- `app_names`: Anzeigename je Prozess für die Kopfzeile
- `web_apps`: Programme im Browser. Ist einer der `browsers` im Vordergrund und enthält die Adresse (`url`, per
  UI Automation aus der Adressleiste gelesen, abschaltbar mit `read_url`) oder der Fenstertitel (`title`) einen der
  Texte unter `apps`, gilt der Schlüssel als aktives Programm (Standard: `"onshape"` bei `onshape.com`).
  Display, `labels`, `app_names` und `shortcuts` verwenden dann diesen Schlüssel; die 3DxWare-Belegung kommt aus
  dem Profil mit passendem `SiOpenAppName` (`Onshape.xml`). Unter `banks` wird der Anfang des Onshape-Tab-Namens
  im Fenstertitel einer 3DxWare-Bank zugeordnet (`Part Studio`, `Assembly`/`Baugruppe`, `Render Studio`, sonst
  `default`); den Skizzenmodus sieht die App nicht, dort gilt die Part-Studio-Belegung.
- `lcd.layout`: `"2x3"` (links 1–3, rechts 4–6), `"3x2"` (oben 1–3, unten 4–6) oder `"pairs"`
  (1/2 links, 3/4 Mitte, 5/6 rechts – passend zur Lage der Tasten unter dem Display, dafür schmalere Spalten)
- `usbip`: Pfad zu `usbip.exe` (leer = automatisch), Port, busid, `auto_attach`

Beispiel:
```json
"labels": {
  "default": ["", "", "", "", "", ""],
  "freecad.exe": ["Skizze", "Block", "Tasche", "Verrund.", "Messen", "Ansicht"]
}
```

## Aktive FreeCAD-Workbench auf dem Display
1. `freecad/Install_SpacePilotTrayBridge.bat` ausführen – sie kopiert den Ordner `freecad/SpacePilotTrayBridge` in
   den `Mod`-Ordner jeder FreeCAD-Version unter `%APPDATA%\FreeCAD\` (z. B. `%APPDATA%\FreeCAD\v1-0\Mod\`).
   Oder von Hand kopieren: den Ordner zeigt `App.getUserAppDataDir()` in der Python-Konsole von FreeCAD.
   Danach FreeCAD neu starten.
2. SpacePilotTray starten. FreeCAD sendet bei jedem Workbench-Wechsel und alle 5 s `workbench:<Name>` als
   UDP-Paket an `127.0.0.1:3241`. Der Port muss übereinstimmen (`PORT` in `InitGui.py`, `workbench.port` in
   `config.json`).
3. Test ohne FreeCAD: `python tools/send_workbench.py SketcherWorkbench` (FreeCAD muss im Vordergrund sein).

Der Name ist dieselbe ID, die FreeCAD an 3DxWare übergibt, und die `ButtonBank`-ID in `FreeCAD_Navlib.xml`.
Die Workbench-Bank liegt über der `Default`-Bank: Tasten, die sie nicht belegt, behalten ihre Standardbelegung.
Unbekannte Workbenches zeigen `Default`.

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
Wird auf GitHub ein Release veröffentlicht, hängt die Action die EXE-Dateien automatisch an.

## Bekannte Punkte / Ideen
- 3DxWare übersetzt die Tasten über eine feste Tabelle je Gerät (`HIDDev.dll`). Für die emulierte
  SpaceMouse Pro sind das nur deren 15 Tasten; deshalb erledigt die App Dom, +/− und Tastenkürzel selbst.
  Eine Emulation der SpaceMouse Enterprise (12 Zifferntasten) wäre denkbar, deren Tastenprotokoll ist aber
  nicht dokumentiert.
- FreeCAD schaltet in 3DxWare je Workbench eigene Belegungen (Button Banks, navlib-Property
  `commands.activeSet`); das ist von außen nicht sichtbar. Mit dem FreeCAD-Modul
  `freecad/SpacePilotTrayBridge` (siehe oben) folgt das Display der Workbench, ohne das Modul zeigt es `Default`.
- LCD-Lauflängenkodierung (Report 0x0E) für noch schnellere Updates
- 3DxWare fragt den Produktnamen sehr häufig ab (~60/s) – harmlos, wird nicht protokolliert

## Mitwirken
Beiträge sind willkommen – bitte das Repository **forken** und einen **Pull Request** stellen (direkt ändern kann,
wie bei jedem GitHub-Repository, nur der Inhaber). Vorher bitte `python -m pytest` ausführen.

## Mitwirkende
- [chrimiaut](https://github.com/chrimiaut) – Unterstützung der FreeCAD-Workbenches (FreeCAD-Modul `SpacePilotTrayBridge`, 0.6.0)

## Wie dieses Projekt entstanden ist
**SpacePilot Tray wurde von Claude (Modell: Claude Opus 5.5), einem KI-Modell von
[Anthropic](https://www.anthropic.com), in einem Chat mit dem Repository-Inhaber an zwei Abenden im
Dezember 2026 entwickelt.**

- **Claude** hat Analyse und Entwicklung übernommen: Recherche zur Treiberlage, die HID-Mitschnitt-Werkzeuge,
  das Entschlüsseln von Report-Formaten, Tastenbits und Achsrichtungen der SP1 aus den Mitschnitten,
  die USB/IP-Geräteemulation, die Display-Kodierung, den Import der 3DxWare-Konfiguration, die Tray-App,
  die Tests, die CI-Pipeline und diese Dokumentation.
- **Der Repository-Inhaber** besitzt die SpacePilot, hat die Ziele vorgegeben, jeden Test an der echten Hardware
  gemacht und zurückgemeldet, was funktioniert und was nicht (z. B. Achsrichtungen, Tasten 5/6, Beenden über das Tray).

Der Code wurde von einer KI geschrieben und an einem echten Aufbau getestet. Prüfe ihn wie jeden fremden Code,
bevor du dich darauf verlässt – und melde Probleme gern als Issue.

## Haftungsausschluss
Dieses Projekt steht in keiner Verbindung zu 3Dconnexion oder Logitech und wird von ihnen weder unterstützt noch
empfohlen. 3Dconnexion, SpacePilot und SpaceMouse sind Marken ihrer jeweiligen Inhaber. Die App emuliert eine
SpaceMouse Pro ausschließlich zur Interoperabilität mit einem Gerät, das du besitzt. Das Repository enthält keine
Software oder Dateien von 3Dconnexion; die App liest nur deine lokal installierte 3DxWare-Konfiguration.

## Lizenz
[MIT](LICENSE). LCD-Protokoll nach [3dxdisp](https://github.com/jtsiomb/3dxdisp) (MIT).
