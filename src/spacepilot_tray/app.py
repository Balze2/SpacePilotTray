"""SpacePilot Tray: verbindet SP1, USB/IP-Emulation, Display und Tray-Symbol.

Aufruf: SpacePilotTray.exe [--fake] [--no-tray] [--no-attach] [--verbose]
"""
import argparse
import logging
import logging.handlers
import os
import sys
import threading
import time

from . import __version__, config as cfgmod, i18n, keys, lcd, usbip_client, winutil, workbench
from .i18n import tr
from .sp1 import FakeSpacePilot, SpacePilot, REP_TRANS
from .usbip_device import UsbipServer, axes_report, buttons_report

log = logging.getLogger("spacepilot_tray")


def setup_logging(verbose):
    os.makedirs(cfgmod.config_dir(), exist_ok=True)
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    logging.getLogger("comtypes").setLevel(logging.WARNING)     # sonst Tausende Zeilen je Abfrage
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    fh = logging.handlers.RotatingFileHandler(os.path.join(cfgmod.config_dir(), "log.txt"),
                                              maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    if sys.stdout is not None and not getattr(sys, "frozen", False):
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        root.addHandler(sh)


class App:
    def __init__(self, args):
        self.args = args
        self.cfg = cfgmod.load()
        i18n.set_language(self.cfg["language"])
        self._apply_cfg()
        self.quitting = False
        self.host_state = "host.waiting"
        self.usbip_port = None
        self.current_exe = None
        self.current_title = ""
        self.current_wb = None             # zuletzt gemeldeter FreeCAD-Arbeitsbereich (z. B. "SketcherWorkbench")
        self._wb_time = 0.0
        self.wb_listener = None
        self.icon = None
        self._attach_now = threading.Event()
        self._display_lock = threading.Lock()
        self._done = threading.Event()
        u = self.cfg["usbip"]
        self.server = UsbipServer(u["host"], u["port"], u["busid"],
                                  on_led=self._on_led, on_attached=self._on_attached,
                                  on_detached=self._on_detached)
        self.dx = None                     # 3DxWare-Belegungen (wird im Hintergrund geladen)
        self.dominant = False
        self._last_mask = 0
        self._overlay = None               # (Bild, gültig bis) für kurze Statusmeldungen
        self._overlay_timer = None
        cls = FakeSpacePilot if args.fake else SpacePilot
        self.sp = cls(self._on_axes, self._on_buttons, self._on_device)
        self._apply_cfg()

    # ---------------- Konfiguration
    def _apply_cfg(self):
        self.button_table = cfgmod.build_button_table(self.cfg)
        self.local_table = cfgmod.build_local_table(self.cfg)
        steps = list(self.cfg["speed_steps"])
        if getattr(self, "speed_index", None) is None or self.speed_index >= len(steps):
            self.speed_index = min(range(len(steps)), key=lambda i: abs(steps[i] - 100))
        self.axis_sign = list(self.cfg["axis_sign"])
        self.axis_map = list(self.cfg["axis_map"])
        self.axis_scale = float(self.cfg["axis_scale"])
        if getattr(self, "sp", None) is not None:
            self.sp.lcd_packed = bool(self.cfg["lcd"].get("packed", True))
            self.sp.lcd_pipeline = int(self.cfg["lcd"].get("pipeline", 1))
        self._raw = [0] * 6

    def reload_config(self):
        try:
            self.cfg = cfgmod.load()
            self._apply_cfg()
            log.info("Konfiguration neu geladen")
            self.update_display()
            i18n.set_language(self.cfg["language"])
            self._notify(tr("notify.reloaded"))
        except Exception as e:
            log.error("Konfiguration fehlerhaft: %s", e)
            winutil.message_box(tr("msg.cfg_error", e=e), error=True)

    # ---------------- Datenfluss SP1 -> Host
    @property
    def speed(self):
        return self.cfg["speed_steps"][self.speed_index] / 100.0

    def _on_axes(self, rid, values):
        off = 0 if rid == REP_TRANS else 3
        self._raw[off:off + 3] = values
        out = cfgmod.map_axes(self._raw, self.axis_map, self.axis_sign, self.axis_scale * self.speed)
        if self.dominant:
            # nur die stärkste der sechs Achsen weitergeben; beide Reports senden, damit der Rest auf 0 geht
            top = max(range(6), key=lambda i: abs(out[i]))
            out = [v if i == top else 0 for i, v in enumerate(out)]
            self.server.push_report(axes_report(1, out[0:3]))
            self.server.push_report(axes_report(2, out[3:6]))
            return
        changed = range(off, off + 3)
        for out_rid, lo in ((1, 0), (2, 3)):       # nur Reports senden, deren Quellen sich geändert haben
            if any(self.axis_map[i] in changed for i in range(lo, lo + 3)):
                self.server.push_report(axes_report(out_rid, out[lo:lo + 3]))

    def set_language(self, setting):
        """Sprache umschalten ("auto", "de", "en"), speichern und alles neu beschriften."""
        try:
            cfg = cfgmod.load()
            cfg["language"] = setting
            cfgmod.save(cfg)
            self.cfg = cfg
            self._apply_cfg()
        except Exception as e:
            log.error("Sprache umschalten fehlgeschlagen: %s", e)
            return
        lang = i18n.set_language(setting)
        log.info("Sprache: %s (%s)", setting, lang)
        threading.Thread(target=self._load_dxcfg, name="dxcfg", daemon=True).start()
        self.refresh_tray()
        self._flash(tr("flash.language"), "")

    def toggle_top_view(self):
        try:
            cfg = cfgmod.load()
            cfgmod.set_top_view(cfg, not cfgmod.top_view(cfg))
            cfgmod.save(cfg)
            self.cfg = cfg
            self._apply_cfg()
            log.info("Draufsicht-Modus: %s", cfgmod.top_view(cfg))
        except Exception as e:
            log.error("Umschalten fehlgeschlagen: %s", e)
            winutil.message_box(tr("msg.toggle_failed", e=e), error=True)

    def _on_buttons(self, mask):
        pressed = mask & ~self._last_mask
        self._last_mask = mask
        out = cfgmod.map_buttons(mask, self.button_table)
        log.debug("Tasten SP1=%06x -> Pro=%08x", mask, out)
        self.server.push_report(buttons_report(out))
        for bit, (name, action) in self.local_table.items():
            if pressed >> bit & 1:
                try:
                    self._local_action(name, action)
                except Exception:
                    log.exception("Aktion %s fehlgeschlagen", action)

    def _local_action(self, sp1_name, action):
        if action == "local:dominant":
            self.dominant = not self.dominant
            state = "on" if self.dominant else "off"
            self._flash(tr("flash.dominant_" + state), tr("flash.dominant_%s_line" % state))
        elif action in ("local:speed+", "local:speed-"):
            steps = self.cfg["speed_steps"]
            step = 1 if action.endswith("+") else -1
            self.speed_index = max(0, min(len(steps) - 1, self.speed_index + step))
            self._flash(tr("flash.speed", p=steps[self.speed_index]),
                        tr("flash.speed_line", i=self.speed_index + 1, n=len(steps)))
        elif action == "shortcut":
            sc = cfgmod.shortcut_for(self.cfg, self.current_exe, sp1_name)
            if sc is None:
                self._flash(tr("flash.key", k=sp1_name), tr("flash.no_shortcut"))
                return
            log.info("Tastenkürzel %s -> %s (%s)", sp1_name, sc[0], self.current_exe)
            keys.send(sc[0])
        self.refresh_tray()

    def _flash(self, title, line):
        """Kurze Statusmeldung auf dem Display (1,5 s), danach wieder die Belegung."""
        log.info("%s - %s", title, line)
        self._overlay = (lcd.render_status(title, line, ""), time.time() + 1.5)
        self.update_display()
        if self._overlay_timer is not None:
            self._overlay_timer.cancel()
        self._overlay_timer = threading.Timer(1.6, self.update_display)
        self._overlay_timer.daemon = True
        self._overlay_timer.start()

    def _on_led(self, on):
        if self.cfg.get("led_follow_driver", True):
            self.sp.set_led(on)

    # ---------------- Zustände
    def _on_device(self, connected):
        self.refresh_tray()
        if connected:
            self.update_display()

    def _on_attached(self):
        self.host_state = "host.connected"
        self.refresh_tray()
        self.update_display()

    def _on_detached(self, expected):
        self.host_state = "host.disconnected"
        self.sp.set_led(False)
        self.refresh_tray()
        self.update_display()
        if not self.quitting and not expected:
            log.info("Host-Verbindung verloren - verbinde neu")
            self._attach_now.set()

    # ---------------- usbip attach
    def _attach_loop(self):
        u = self.cfg["usbip"]
        if not u.get("auto_attach", True) or self.args.no_attach:
            self.host_state = "host.manual"
            self.refresh_tray()
            self.update_display()
            return
        delay = 0.5
        while not self.quitting:
            self._attach_now.wait(delay)
            self._attach_now.clear()
            if self.quitting:
                break
            if self.server.attached:
                delay = 2.0
                continue
            exe = usbip_client.find_usbip(u.get("exe", ""))
            if not exe:
                self.host_state = "host.no_usbip"
                self.refresh_tray()
                self.update_display()
                delay = 30.0
                continue
            self.host_state = "host.connecting"
            self.refresh_tray()
            ok, port, msg = usbip_client.attach(exe, "127.0.0.1" if u["host"] == "0.0.0.0" else u["host"], u["busid"])
            if ok:
                self.usbip_port = port
                t0 = time.time()
                while not self.server.attached and time.time() - t0 < 5:
                    time.sleep(0.1)
                delay = 2.0
            else:
                self.host_state = "host.attach_failed"
                log.warning("Attach fehlgeschlagen: %s", msg)
                self.refresh_tray()
                self.update_display()
                delay = 10.0

    # ---------------- Display
    def update_display(self):
        if not self.cfg["lcd"]["enabled"]:
            return
        with self._display_lock:
            if self._overlay is not None and time.time() < self._overlay[1]:
                self.sp.show(self._overlay[0])
                return
            self._overlay = None
            if not self.server.attached:
                img = lcd.render_status("SpaceMouse Pro (Emu)", tr("lcd.host", state=tr(self.host_state)),
                                        "SpacePilot Tray " + __version__)
            elif self.cfg["lcd"]["show_labels"]:
                title, labels = self.labels_for(self.current_exe or "")
                img = lcd.render_labels(title, labels, self.cfg["lcd"]["layout"])
            else:
                img = lcd.render_status("SpaceMouse Pro (Emu)", tr("lcd.active"), "")
            self.sp.show(img)

    # ---------------- Arbeitsbereich
    def bank_for(self, exe):
        """ButtonBank fuer das Programm im Vordergrund: aktueller Arbeitsbereich oder None (= Default)."""
        web = cfgmod.web_bank(self.cfg, exe, self.current_title)
        if web:
            return web
        wb = self.cfg["workbench"]
        if not wb["enabled"] or not self.current_wb or (exe or "") not in [a.lower() for a in wb["apps"]]:
            return None
        if time.time() - self._wb_time > wb["ttl"]:
            return None                    # FreeCAD meldet sich nicht mehr (beendet?)
        return self.current_wb

    def on_workbench(self, name):
        """Meldung vom FreeCAD-Modul: Arbeitsbereich ist jetzt `name`."""
        # auch nach Ablauf der TTL neu zeichnen (z. B. FreeCAD neu gestartet, gleiche Workbench)
        expired = time.time() - self._wb_time > self.cfg["workbench"]["ttl"]
        changed = name != self.current_wb or expired
        self.current_wb = name
        self._wb_time = time.time()
        if changed:
            log.info("FreeCAD-Arbeitsbereich: %s", name)
            if self.server.attached and self.cfg["lcd"]["show_labels"]:
                self.update_display()

    def _start_workbench_listener(self):
        wb = self.cfg["workbench"]
        if not wb["enabled"] or self.wb_listener is not None:
            return
        listener = workbench.WorkbenchListener(wb["host"], wb["port"], self.on_workbench)
        if listener.start():
            self.wb_listener = listener

    def _wb_expiry_loop(self):
        """Nach Ablauf der TTL das Display auf die Standardbelegung zuruecksetzen."""
        shown = None
        while not self.quitting:
            cur = self.bank_for((self.current_exe or "").lower())
            if cur != shown:
                if shown is not None and cur is None and self.server.attached:
                    self.update_display()
                shown = cur
            time.sleep(1.0)

    def labels_for(self, exe):
        """(Kopfzeile, [6 Beschriftungen]) für die SP1-Tasten 1-6.

        Reihenfolge: eigener Text in labels > Tastenkürzel/eigene Aktion > Belegung aus 3DxWare.
        """
        dx_name, dx_labels = None, {}
        bank = self.bank_for(exe)
        if self.dx is not None and self.cfg["lcd"].get("import_3dxware", True):
            try:
                if bank:
                    dx_name, dx_labels = self.dx.resolve(exe or None, bank=bank)
                else:
                    dx_name, dx_labels = self.dx.resolve(exe or None)
            except Exception:
                log.exception("3DxWare-Belegung nicht lesbar")
        own = self.cfg["labels"].get(exe) or self.cfg["labels"].get("default") or []
        own = (list(own) + [""] * 6)[:6]
        labels = []
        for i in range(6):
            sp1 = str(i + 1)
            target = self.cfg["button_map"].get(sp1, "")
            if own[i]:
                labels.append(own[i])
            elif target == "shortcut":
                sc = cfgmod.shortcut_for(self.cfg, exe, sp1)
                labels.append(sc[1] if sc else "")
            elif target in cfgmod.LOCAL_ACTIONS:
                labels.append(tr("action." + target))
            else:
                labels.append(dx_labels.get(cfgmod.PRO_TO_V3DK.get(target, ""), ""))
        title = (self.cfg["app_names"].get(exe) or dx_name
                 or (exe[:-4] if exe.endswith(".exe") else exe) or "SpacePilot")
        if bank and self.cfg["workbench"].get("show_in_title", True):
            title = "%s - %s" % (title, workbench.short_name(bank))
        return title, labels

    def _load_dxcfg(self):
        if not self.cfg["lcd"].get("import_3dxware", True):
            return
        try:
            from .dxcfg import DxConfig
            dx = DxConfig(locale=i18n.locale_name())
            if dx.available:
                self.dx = dx
                self.update_display()
            else:
                log.info("3DxWare-Konfiguration nicht gefunden (%s)", dx.install_dir)
        except Exception:
            log.exception("3DxWare-Konfiguration konnte nicht geladen werden")

    def _foreground_loop(self):
        from .urlprobe import UrlProbe
        self.url_probe = UrlProbe()
        own = os.path.basename(sys.executable).lower()
        while not self.quitting:
            exe, title, hwnd = winutil.foreground_window()
            if exe and exe != own:
                url = None
                if self.cfg["web_apps"].get("read_url", True) and cfgmod.is_browser(self.cfg, exe):
                    url = lambda: self.url_probe.url(hwnd, title)   # noqa: E731
                exe = cfgmod.detect_app(self.cfg, exe, title, url)
            if exe and exe != own:
                old_bank = cfgmod.web_bank(self.cfg, self.current_exe, self.current_title)
                new_bank = cfgmod.web_bank(self.cfg, exe, title)
                changed = exe != self.current_exe or new_bank != old_bank
                self.current_title = title
                if changed:
                    self.current_exe = exe
                    log.debug("Aktives Programm: %s, Bank %s (Fenster: %s)", exe, new_bank or "Default", title)
                    if self.server.attached:
                        self.update_display()
            time.sleep(0.5)

    # ---------------- Tray
    def status_text(self):
        dev = tr("dev.connected") if self.sp.connected else tr("dev.missing")
        extra = " | %d %%" % round(self.speed * 100)
        if self.dominant:
            extra += " | " + tr("status.dominant")
        return "SpacePilot: %s | Host: %s%s" % (dev, tr(self.host_state), extra)

    def refresh_tray(self):
        if self.icon is None:
            return
        from . import tray
        self.icon.icon = tray.make_icon(self.sp.connected, self.server.attached)
        self.icon.title = ("SpacePilot Tray - " + self.status_text())[:127]
        try:
            self.icon.update_menu()
        except Exception:
            pass

    def _notify(self, msg):
        if self.icon is not None:
            try:
                self.icon.notify(msg, "SpacePilot Tray")
            except Exception:
                pass

    def reconnect(self):
        log.info("Neu verbinden angefordert")
        if self.server.attached:
            usbip_client.detach(usbip_client.find_usbip(self.cfg["usbip"].get("exe", "")), self.usbip_port)
        self._attach_now.set()

    # ---------------- Start / Stop
    def start(self):
        try:
            self.server.start()
        except OSError as e:
            winutil.message_box(tr("msg.port_busy", port=self.cfg["usbip"]["port"], e=e), error=True)
            raise SystemExit(1)
        self.sp.start()
        self.update_display()
        self._start_workbench_listener()
        for name, fn in (("attach", self._attach_loop), ("foreground", self._foreground_loop),
                         ("dxcfg", self._load_dxcfg), ("wb-expiry", self._wb_expiry_loop)):
            threading.Thread(target=fn, name=name, daemon=True).start()
        log.info("SpacePilot Tray %s gestartet", __version__)

    def quit(self):
        """Aufräumen in einem eigenen Thread, damit das Tray-Menü nicht blockiert."""
        if self.quitting:
            return
        self.quitting = True
        threading.Thread(target=self._shutdown, name="shutdown", daemon=True).start()

    def _shutdown(self):
        log.info("Beende ...")
        # Notbremse: falls irgendetwas hängen bleibt, Prozess nach 10 s hart beenden
        t = threading.Timer(10.0, _hard_exit, args=(2,))
        t.daemon = True
        t.start()
        try:
            if self.server.attached and not self.args.no_attach:
                exe = usbip_client.find_usbip(self.cfg["usbip"].get("exe", ""))
                if self.usbip_port is not None:
                    usbip_client.detach(exe, self.usbip_port)
                else:
                    log.info("usbip-Port unbekannt - Gerät bleibt bis zum Neustart angehängt")
            if self.wb_listener is not None:
                self.wb_listener.stop()
            self.server.stop()
            if self.cfg["lcd"]["enabled"]:
                self.sp.show_now(lcd.render_status("SpacePilot SP1", tr("lcd.stopped"), ""), timeout=4.0)
            self.sp.set_led(False)
            self.sp.stop(timeout=1.0)
        except Exception:
            log.exception("Fehler beim Beenden")
        finally:
            t.cancel()
            log.info("Beendet.")
            self._done.set()
            if self.icon is not None:
                try:
                    self.icon.stop()
                except Exception:
                    log.exception("icon.stop")


def _hard_exit(code=0):
    """Prozess sofort beenden (Hintergrund-Threads in Windows-Aufrufen halten ihn sonst am Leben)."""
    try:
        logging.shutdown()
    finally:
        os._exit(code)


def main(argv=None):
    p = argparse.ArgumentParser(prog="SpacePilotTray")
    p.add_argument("--fake", action="store_true", help="ohne SpacePilot, Testbewegungen erzeugen")
    p.add_argument("--no-tray", action="store_true", help="ohne Tray-Symbol laufen (Strg+C beendet)")
    p.add_argument("--no-attach", action="store_true", help="usbip attach nicht automatisch ausführen")
    p.add_argument("--verbose", action="store_true", help="ausführliches Protokoll")
    p.add_argument("--lcd-bench", action="store_true",
                   help="Display-Übertragung messen (Tray vorher beenden), Ergebnis in log.txt")
    args = p.parse_args(argv)
    setup_logging(args.verbose)

    if args.lcd_bench:
        from . import lcd_bench
        return lcd_bench.run()

    if not winutil.acquire_single_instance():
        i18n.set_language("auto")
        winutil.message_box(tr("msg.already_running"))
        return 0
    try:
        app = App(args)
    except cfgmod.ConfigError as e:
        i18n.set_language("auto")
        winutil.message_box(tr("msg.cfg_error_file", e=e, path=cfgmod.config_path()), error=True)
        return 1
    app.start()

    if args.no_tray:
        try:
            while not app._done.is_set():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        app.quit()
        app._done.wait(15)
        return 0

    from . import tray
    app.icon = tray.build_icon(app)
    app.icon.run(setup=lambda icon: (setattr(icon, "visible", True), app.refresh_tray()))
    # Tray-Schleife ist beendet: auf das Aufräumen warten, dann Prozess sicher beenden
    app.quit()
    app._done.wait(15)
    _hard_exit(0)


if __name__ == "__main__":
    sys.exit(main())
