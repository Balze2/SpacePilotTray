# SpacePilot Tray

**Use an old 3Dconnexion SpacePilot (SP1, USB `046d:c625`) on Windows 10/11 with the current 3DxWare 10 driver –
including its LCD, LED ring and all 21 buttons.**

[Deutsche Version → README.de.md](README.de.md)

> 🤖 **This project was developed by Claude, an AI model made by Anthropic.**
> See [How this project was made](#how-this-project-was-made).

<p align="center">
  <img src="docs/img/photo-freecad.jpg" alt="SpacePilot SP1 with the FreeCAD button labels on its LCD" width="400">
  <img src="docs/img/photo-status.jpg" alt="SpacePilot SP1 LCD showing the connection status" width="400"><br>
  <sub>Left: labels for FreeCAD, imported from 3DxWare. Right: status while connecting.</sub>
</p>

3Dconnexion dropped the original SpacePilot in 3DxWare 10.5. Newer applications (FreeCAD 1.x, Onshape,
Fusion, …) only talk to the current driver, so the device became a paperweight.
SpacePilot Tray reads the SP1 directly over HID and presents it to Windows – via **USB/IP** – as a
**SpaceMouse Pro (`046d:c62b`)**, which 3DxWare fully supports. No kernel driver of its own, no test signing,
no extra hardware.

## Features
- **6DoF navigation through the current 3DxWare** – every app that supports a SpaceMouse Pro works
- **LCD (240×64)** shows connection status and the labels of buttons 1–6 for the application in the
  foreground – **imported automatically from your 3DxWare button configuration** (defaults + your own changes);
  browser apps such as **Onshape** are recognized by the browser's address (`web_apps` in `config.json`)
- **LED ring** follows the driver's LED command
- **Buttons a SpaceMouse Pro doesn't have** are handled by the app itself:
  `Dom` (dominant axis), `+`/`−` (sensitivity 25 … 300 %), and per-application keyboard shortcuts for `6`, `L`, `Config`
- **"Top view" mode** (tray menu): lift/press the cap to zoom, twist to rotate around the viewing axis
- **Tray icon** with status (green = all connected, orange = half, grey = SpacePilot missing), autostart with Windows
  (no admin rights), automatic reconnect after unplugging or losing the host connection
- **English / German** user interface, switchable in the tray menu
- Single `.exe`, no Python needed

## Requirements
1. Windows 10/11 (x64)
2. [usbip-win2](https://github.com/vadimgrn/usbip-win2) (signed USB/IP driver) – reboot after installing
3. Current 3DxWare 10 from 3Dconnexion
4. The SpacePilot (SP1) connected via USB

Tested by the project owner on Windows 11 with 3DxWare 10.9 (3DxWinCore 17.9) and FreeCAD 1.x.

## Installation
1. Download `SpacePilotTray.exe` from **[Releases](../../releases)** (or from the latest run under
   **Actions → Artifacts**).
2. Put it in a permanent folder, e.g. `C:\Tools\SpacePilotTray\` (autostart remembers this path).
3. Start it. Once the tray icon turns green, tick **"Start with Windows"** in the tray menu.

For FreeCAD workbench labels also download `SpacePilotTrayBridge-FreeCAD.zip` (see
[below](#show-the-active-freecad-workbench-on-the-lcd)).

`SpacePilotTray-Konsole.exe` is the same program with a console window – useful for troubleshooting
(`--verbose`). Log file: `%APPDATA%\SpacePilotTray\log.txt`.

The user interface (tray menu, LCD texts, messages) is available in **English and German** – switch via
**tray menu → "Language / Sprache"** (default: follows the Windows display language).

## Button mapping (default)
3DxWare translates the buttons of each device with a fixed internal table. For the emulated SpaceMouse Pro it
only evaluates the Pro's 15 physical buttons – so the SP1's extra buttons are handled locally:

| SP1 button | goes to | |
|---|---|---|
| 1–4, T, R, F, Fit, Esc, Alt, Shift, Ctrl | 3DxWare (same button on the Pro) | assign in 3DxWare as usual |
| Panel | 3DxWare: Menu | opens the 3Dconnexion settings |
| 3D | 3DxWare: Rotation on/off | |
| 5 | 3DxWare: Roll | freely assignable in 3DxWare |
| 6, L, Config | keyboard shortcut per application | e.g. FreeCAD: `Ctrl+Z`, `6` (left view), `0` (isometric) |
| Dom | app: dominant mode | only the strongest axis is passed on |
| + / − | app: sensitivity | 25 / 50 / 75 / 100 / 125 / 150 / 200 / 300 % |

Everything is configurable in `%APPDATA%\SpacePilotTray\config.json` (created on first start; reload via
tray menu). See the [German README](README.de.md#konfiguration-configjson) for all options.

## How it works
```
SpacePilot SP1 --HID--> SpacePilotTray --USB/IP (127.0.0.1:3240)--> usbip-win2 --> "SpaceMouse Pro" --> 3DxWare --> FreeCAD, ...
      ^  LCD / LED (feature / output reports)                                              |
      +--------------------------------------- LED command (output report 4) <-------------+
```
- **HID access** with plain `ctypes` (SetupAPI / hid.dll), no third-party HID library
- **USB/IP server** (protocol 1.1.1) emulating a full-speed HID device with SpaceMouse Pro descriptors;
  it listens on `127.0.0.1` only
- **LCD** via the SP1's feature reports; only changed columns are transmitted (a full frame takes ~2.4 s,
  a label change a fraction of that)
- **3DxWare import**: reads (read-only) the profiles in `%ProgramFiles%\3Dconnexion\3DxWare\3DxWinCore\Cfg`
  with their inheritance chain, your changes in `%APPDATA%\3Dconnexion\3DxWare\Cfg`, and the localized names

Protocol details of the SP1 (report formats, button bits, axis directions, LCD):
[docs/HID_SpacePilot_SP1.md](docs/HID_SpacePilot_SP1.md)

## Show the active FreeCAD workbench on the LCD
1. Run `freecad/Install_SpacePilotTrayBridge.bat` – it copies the folder `freecad/SpacePilotTrayBridge` into the
   `Mod` folder of every FreeCAD version under `%APPDATA%\FreeCAD\` (e.g. `%APPDATA%\FreeCAD\v1-0\Mod\`).
   Or copy it by hand: `App.getUserAppDataDir()` in FreeCAD's Python console shows the folder. Restart FreeCAD.
2. Start SpacePilotTray. FreeCAD sends `workbench:<Name>` as a UDP datagram to `127.0.0.1:3241` on every
   workbench change and every 5 s. Both ports must match (`PORT` in `InitGui.py`, `workbench.port` in `config.json`).
3. Test without FreeCAD: `python tools/send_workbench.py SketcherWorkbench` (FreeCAD must be the foreground window).

The workbench name is the same ID FreeCAD gives 3DxWare and the `ButtonBank` ID in `FreeCAD_Navlib.xml`.
A workbench bank is laid over the `Default` bank: buttons it does not define keep their default assignment,
unknown workbenches show `Default`.

## Limitations
- Only the SpacePilot SP1 (`046d:c625`) is supported. Other legacy devices would need their own mapping.
- FreeCAD switches button banks per workbench inside 3DxWare (navlib property `commands.activeSet`), which is
  not visible from outside. Install the FreeCAD module in `freecad/SpacePilotTrayBridge` (see below) so the LCD
  can follow the workbench; without it the LCD shows the `Default` bank.
- Emulating a SpaceMouse Enterprise (12 number keys) would let 3DxWare handle buttons 5/6 directly, but its
  button protocol is undocumented.
- Tested on a single setup so far – feedback via issues is very welcome.

## Contributing
Contributions are welcome – please **fork** the repository and open a **pull request** (direct pushes are only
possible for the owner, as on every GitHub repository). Please run `python -m pytest` before submitting.

## Related projects
- [SpacePilotBridge](https://github.com/Rendermaster69/SpacePilotBridge) – same goal (SP1 → virtual SpaceMouse
  for 3DxWare) with a different virtual-driver approach, LCD widgets and per-app control profiles
- [spacepilot-bridge](https://github.com/dewi-ny-je/spacepilot-bridge) – hardware bridge on an RP2040 board
- [spacepilot-windows](https://github.com/dewi-ny-je/spacepilot-windows) – Windows port of the *axial* driver,
  replacing 3DxWare altogether
- [USB-Emulation](https://github.com/arpruss/USB-Emulation) – Spaceball 4000 via USB/IP (Python), an early proof
  that 3DxWare accepts USB/IP-emulated devices
- [3dxdisp](https://github.com/jtsiomb/3dxdisp) – the SpacePilot LCD protocol this project builds on
- [spacenavd](https://github.com/FreeSpacenav/spacenavd) – the open-source driver for Linux/BSD

## Development
```
pip install -r requirements-dev.txt
python -m pytest                                       # runs on Linux too, no hardware needed
python SpacePilotTray.py --fake --no-tray --verbose    # without a SpacePilot (synthetic motion)
python tools/hid_probe.py record 30                    # show raw SP1 reports
```
GitHub Actions run the tests on Linux and Windows and build both EXEs. Publishing a GitHub release
attaches the EXEs to it automatically.

## Contributors
- [chrimiaut](https://github.com/chrimiaut) – FreeCAD workbench support (FreeCAD module `SpacePilotTrayBridge`, 0.6.0)

## How this project was made
**SpacePilot Tray was developed by Claude (model: Claude Opus 5.5), an AI model by
[Anthropic](https://www.anthropic.com), in a chat conversation with the repository owner over two evenings in
December 2026.**

- **Claude** did the analysis and engineering: researching the driver situation, writing the HID capture tools,
  decoding the SP1's report formats, button bits and axis directions from the owner's captures, the USB/IP
  device emulation, the LCD encoder, the 3DxWare configuration import, the tray application, the tests,
  the CI pipeline and this documentation.
- **The repository owner** owns the SpacePilot, defined the goals, ran every test on real hardware and reported
  back what worked and what didn't (e.g. axis directions, buttons 5/6, shutting down from the tray).

The code was written by an AI and tested on one real setup. Review it like any other third-party code before
relying on it – and please report problems via issues.

## Disclaimer
This project is not affiliated with, endorsed by or supported by 3Dconnexion or Logitech.
3Dconnexion, SpacePilot and SpaceMouse are trademarks of their respective owners. The app emulates a
SpaceMouse Pro purely for interoperability with a device you own. No 3Dconnexion software or files are
included in this repository; the app only reads your locally installed 3DxWare configuration.

## License
[MIT](LICENSE). The LCD protocol follows [3dxdisp](https://github.com/jtsiomb/3dxdisp) (MIT).
