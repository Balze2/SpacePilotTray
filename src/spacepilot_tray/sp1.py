"""SpacePilot SP1 (046d:c625): Lesen, LED-Ring, Display - mit automatischem Wiederverbinden."""
import logging
import struct
import threading
import time

from . import lcd

log = logging.getLogger(__name__)

SP1_VID, SP1_PID = 0x046D, 0xC625
REP_TRANS, REP_ROT, REP_BUTTONS, REP_LED = 1, 2, 3, 4
BUTTON_MASK = 0x1FFFFF          # 21 Tasten; restliche Bytes im Report sind Füllmüll


class SpacePilot:
    """Verwaltet die SP1 in eigenen Threads.

    Callbacks: on_axes(report_id, (a, b, c)), on_buttons(mask), on_connected(bool)
    """

    def __init__(self, on_axes, on_buttons, on_connected, backend=None):
        self.on_axes, self.on_buttons, self.on_connected = on_axes, on_buttons, on_connected
        self.backend = backend            # Modul mit enumerate_devices/HidDevice (Standard: hid_win)
        self.dev = None
        self.connected = False
        self._stop = threading.Event()
        self._io = threading.Lock()        # serialisiert Feature/Output-Zugriffe
        self._led = False
        self._lcd_target = None            # gewünschtes Bild (Bank-Bytes)
        self._lcd_shown = None             # zuletzt übertragenes Bild (None = unbekannt)
        self._lcd_event = threading.Event()
        self._threads = []
        self._gen = 0                      # zählt Verbindungen (erkennt Wechsel während LCD-Transfer)
        self.lcd_packed = True             # gepackte Display-Reports (0x0E) verwenden
        self.lcd_pipeline = 1              # >1: so viele Display-Reports gleichzeitig an Windows übergeben

    # ---------------- öffentlich
    def start(self):
        if self.backend is None:
            from . import hid_win
            self.backend = hid_win
        for name, fn in (("sp1-reader", self._reader), ("sp1-lcd", self._lcd_writer)):
            t = threading.Thread(target=fn, name=name, daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self, timeout=3.0):
        self._stop.set()
        self._lcd_event.set()
        for t in self._threads:
            t.join(timeout)

    def set_led(self, on):
        self._led = bool(on)
        self._write(lambda d: d.set_output(bytes([REP_LED, 1 if on else 0])))

    def show(self, img):
        """PIL-Bild (240x64) anzeigen; überträgt nur Änderungen."""
        self._lcd_target = lcd.image_to_banks(img)
        self._lcd_event.set()

    def show_now(self, img, timeout=5.0):
        """Wie show(), wartet aber, bis das Bild übertragen ist (z. B. beim Beenden)."""
        self.show(img)
        t0 = time.time()
        while time.time() - t0 < timeout and self.connected and self._lcd_shown != self._lcd_target:
            time.sleep(0.05)

    # ---------------- intern
    def _write(self, fn):
        with self._io:
            dev = self.dev
            if dev is None:
                return False
            try:
                fn(dev)
                return True
            except IOError as e:
                log.debug("Schreibzugriff fehlgeschlagen: %s", e)
                return False

    def _find(self):
        devs = self.backend.enumerate_devices(vid=SP1_VID, pid=SP1_PID, usage_page=0x01, usage=0x08)
        return devs[0] if devs else None

    def _set_connected(self, state):
        if state != self.connected:
            self.connected = state
            log.info("SpacePilot %s", "verbunden" if state else "getrennt")
            try:
                self.on_connected(state)
            except Exception:
                log.exception("on_connected")

    def _reader(self):
        while not self._stop.is_set():
            try:
                info = self._find()
            except Exception:
                log.exception("Gerätesuche fehlgeschlagen")
                info = None
            if info is None:
                self._set_connected(False)
                self._stop.wait(2.0)
                continue
            try:
                dev = self.backend.HidDevice(info)
            except IOError as e:
                log.warning("SpacePilot gefunden, aber nicht zu öffnen: %s", e)
                self._stop.wait(2.0)
                continue
            with self._io:
                self.dev = dev
                self._gen += 1
                self._lcd_shown = None          # Displayinhalt unbekannt -> komplett neu
            self._set_connected(True)
            self._write(lambda d: d.set_output(bytes([REP_LED, 1 if self._led else 0])))
            self._lcd_event.set()
            try:
                while not self._stop.is_set():
                    rep = dev.read(200)
                    if rep:
                        self._dispatch(rep)
            except IOError as e:
                log.info("SpacePilot-Lesefehler: %s", e)
            finally:
                with self._io:
                    self.dev = None
                    try:
                        dev.close()
                    except Exception:
                        pass
                self._set_connected(False)
            self._stop.wait(1.0)

    def _dispatch(self, rep):
        rid = rep[0]
        try:
            if rid in (REP_TRANS, REP_ROT) and len(rep) >= 7:
                self.on_axes(rid, struct.unpack_from("<3h", rep, 1))
            elif rid == REP_BUTTONS and len(rep) >= 4:
                self.on_buttons(int.from_bytes(rep[1:4], "little") & BUTTON_MASK)
        except Exception:
            log.exception("Fehler bei der Verarbeitung eines Reports")

    def _lcd_writer(self):
        while not self._stop.is_set():
            self._lcd_event.wait(1.0)
            self._lcd_event.clear()
            target = self._lcd_target
            if target is None or self.dev is None or target == self._lcd_shown:
                continue
            self._transfer(target)
            if self._lcd_target is not target:
                self._lcd_event.set()        # inzwischen kam ein neueres Bild

    def _transfer(self, target):
        """Bild übertragen. Kommt währenddessen ein neueres, wird abgebrochen - der bis dahin
        geschriebene Stand ist über das Display-Modell bekannt, der nächste Diff setzt dort an."""
        gen = self._gen
        shown = self._lcd_shown
        reports = lcd.encode_updates(shown, target, packed=self.lcd_packed)
        model = None
        if shown is not None:
            model = lcd.LcdModel()
            model.mem[:] = shown
        t0 = time.time()
        batch = max(1, int(self.lcd_pipeline))
        sent = 0
        ok = True
        while sent < len(reports):
            chunk = reports[sent:sent + batch]
            if batch > 1:
                ok = self._write(lambda d, c=chunk: d.set_features_pipelined(c, batch))
            else:
                ok = self._write(lambda d, r=chunk[0]: d.set_feature(r))
            if not ok:
                break
            if model is not None:
                for r in chunk:
                    model.apply(r)
            sent += len(chunk)
            if model is not None and self._lcd_target is not target:
                break                        # veraltet: mit dem neuen Bild weitermachen
        if not ok or gen != self._gen:
            self._lcd_shown = None           # Stand unbekannt -> beim nächsten Mal komplett
        elif sent == len(reports):
            self._lcd_shown = target
        else:
            self._lcd_shown = bytes(model.mem)
        log.debug("LCD: %d/%d Reports in %.0f ms (gepackt=%s, Pipeline=%d)", sent, len(reports),
                  (time.time() - t0) * 1000, self.lcd_packed, batch)


class FakeSpacePilot(SpacePilot):
    """Ohne Hardware: erzeugt periodische Testbewegungen (für Tests und --fake)."""

    def start(self):
        t = threading.Thread(target=self._fake, name="sp1-fake", daemon=True)
        t.start()
        self._threads.append(t)

    def set_led(self, on):
        self._led = bool(on)
        log.info("LED %s (fake)", "an" if on else "aus")

    def show(self, img):
        self._lcd_target = lcd.image_to_banks(img)
        self._lcd_shown = self._lcd_target

    def _fake(self):
        self._set_connected(True)
        t = 0
        while not self._stop.wait(0.02):
            t += 1
            v = 300 if (t // 50) % 2 else -300
            self.on_axes(REP_TRANS, (v, 0, 0))
            self.on_axes(REP_ROT, (0, 0, v // 2))
