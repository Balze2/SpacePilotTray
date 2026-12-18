# SpacePilot SP1 – HID-Analyse (Mitschnitt 13.12.2026)

Gerät: 3Dconnexion SpacePilot, VID 046d, PID c625, bcdDevice 0405
HID: Usage Page 0x01 / Usage 0x08 (Multi-axis Controller), Input 7 Byte, Output 2 Byte, Feature 8 Byte

## Input-Reports (je 7 Byte inkl. Report-ID)
- ID 1: Translation x, y, z (int16 LE), Logical −500…500
- ID 2: Rotation rx, ry, rz (int16 LE), Logical −500…500
- ID 3: Tasten, 3 Byte Bitmaske (Bit 0…20); die Bytes danach sind Füllmüll → mit 0x1FFFFF maskieren

## Achsrichtungen
| Bewegung                    | Achse |
|-----------------------------|-------|
| Kappe nach rechts           | x +   |
| nach vorn (vom Nutzer weg)  | y −   |
| runterdrücken               | z +   |
| nach vorn kippen            | rx −  |
| nach links kippen           | ry +  |
| im Uhrzeigersinn drehen     | rz +  |

Entspricht der 3Dconnexion-Rohdatenkonvention; unter 3DxWare 10.9 als emulierte SpaceMouse Pro
ergibt sich das Standardverhalten (Objekt folgt der Kappe).

## Tastenbits
| Bit | Taste | Bit | Taste  |
|-----|-------|-----|--------|
| 0–5 | 1–6   | 14  | Fit    |
| 6   | T     | 15  | Panel  |
| 7   | L     | 16  | +      |
| 8   | R     | 17  | −      |
| 9   | F     | 18  | Dom    |
| 10  | Esc   | 19  | 3D     |
| 11  | Alt   | 20  | Config |
| 12  | Shift |     |        |
| 13  | Ctrl  |     |        |

(+/− noch einzeln zu bestätigen)

## Ausgaben
- LED-Ring unter der Kappe: Output-Report 0x04, 1 Bit (LED-Page 0x08). Ein-/Ausblenden macht die Firmware.
- LCD 240×64, monochrom:
  - Feature 0x0C `[bank 0–7, spalte, 0]` – Schreibposition
  - Feature 0x0D `[7 Spaltenbytes]` – 7 Spalten à 8 Pixel, Bit 0 oben, Position zählt mit
  - Feature 0x0E `[n1, p1, n2, p2, n3, p3]` – Lauflängenkodierung: Muster p1 n1-mal usw. Mit Nullen auf 8 Byte
    aufgefüllt; die App verwendet immer drei Paare mit n ≥ 1 (am Gerät geprüft, pixelgenau)
  - Jeder Feature-Report braucht am Gerät ~8,2 ms (Median), unabhängig von Typ und Übergabe; mehrere gleichzeitig
    offene Anfragen (Pipeline) bringen nichts. Vollbild ungepackt 296 Reports ≈ 2,4 s, gepackt ≈ 141 Reports ≈ 1,2 s
- Weitere Feature-Reports (Vendor-Page 0xff00): 0x09/0x0A sehen nach Kalibrierdaten aus – **nicht beschreiben**.
  0x0F schaltet laut Forum das LCD ab; 0x10/0x11 unbekannt.

Quelle LCD-Protokoll: github.com/jtsiomb/3dxdisp (MIT)
