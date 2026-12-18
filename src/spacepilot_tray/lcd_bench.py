"""Messmodus für die Display-Übertragung: SpacePilotTray-Konsole.exe --lcd-bench

Misst am echten Gerät, wie lange Vollbild und Workbench-Wechsel mit den verschiedenen Verfahren dauern
(ungepackt, gepackt, gepackt + Pipeline) und ob das Bild dabei korrekt bleibt. Der Tray muss beendet sein.
"""
import logging
import statistics
import time

from . import i18n, lcd, winutil
from .sp1 import SP1_PID, SP1_VID

log = logging.getLogger("spacepilot_tray.bench")


def _screens():
    a = lcd.render_labels("FreeCAD", ["New", "Open...", "Save As...", "Preferences ...",
                                      "Ansicht Drehen +90", "Rückgängig"])
    b = lcd.render_labels("FreeCAD - Sketcher", ["Dimension", "Radialmenü", "Radialmenü", "Leave sketch",
                                                 "Ansicht Drehen +90", "Rückgängig"])
    return lcd.image_to_banks(a), lcd.image_to_banks(b)


def _send(dev, reports, pipeline):
    t0 = time.perf_counter()
    if pipeline > 1:
        dev.set_features_pipelined(reports, pipeline)
    else:
        for r in reports:
            dev.set_feature(r)
    return time.perf_counter() - t0


def _say(msg):
    print(msg, flush=True)
    log.info(msg)


def run():
    from . import hid_win
    i18n.set_language("auto")
    if not winutil.acquire_single_instance("Local\\SpacePilotTray"):
        winutil.message_box("SpacePilot Tray läuft noch - bitte zuerst über das Tray-Menü beenden.\n"
                            "SpacePilot Tray is still running - please quit it from the tray menu first.")
        return 1
    devs = hid_win.enumerate_devices(vid=SP1_VID, pid=SP1_PID, usage_page=1, usage=8)
    if not devs:
        _say("Keine SpacePilot (046d:c625) gefunden.")
        return 1
    dev = hid_win.HidDevice(devs[0])
    a, b = _screens()
    results = []
    try:
        # 1) Zeit je Report (synchron, ungepackt)
        reps = lcd.encode_updates(None, a, packed=False)
        times = []
        for r in reps:
            t0 = time.perf_counter()
            dev.set_feature(r)
            times.append((time.perf_counter() - t0) * 1000)
        _say("Zeit je Report: min %.1f ms, Median %.1f ms, max %.1f ms (%d Reports)"
             % (min(times), statistics.median(times), max(times), len(times)))

        variants = [("ungepackt", False, 1), ("gepackt", True, 1),
                    ("gepackt + Pipeline 4", True, 4), ("gepackt + Pipeline 16", True, 16)]
        for i, (name, packed, pipe) in enumerate(variants, 1):
            title = lcd.image_to_banks(lcd.render_status("Test %d von %d" % (i, len(variants)), name, ""))
            dev_state = None
            _send(dev, lcd.encode_updates(dev_state, title, packed=False), 1)
            time.sleep(1.0)
            full = lcd.encode_updates(None, a, packed=packed)
            t_full = _send(dev, full, pipe)
            time.sleep(1.5)
            switch = lcd.encode_updates(a, b, packed=packed)
            t_switch = _send(dev, switch, pipe)
            time.sleep(1.5)
            back = lcd.encode_updates(b, a, packed=packed)
            t_back = _send(dev, back, pipe)
            time.sleep(1.0)
            results.append((name, len(full), t_full, len(switch), t_switch, t_back))
            _say("%-24s Vollbild %3d Reports %5.0f ms | Wechsel %3d Reports %5.0f ms | zurück %5.0f ms"
                 % (name, len(full), t_full * 1000, len(switch), t_switch * 1000, t_back * 1000))
        _send(dev, lcd.encode_updates(None, lcd.image_to_banks(
            lcd.render_status("Messung fertig", "Ergebnis in log.txt", "")), packed=False), 1)
    finally:
        dev.close()
    best = min(results, key=lambda r: r[4])
    _say("Schnellster Workbench-Wechsel: %s (%.0f ms)" % (best[0], best[4] * 1000))
    _say("Bitte prüfen: War das FreeCAD-Testbild bei allen Tests sauber (keine verschobenen oder kaputten Zeichen)?")
    return 0
