"""Display-Übertragung der SP1 mit einem nachgebildeten Gerät (ohne Hardware)."""
import threading
import time

from spacepilot_tray import lcd
from spacepilot_tray.hid_win import DeviceInfo
from spacepilot_tray.sp1 import SpacePilot


class FakeDev:
    """Nimmt Feature-Reports an wie die SP1, langsam (simuliert ~8 ms je Report)."""
    def __init__(self, info, delay=0.002):
        self.info, self.model, self.delay = info, lcd.LcdModel(), delay
        self.count = 0
        self.lock = threading.Lock()

    def read(self, timeout_ms=200):
        time.sleep(timeout_ms / 1000.0)
        return None

    def set_feature(self, r):
        time.sleep(self.delay)
        with self.lock:
            self.model.apply(r)
            self.count += 1

    def set_features_pipelined(self, reports, depth=8):
        for r in reports:
            self.set_feature(r)

    def set_output(self, data):
        pass

    def close(self):
        pass


class Backend:
    def __init__(self):
        self.dev = None

    def enumerate_devices(self, **kw):
        return [DeviceInfo("fake", 0x046D, 0xC625, 0x405, "SpacePilot", "3Dconnexion", 1, 8, 7, 2, 8)]

    def HidDevice(self, info):
        self.dev = FakeDev(info)
        return self.dev


def _wait(cond, timeout=10):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cond():
            return True
        time.sleep(0.01)
    return False


def _sp(pipeline=1):
    be = Backend()
    sp = SpacePilot(lambda *a: None, lambda *a: None, lambda *a: None, backend=be)
    sp.lcd_pipeline = pipeline
    sp.start()
    assert _wait(lambda: be.dev is not None and sp.connected)
    return sp, be


def test_display_reaches_target_and_tracks_state():
    sp, be = _sp()
    try:
        a = lcd.render_labels("FreeCAD", ["New", "Open", "Save", "Prefs", "Roll", "Undo"])
        sp.show(a)
        assert _wait(lambda: sp._lcd_shown == lcd.image_to_banks(a))
        assert bytes(be.dev.model.mem) == lcd.image_to_banks(a)
    finally:
        sp.stop()


def test_fast_switching_skips_obsolete_frames():
    sp, be = _sp()
    try:
        frames = [lcd.render_labels("FreeCAD - WB%d" % i, ["Befehl %d-%d" % (i, k) for k in range(6)])
                  for i in range(6)]
        sp.show(frames[0])
        assert _wait(lambda: sp._lcd_shown == lcd.image_to_banks(frames[0]))
        n0 = be.dev.count
        for f in frames[1:]:              # schnell hintereinander umschalten
            sp.show(f)
            time.sleep(0.02)
        last = lcd.image_to_banks(frames[-1])
        assert _wait(lambda: sp._lcd_shown == last)
        assert bytes(be.dev.model.mem) == last
        full_each = sum(len(lcd.encode_updates(lcd.image_to_banks(frames[i]), lcd.image_to_banks(frames[i + 1])))
                        for i in range(len(frames) - 1))
        assert be.dev.count - n0 < full_each   # Zwischenbilder wurden nicht komplett übertragen
    finally:
        sp.stop()


def test_pipeline_mode_reaches_target():
    sp, be = _sp(pipeline=8)
    try:
        a = lcd.render_status("Test", "Pipeline", "8")
        sp.show(a)
        assert _wait(lambda: sp._lcd_shown == lcd.image_to_banks(a))
        assert bytes(be.dev.model.mem) == lcd.image_to_banks(a)
    finally:
        sp.stop()
