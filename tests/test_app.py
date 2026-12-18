import json
import struct
import time

from spacepilot_tray import app as appmod, config as c, usbip_device as u
from test_usbip import Client


def test_app_fake_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    cfgdir = tmp_path / c.APP_NAME
    cfgdir.mkdir()
    (cfgdir / "config.json").write_text(json.dumps({
        "usbip": {"port": 0},
        "axis_sign": [-1, 1, 1, 1, 1, 1],
        "labels": {"default": ["A", "B", "C", "D", "E", "F"]},
    }), encoding="utf-8")
    args = appmod.argparse.Namespace(fake=True, no_tray=True, no_attach=True, verbose=False)
    a = appmod.App(args)
    a.start()
    try:
        cl = Client(a.server.port)
        assert cl.import_dev() == 0
        cl.submit(0, 0, struct.pack("<BBHHH", 0, 9, 1, 0, 0))
        assert cl.ret()[2] == 0
        time.sleep(0.1)
        assert a.server.attached and a.host_state == "host.connected"
        # Achsen: Fake erzeugt x=+/-300; Vorzeichen x ist umgedreht
        cl.submit(1, 1, length=64)
        d = cl.ret()[3]
        rid, x, y, z = struct.unpack("<B3h", d)
        assert rid in (1, 2)
        # Tasten: Panel (SP1-Bit 15) -> Menu (Pro-Bit 0)
        a._on_buttons(1 << 15)
        got = None
        for _ in range(10):
            cl.submit(1, 1, length=64)
            d = cl.ret()[3]
            if d[0] == 3:
                got = d
                break
        assert got == u.buttons_report(1)
        # Display zeigt Beschriftung
        a.current_exe = "foo.exe"
        a.update_display()
        assert a.sp._lcd_target is not None
    finally:
        a.quit()
    assert a._done.wait(10), "Beenden hat zu lange gedauert"
    assert a.quitting


def test_axis_sign_applied(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    args = appmod.argparse.Namespace(fake=True, no_tray=True, no_attach=True, verbose=False)
    a = appmod.App(args)
    a.axis_sign = [-1, 1, 1, 1, 1, -1]
    sent = []
    a.server.push_report = sent.append
    a._on_axes(1, (100, 200, 300))
    a._on_axes(2, (1, 2, 3))
    assert struct.unpack("<B3h", sent[0]) == (1, -100, 200, 300)
    assert struct.unpack("<B3h", sent[1]) == (2, 1, 2, -3)
    assert len(sent) == 2                       # Identität: je Eingang genau ein Report


def test_top_view_swaps_translation_and_rotation(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    args = appmod.argparse.Namespace(fake=True, no_tray=True, no_attach=True, verbose=False)
    a = appmod.App(args)
    a.toggle_top_view()
    assert c.top_view(c.load())                 # dauerhaft gespeichert
    sent = []
    a.server.push_report = sent.append
    a._on_axes(1, (100, -200, 300))             # SP1: rechts, nach vorn, runterdrücken
    assert struct.unpack("<B3h", sent[-1]) == (1, 100, 300, -200)
    sent.clear()
    a._on_axes(2, (10, 20, 30))                 # SP1: kippen vor, kippen links, drehen im Uhrzeigersinn
    assert struct.unpack("<B3h", sent[-1]) == (2, 10, -30, 20)
    a.toggle_top_view()
    assert not c.top_view(c.load())


def test_tray_icon_builds():
    from spacepilot_tray import tray
    for dev in (False, True):
        for host in (False, True):
            assert tray.make_icon(dev, host).size == (64, 64)


def test_tray_menu_builds(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from spacepilot_tray import tray
    args = appmod.argparse.Namespace(fake=True, no_tray=True, no_attach=True, verbose=False)
    a = appmod.App(args)
    icon = tray.build_icon(a)
    texts = [str(item.text) for item in icon.menu.items]
    assert "Beenden" in texts and "Neu verbinden" in texts
    a.icon = icon
    a.refresh_tray()
    assert "SpacePilot" in icon.title


def test_quit_returns_immediately_and_finishes(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    (tmp_path / c.APP_NAME).mkdir(exist_ok=True)
    (tmp_path / c.APP_NAME / "config.json").write_text(json.dumps({"usbip": {"port": 0}}), encoding="utf-8")
    args = appmod.argparse.Namespace(fake=True, no_tray=True, no_attach=True, verbose=False)
    a = appmod.App(args)
    a.start()

    class FakeIcon:
        stopped = False
        def stop(self):
            FakeIcon.stopped = True
    a.icon = FakeIcon()
    a.refresh_tray = lambda: None
    t0 = time.time()
    a.quit()
    assert time.time() - t0 < 0.5            # Menü-Callback blockiert nicht
    assert a._done.wait(10)
    assert FakeIcon.stopped
    a.quit()                                  # zweimal beenden ist harmlos


def _app(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    a = appmod.App(appmod.argparse.Namespace(fake=True, no_tray=True, no_attach=True, verbose=False))
    a.sp.show = lambda img: None
    return a


def test_speed_and_dominant_buttons(tmp_path, monkeypatch):
    a = _app(tmp_path, monkeypatch)
    sent = []
    a.server.push_report = sent.append
    bit = lambda n: 1 << c.SP1_BUTTONS.index(n)
    assert a.speed == 1.0
    a._on_buttons(bit("+")); a._on_buttons(0)
    assert a.speed == 1.25
    a._on_buttons(bit("-")); a._on_buttons(0); a._on_buttons(bit("-")); a._on_buttons(0)
    assert a.speed == 0.75
    for _ in range(20):                      # nicht unter die kleinste Stufe
        a._on_buttons(bit("-")); a._on_buttons(0)
    assert a.speed == 0.25
    a.speed_index = 3
    # Taste halten löst nur einmal aus
    a._on_buttons(bit("+")); a._on_buttons(bit("+")); a._on_buttons(0)
    assert a.speed == 1.25
    # Dom, Empfindlichkeit und Tastenkürzel gehen nicht an 3DxWare
    assert all(struct.unpack("<BI", r)[1] == 0 for r in sent if r[0] == 3)
    a.speed_index = 3
    a._on_buttons(bit("Dom")); a._on_buttons(0)
    assert a.dominant
    sent.clear()
    a._on_axes(1, (100, -300, 20))
    a._on_axes(2, (50, 10, 0))
    t = struct.unpack("<B3h", sent[-2]); r = struct.unpack("<B3h", sent[-1])
    assert t == (1, 0, -300, 0) and r == (2, 0, 0, 0)
    assert "Dominant" in a.status_text()


def test_shortcut_button_sends_keys(tmp_path, monkeypatch):
    a = _app(tmp_path, monkeypatch)
    a.server.push_report = lambda r: None
    sent = []
    monkeypatch.setattr(appmod.keys, "send", sent.append)
    a.current_exe = "freecad.exe"
    bit = lambda n: 1 << c.SP1_BUTTONS.index(n)
    a._on_buttons(bit("6")); a._on_buttons(0)
    a._on_buttons(bit("L")); a._on_buttons(0)
    a.current_exe = "notepad.exe"
    a._on_buttons(bit("6")); a._on_buttons(0)      # nichts hinterlegt -> nur Hinweis
    assert sent == ["ctrl+z", "6"]


def test_labels_combine_3dxware_and_shortcuts(tmp_path, monkeypatch):
    a = _app(tmp_path, monkeypatch)

    class Dx:
        def resolve(self, exe):
            return "FreeCAD", {"V3DK_1": "New", "V3DK_ROLL_CW": "Roll", "V3DK_5": "Addon"}
    a.dx = Dx()
    title, labels = a.labels_for("freecad.exe")
    assert title == "FreeCAD"
    assert labels == ["New", "", "", "", "Roll", "Rückgängig"]
    a.cfg["button_map"]["2"] = "local:speed+"
    assert a.labels_for("freecad.exe")[1][1] == "Empfindlichkeit +"


def test_lcd_options_reach_device(tmp_path, monkeypatch):
    a = _app(tmp_path, monkeypatch)
    assert a.sp.lcd_packed is True and a.sp.lcd_pipeline == 1
    a.cfg["lcd"]["pipeline"] = 8
    a.cfg["lcd"]["packed"] = False
    a._apply_cfg()
    assert a.sp.lcd_pipeline == 8 and a.sp.lcd_packed is False


def test_bench_module_imports():
    from spacepilot_tray import lcd_bench
    assert callable(lcd_bench.run)


def test_onshape_bank_used_for_labels(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    args = appmod.argparse.Namespace(fake=True, no_tray=True, no_attach=True, verbose=False)
    a = appmod.App(args)
    a.current_exe, a.current_title = "onshape", "Teil | Part Studio 1 - Google Chrome"
    assert a.bank_for("onshape") == "Part Studio"
    title, labels = a.labels_for("onshape")
    assert title == "Onshape - Part Studio" and len(labels) == 6
    a.current_title = "Onshape - Google Chrome"
    assert a.bank_for("onshape") is None
