"""Tests fuer die Arbeitsbereichsmeldung (FreeCAD -> UDP -> Tray -> ButtonBank -> Display)."""
import json
import socket
import time

import pytest

from spacepilot_tray import app as appmod, config as c, dxcfg, workbench
from test_app import _app
from test_dxcfg import write


# ---------------------------------------------------------------- Nachrichtenformat
def test_parse_message_accepts_valid_names():
    assert workbench.parse_message(b"workbench:SketcherWorkbench") == "SketcherWorkbench"
    assert workbench.parse_message(b"  workbench: PartDesignWorkbench \r\n") == "PartDesignWorkbench"
    assert workbench.parse_message(bytearray(b"workbench:A2plusWorkbench")) == "A2plusWorkbench"


@pytest.mark.parametrize("data", [
    b"", b"SketcherWorkbench", b"wb:SketcherWorkbench", b"workbench:", b"workbench:1Workbench",
    b"workbench:Sketcher Workbench", b"workbench:../etc/passwd", b"workbench:" + b"A" * 65,
    b"\xff\xfe\x00workbench:X", b"workbench:Sketcher\x00",
])
def test_parse_message_rejects_garbage(data):
    assert workbench.parse_message(data) is None


def test_short_name():
    assert workbench.short_name("SketcherWorkbench") == "Sketcher"
    assert workbench.short_name("Workbench") == "Workbench"
    assert workbench.short_name("Foo") == "Foo"
    assert workbench.short_name(None) == ""


# ---------------------------------------------------------------- Listener
def _send(port, data):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.sendto(data, ("127.0.0.1", port))


def _wait(cond, timeout=2.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_listener_delivers_valid_and_ignores_invalid():
    got = []
    ln = workbench.WorkbenchListener("127.0.0.1", 0, got.append)
    assert ln.start() and ln.port > 0
    try:
        _send(ln.port, b"muell")
        _send(ln.port, b"workbench:DraftWorkbench")
        assert _wait(lambda: got == ["DraftWorkbench"])
    finally:
        ln.stop()


def test_listener_port_busy_is_not_fatal():
    first = workbench.WorkbenchListener("127.0.0.1", 0, lambda n: None)
    assert first.start()
    try:
        second = workbench.WorkbenchListener("127.0.0.1", first.port, lambda n: None)
        assert second.start() is False
    finally:
        first.stop()


# ---------------------------------------------------------------- ButtonBank aus der 3DxWare-Konfiguration
def _profile(banks):
    """Navlib-Profil mit einer ButtonBank je Eintrag {bank_id: [(taste, aktion)]}."""
    bb = "".join("<ButtonBank><ID>%s</ID>%s</ButtonBank>" % (
        bid, "".join("<Button><Input><ActionID>%s</ActionID></Input><Output><ActionID>%s</ActionID></Output></Button>"
                     % b for b in btns)) for bid, btns in banks.items())
    return ('<?xml version="1.0" encoding="UTF-8"?><AppCfg><CfgProperties><ID>ID_Fc_Navlib</ID><Name>FreeCAD</Name>'
            '<InheritsFromID>ID_Default_Cfg</InheritsFromID></CfgProperties>'
            '<AppInfo><Signature><Name>FreeCAD</Name><ExecutableName>freecad\\.exe</ExecutableName></Signature></AppInfo>'
            '<ButtonActions>'
            '<ButtonAction><ID>AppCommand_File|Std_New</ID><Name>New</Name></ButtonAction>'
            '<ButtonAction><ID>AppCommand_Sketcher|Sketcher_LeaveSketch</ID><Name>Leave sketch</Name></ButtonAction>'
            '<ButtonAction><ID>AppCommand_PartDesign|PartDesign_Body</ID><Name>Create body</Name></ButtonAction>'
            '</ButtonActions><Menus></Menus>'
            '<Devices><Device><ID>ID_Standard_3D_Mouse</ID>%s</Device></Devices></AppCfg>') % bb


def _dx(tmp_path):
    inst, user = str(tmp_path / "inst"), str(tmp_path / "user")
    write(inst, "Default.xml", '<?xml version="1.0"?><AppCfg><CfgProperties><ID>ID_Default_Cfg</ID><Name>D</Name>'
          '<InheritsFromID>ID_Default_Cfg</InheritsFromID></CfgProperties><Devices/></AppCfg>')
    write(inst, "FreeCAD_Navlib.xml", _profile({
        "Default": [("V3DK_1", "AppCommand_File|Std_New")],
        "SketcherWorkbench": [("V3DK_4", "AppCommand_Sketcher|Sketcher_LeaveSketch")],
        "PartDesignWorkbench": [("V3DK_4", "AppCommand_PartDesign|PartDesign_Body")],
    }))
    write(inst, "en-US.xml", "<LocalizationTables><StringTable/></LocalizationTables>")
    import os
    os.makedirs(user, exist_ok=True)
    return dxcfg.DxConfig(inst, user, "en-US")


def test_resolve_uses_workbench_bank(tmp_path):
    d = _dx(tmp_path)
    assert d.labels_1_to_6("freecad.exe")[1] == ["New", "", "", "", "", ""]
    # die Workbench-Bank liegt über der Default-Bank: Taste 1 behält "New"
    assert d.labels_1_to_6("freecad.exe", "SketcherWorkbench")[1] == ["New", "", "", "Leave sketch", "", ""]
    assert d.labels_1_to_6("freecad.exe", "PartDesignWorkbench")[1] == ["New", "", "", "Create body", "", ""]


def test_resolve_unknown_bank_falls_back_to_default(tmp_path):
    d = _dx(tmp_path)
    assert d.labels_1_to_6("freecad.exe", "GanzNeuerWorkbench")[1] == d.labels_1_to_6("freecad.exe")[1]


# ---------------------------------------------------------------- App
class _Dx:
    def __init__(self):
        self.calls = []

    def resolve(self, exe, bank="Default"):
        self.calls.append((exe, bank))
        return "FreeCAD", {"V3DK_1": "Dim" if bank == "SketcherWorkbench" else "New"}


def test_bank_for_respects_app_and_ttl(tmp_path, monkeypatch):
    a = _app(tmp_path, monkeypatch)
    assert a.bank_for("freecad.exe") is None                 # noch nichts gemeldet
    a.on_workbench("SketcherWorkbench")
    assert a.bank_for("freecad.exe") == "SketcherWorkbench"
    assert a.bank_for("notepad.exe") is None                 # gilt nur fuer freecad.exe
    a._wb_time -= a.cfg["workbench"]["ttl"] + 1              # Lebenszeichen bleibt aus
    assert a.bank_for("freecad.exe") is None


def test_labels_follow_workbench_and_title(tmp_path, monkeypatch):
    a = _app(tmp_path, monkeypatch)
    a.dx = _Dx()
    title, labels = a.labels_for("freecad.exe")
    assert (title, labels[0]) == ("FreeCAD", "New")
    a.on_workbench("SketcherWorkbench")
    title, labels = a.labels_for("freecad.exe")
    assert (title, labels[0]) == ("FreeCAD - Sketcher", "Dim")
    assert a.dx.calls[-1] == ("freecad.exe", "SketcherWorkbench")
    assert a.labels_for("notepad.exe")[0] != "FreeCAD - Sketcher"
    a.cfg["workbench"]["show_in_title"] = False
    assert a.labels_for("freecad.exe")[0] == "FreeCAD"


def test_disabled_workbench_feature_keeps_default_bank(tmp_path, monkeypatch):
    a = _app(tmp_path, monkeypatch)
    a.cfg["workbench"]["enabled"] = False
    a.on_workbench("SketcherWorkbench")
    assert a.bank_for("freecad.exe") is None


def test_app_receives_workbench_via_udp(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    d = tmp_path / c.APP_NAME
    d.mkdir()
    (d / "config.json").write_text(json.dumps({"usbip": {"port": 0}, "workbench": {"port": 0}}), encoding="utf-8")
    a = appmod.App(appmod.argparse.Namespace(fake=True, no_tray=True, no_attach=True, verbose=False))
    a.sp.show = lambda img: None
    a.start()
    try:
        assert a.wb_listener is not None
        _send(a.wb_listener.port, b"workbench:TechDrawWorkbench")
        assert _wait(lambda: a.current_wb == "TechDrawWorkbench")
    finally:
        a.quit()
        a._done.wait(15)


def test_config_validation_of_workbench_section():
    cfg = c._merge(c.DEFAULTS, {"workbench": {"port": 70000}})
    with pytest.raises(c.ConfigError):
        c.validate(cfg)
    cfg = c._merge(c.DEFAULTS, {"workbench": {"ttl": 0}})
    with pytest.raises(c.ConfigError):
        c.validate(cfg)
    c.validate(c._merge(c.DEFAULTS, {}))


# ---------------------------------------------------------------- Nachbesserungen (Review)
from test_dxcfg import cfg_xml  # noqa: E402

def test_bank_keeps_default_buttons_it_does_not_define(tmp_path):
    inst, user = str(tmp_path / "i"), str(tmp_path / "u")
    # Basis definiert Roll und Taste 1-3 im Default-Bank, App definiert eine Workbench-Bank nur für Taste 4
    write(inst, "Base.xml", cfg_xml("ID_Default_Cfg", "ID_Default_Cfg",
          actions=[("V3DCMD_VIEW_ROLLCW", "Roll"), ("Macro_New", "New")],
          buttons=[("V3DK_ROLL_CW", "V3DCMD_VIEW_ROLLCW"), ("V3DK_1", "Macro_New")]))
    s = cfg_xml("ID_Fc", "ID_Default_Cfg", name="FreeCAD", exe=r"freecad\.exe", actions=[("Cmd_Leave", "Leave")])
    s = s.replace("<ButtonBank><ID>Other</ID>", "<ButtonBank><ID>SketcherWorkbench</ID><Button><Input><ActionID>V3DK_4</ActionID></Input><Output><ActionID>Cmd_Leave</ActionID></Output></Button></ButtonBank><ButtonBank><ID>Other</ID>")
    write(inst, "Fc.xml", s)
    d = dxcfg.DxConfig(inst, user, "en-US")
    _, lab = d.resolve("freecad.exe", bank="SketcherWorkbench")
    assert lab.get("V3DK_ROLL_CW") == "Roll", "Roll (Taste 5) fehlt in der Workbench-Bank"
    assert lab.get("V3DK_1") == "New", "Taste 1 ohne eigene Belegung in der Bank sollte die Default-Belegung zeigen"

def test_same_workbench_after_ttl_redraws_display(tmp_path, monkeypatch):
    a = _app(tmp_path, monkeypatch)
    calls = []
    a.update_display = lambda: calls.append(1)
    a.server.attached = True
    a.current_exe = "freecad.exe"
    a.on_workbench("SketcherWorkbench")
    assert a.bank_for("freecad.exe") == "SketcherWorkbench"
    a._wb_time -= 100                       # FreeCAD war > TTL still (z. B. beendet)
    assert a.bank_for("freecad.exe") is None
    n = len(calls)
    a.on_workbench("SketcherWorkbench")     # FreeCAD neu gestartet, gleiche Workbench
    assert a.bank_for("freecad.exe") == "SketcherWorkbench"
    assert len(calls) > n, "Display wird nach Ablauf der TTL nicht wieder auf die Workbench umgestellt"
