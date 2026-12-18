import copy
import json

import pytest

from spacepilot_tray import config as c


def test_defaults_created(tmp_path):
    p = tmp_path / "config.json"
    cfg = c.load(str(p))
    assert p.exists()
    assert cfg["axis_sign"] == [1, 1, 1, 1, 1, 1]


def test_merge_keeps_user_values_and_adds_new_keys(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"axis_sign": [1, -1, 1, 1, 1, 1],
                             "labels": {"FreeCAD.exe": ["a", "b", "c", "d", "e", "f"]},
                             "lcd": {"layout": "3x2"}}), encoding="utf-8")
    cfg = c.load(str(p))
    assert cfg["axis_sign"][1] == -1
    assert cfg["labels"]["freecad.exe"][0] == "a"
    assert cfg["labels"]["default"] == [""] * 6
    assert cfg["lcd"]["layout"] == "3x2" and cfg["lcd"]["enabled"] is True


def test_invalid_button_rejected(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"button_map": {"Dom": "Gibtsnicht"}}), encoding="utf-8")
    with pytest.raises(c.ConfigError):
        c.load(str(p))


def test_default_button_mapping():
    table = c.build_button_table(c.DEFAULTS)
    local = c.build_local_table(c.DEFAULTS)
    sp1 = lambda name: 1 << c.SP1_BUTTONS.index(name)
    pro = lambda name: 1 << c.PRO_BUTTONS[name]
    assert c.map_buttons(sp1("1"), table) == pro("1")
    assert c.map_buttons(sp1("Panel"), table) == pro("Menu")
    assert c.map_buttons(sp1("5"), table) == pro("RollCW")
    # Tasten, die eine SpaceMouse Pro nicht hat, gehen nicht an 3DxWare, sondern an die App
    assert c.map_buttons(sp1("Dom") | sp1("Fit"), table) == pro("Fit")
    assert {name: act for name, act in local.values()} == {
        "6": "shortcut", "L": "shortcut", "Config": "shortcut",
        "+": "local:speed+", "-": "local:speed-", "Dom": "local:dominant"}
    # nur echte SpaceMouse-Pro-Tasten werden an 3DxWare geschickt
    pro_bits = {0, 1, 2, 4, 5, 8, 12, 13, 14, 15, 22, 23, 24, 25, 26}
    outs = [c.map_buttons(1 << i, table) for i in range(21)]
    assert {o.bit_length() - 1 for o in outs if o} <= pro_bits
    assert len([o for o in outs if o]) == 15


def test_legacy_button_map_is_migrated(tmp_path):
    p = tmp_path / "config.json"
    old = copy.deepcopy(c.DEFAULTS["button_map"])
    old.update(c.LEGACY_BUTTONS)
    old["3D"] = "Rotation"
    old["Config"] = "Fit"                     # vom Nutzer geändert -> bleibt
    p.write_text(json.dumps({"button_map": old}), encoding="utf-8")
    cfg = c.load(str(p))
    assert cfg["button_map"]["5"] == "RollCW" and cfg["button_map"]["Dom"] == "local:dominant"
    assert cfg["button_map"]["Config"] == "Fit"


def test_shortcut_lookup_and_validation(tmp_path):
    cfg = copy.deepcopy(c.DEFAULTS)
    assert c.shortcut_for(cfg, "freecad.exe", "6") == ("ctrl+z", "Rückgängig")
    assert c.shortcut_for(cfg, "notepad.exe", "6") is None
    cfg["shortcuts"]["default"] = {"6": {"keys": "ctrl+s", "label": "Speichern"}}
    assert c.shortcut_for(cfg, "notepad.exe", "6") == ("ctrl+s", "Speichern")
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"shortcuts": {"x.exe": {"6": {"keys": "ctrl+gibtsnicht"}}}}), encoding="utf-8")
    with pytest.raises(c.ConfigError):
        c.load(str(p))


def test_sp1_bit_order_matches_measurement():
    # aus dem Mitschnitt vom 13.12.2026
    expected = {0: "1", 5: "6", 6: "T", 7: "L", 8: "R", 9: "F", 10: "Esc", 11: "Alt", 12: "Shift",
                13: "Ctrl", 14: "Fit", 15: "Panel", 18: "Dom", 19: "3D", 20: "Config"}
    for bit, name in expected.items():
        assert c.SP1_BUTTONS[bit] == name


def test_axis_map_validation(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"axis_map": [0, 1, 1, 3, 4, 5]}), encoding="utf-8")
    with pytest.raises(c.ConfigError):
        c.load(str(p))


def test_top_view_toggle():
    cfg = copy.deepcopy(c.DEFAULTS)
    cfg["axis_sign"] = [-1, 1, 1, 1, 1, 1]           # eigene Translations-Vorzeichen bleiben erhalten
    assert not c.top_view(cfg)
    c.set_top_view(cfg, True)
    assert cfg["axis_map"] == [0, 2, 1, 3, 5, 4] and c.top_view(cfg)
    assert cfg["axis_sign"] == [-1, 1, 1, 1, -1, 1]
    c.set_top_view(cfg, False)
    assert cfg["axis_map"] == [0, 1, 2, 3, 4, 5]
    assert cfg["axis_sign"] == [-1, 1, 1, 1, 1, 1]


def test_legacy_zoom_lift_is_migrated(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"axis_map": [0, 2, 1, 3, 4, 5]}), encoding="utf-8")
    cfg = c.load(str(p))
    assert c.top_view(cfg)
    assert json.loads(p.read_text(encoding="utf-8"))["axis_map"] == [0, 2, 1, 3, 5, 4]


def test_map_axes():
    raw = [10, 20, 30, 40, 50, 60]
    assert c.map_axes(raw, [0, 2, 1, 3, 4, 5], [1] * 6) == [10, 30, 20, 40, 50, 60]
    assert c.map_axes(raw, [0, 1, 2, 3, 4, 5], [-1, 1, 1, 1, 1, -1], 0.5) == [-5, 10, 15, 20, 25, -30]


def test_lcd_speed_options(tmp_path):
    cfg = c.load(str(tmp_path / "config.json"))
    assert cfg["lcd"]["packed"] is True and cfg["lcd"]["pipeline"] == 1
    p = tmp_path / "bad.json"
    p.write_text(json.dumps({"lcd": {"pipeline": 0}}), encoding="utf-8")
    with pytest.raises(c.ConfigError):
        c.load(str(p))


def test_detect_web_app_by_window_title(tmp_path):
    cfg = c.load(str(tmp_path / "config.json"))
    assert c.detect_app(cfg, "chrome.exe", "Teil 1 - Onshape - Google Chrome") == "onshape"
    assert c.detect_app(cfg, "firefox.exe", "Mein Teil | ONSHAPE — Mozilla Firefox") == "onshape"
    assert c.detect_app(cfg, "chrome.exe", "Neuer Tab - Google Chrome") == "chrome.exe"
    assert c.detect_app(cfg, "freecad.exe", "Onshape-Import - FreeCAD") == "freecad.exe"   # kein Browser
    assert c.detect_app(cfg, None, "") is None
    assert cfg["app_names"]["onshape"] == "Onshape"


def test_detect_web_app_by_url(tmp_path):
    cfg = c.load(str(tmp_path / "config.json"))
    title = "Federspanner | Part Studio 1 - Google Chrome"      # Onshape-Dokument: "Onshape" fehlt im Titel
    assert c.detect_app(cfg, "chrome.exe", title) == "chrome.exe"
    assert c.detect_app(cfg, "chrome.exe", title, "cad.onshape.com/documents/abc/w/def/e/ghi") == "onshape"
    assert c.detect_app(cfg, "msedge.exe", title, lambda: "https://CAD.Onshape.com/documents") == "onshape"
    assert c.detect_app(cfg, "chrome.exe", "Wikipedia - Google Chrome", "de.wikipedia.org") == "chrome.exe"
    calls = []
    c.detect_app(cfg, "chrome.exe", "Onshape - Google Chrome", lambda: calls.append(1) or "")
    c.detect_app(cfg, "freecad.exe", "x", lambda: calls.append(1) or "")
    assert calls == []                      # Titel reicht bzw. kein Browser: Adresse wird nicht gelesen


def test_detect_web_app_legacy_list_form(tmp_path):
    cfg = c.load(str(tmp_path / "config.json"))
    cfg["web_apps"]["apps"] = {"onshape": ["Onshape"]}
    assert c.detect_app(cfg, "chrome.exe", "Onshape - Google Chrome") == "onshape"


def test_onshape_bank_from_tab_name(tmp_path):
    cfg = c.load(str(tmp_path / "config.json"))
    wb = c.web_bank
    assert wb(cfg, "onshape", "Federspanner fuer Schraubzwinge LC4 | Part Studio 1 - Google Chrome") == "Part Studio"
    assert wb(cfg, "onshape", "Getriebe | Assembly 2 - Google Chrome") == "Assembly"
    assert wb(cfg, "onshape", "Getriebe | Baugruppe 1 — Mozilla Firefox") == "Assembly"
    assert wb(cfg, "onshape", "Lampe | Render Studio 1 - Microsoft Edge") == "Render Studio"
    assert wb(cfg, "onshape", "Getriebe | Welle - Google Chrome") == "Part Studio"      # umbenannter Tab
    assert wb(cfg, "onshape", "Onshape - Google Chrome") is None                       # Startseite
    assert wb(cfg, "freecad.exe", "a | b - FreeCAD") is None
    assert wb(cfg, None, "") is None
