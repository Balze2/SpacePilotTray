# Changelog

## 0.8.1 – 2026-12-18
- Onshape is now also recognized in Firefox: Firefox exposes its address bar as a combo box (not an edit field)
  to UI Automation. The address is now searched in the browser's own UI only (page content is skipped), and an
  empty result is retried a few times, because Firefox builds its accessibility tree only after the first request.
- New CI check `Browser-Adresserkennung`: starts real Firefox, Chrome and Edge on Windows and reads their address
  bar (`tools/urlprobe_check.py`)
- Log: no more `comtypes` debug lines in `--verbose`; the detected host (e.g. `cad.onshape.com`) is logged instead

## 0.8.0 – 2026-12-18
- Onshape in the browser is recognized: when Chrome, Edge, Firefox, Brave, Opera or Vivaldi is in the foreground
  and its address bar shows `onshape.com` (read via Windows UI Automation) or the window title contains "Onshape",
  the LCD shows "Onshape" instead of "chrome"/"firefox", and the labels of buttons 1–6 come from the 3DxWare
  Onshape profile (`Onshape.xml`, matched by `SiOpenAppName`). The address is only read when the window or its
  title changes.
- Onshape's 3DxWare button banks are used like FreeCAD workbenches: the bank follows the Onshape tab type in the
  window title ("Doc | Part Studio 1 - Google Chrome" → `Part Studio`; also `Assembly`/`Baugruppe`,
  `Render Studio`; renamed tabs → `Part Studio`), header e.g. `Onshape - Part Studio`. The Onshape profile's
  `Default` bank is almost empty, so without this the display showed only the general defaults. Sketch mode
  can't be seen from outside the browser and shows the Part Studio labels.
- New `web_apps` section in `config.json` (`browsers`, `read_url`, `apps`: key → `url`/`title` texts,
  `banks`: tab name prefix → bank);
  further browser apps can be added
- `labels`, `app_names` and `shortcuts` accept such keys (e.g. `"onshape"`) like process names
- New dependency `comtypes` (Windows only)

## 0.7.0 – 2026-12-18
- Faster LCD: packed reports (run-length, report `0x0E`) with an optimal per-row encoding –
  full frame ~2× faster, status messages (sensitivity, dominant, language) ~3× faster
- Obsolete frames are aborted: when switching workbenches quickly, the newest one is drawn right away
- Measuring mode `SpacePilotTray-Konsole.exe --lcd-bench`; optional pipelining of display reports (`lcd.pipeline`)
- Measured on a real SP1: each display report takes ~8.2 ms on the device side, so pipelining brings no gain
  (off by default). Full frame 2.4 s → 1.2 s, switching back to the default labels 0.9 s → 0.64 s; a workbench
  switch (mostly text) stays at ~0.87 s, close to what the display can do. Packed output verified as pixel-perfect.
- FreeCAD module polls the active workbench every 100 ms (was 300 ms)

## 0.6.0 – 2026-12-17
Contributed by [chrimiaut](https://github.com/chrimiaut); review fixes by Claude.

- LCD follows the active FreeCAD workbench: the new FreeCAD module `freecad/SpacePilotTrayBridge` reports the
  workbench name (e.g. `SketcherWorkbench`) by UDP to `127.0.0.1:3241`; the tray shows the matching 3DxWare
  button bank (`FreeCAD_Navlib.xml`) for buttons 1-4 instead of always `Default`, header e.g. `FreeCAD - Sketcher`
- Unknown workbenches fall back to the `Default` bank; without a heartbeat for `workbench.ttl` seconds (FreeCAD
  closed) the display returns to `Default`
- New `workbench` section in `config.json` (`enabled`, `host`, `port`, `apps`, `ttl`, `show_in_title`);
  changing `enabled`/`host`/`port` needs a restart of the tray
- `tools/send_workbench.py` sends a workbench name by hand (test without FreeCAD)
- Workbench banks are laid over the `Default` bank, so buttons a workbench doesn't define (views, Fit, Roll on
  button 5, …) keep their default labels; after a TTL timeout the same workbench is shown again as soon as FreeCAD
  reports it (review fixes)
- Releases now also contain `SpacePilotTrayBridge-FreeCAD.zip` with the FreeCAD module and its installer

## 0.5.0 – 2026-12-14
- English / German user interface (tray menu, tooltip, LCD, messages, 3DxWare command names),
  switchable via tray menu "Language / Sprache"; default follows the Windows display language
- Shortcut labels can be given per language (`{"de": ..., "en": ...}`)

## 0.4.1 – 2026-12-14
- New LCD layout `"pairs"` (1/2 left, 3/4 middle, 5/6 right – matching the keys below the display)
- Real photos in the README

## 0.4.0 – 2026-12-14
- Button 5 → SpaceMouse Pro "Roll" (3DxWare only evaluates the Pro's 15 physical buttons)
- Dom (dominant axis) and +/− (sensitivity, 25–300 %) handled by the app, with short LCD feedback
- Per-application keyboard shortcuts for buttons 6, L and Config (`shortcuts` in `config.json`)
- Existing configurations are migrated automatically

## 0.3.0 – 2026-12-14
- LCD labels for buttons 1–6 imported from the 3DxWare configuration (installed profiles with inheritance,
  user changes, localized names)

## 0.2.2 – 2026-12-14
- "Top view" mode also swaps the rotation axes (twist = rotate around the viewing axis)

## 0.2.1 – 2026-12-14
- Quitting from the tray menu reliably ends the process

## 0.2.0 – 2026-12-14
- Configurable axis mapping (`axis_map`) and tray switch for zooming by lifting/pressing the cap

## 0.1.0 – 2026-12-14
- First version: SP1 → SpaceMouse Pro via USB/IP, LCD status/labels, LED ring, tray icon, autostart,
  automatic reconnect, CI build of the EXE
