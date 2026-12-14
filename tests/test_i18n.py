import json

from spacepilot_tray import app as appmod, config as c, i18n


def test_all_texts_have_both_languages():
    for key, pair in i18n.TEXTS.items():
        assert len(pair) == 2 and all(pair), key
        # Platzhalter müssen in beiden Sprachen gleich sein
        import string
        names = [{f for _, f, _, _ in string.Formatter().parse(t) if f} for t in pair]
        assert names[0] == names[1], key


def test_switch_and_pick():
    i18n.set_language("en")
    assert i18n.tr("menu.quit") == "Quit"
    assert i18n.tr("flash.speed", p=125) == "Sensitivity 125 %"
    assert i18n.pick({"de": "Rückgängig", "en": "Undo"}) == "Undo"
    assert i18n.locale_name() == "en-US"
    i18n.set_language("de")
    assert i18n.tr("menu.quit") == "Beenden"
    assert i18n.pick({"de": "Rückgängig", "en": "Undo"}) == "Rückgängig"
    assert i18n.pick("nur deutsch") == "nur deutsch"
    assert i18n.set_language("auto") in ("de", "en")


def test_app_language_switch(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    a = appmod.App(appmod.argparse.Namespace(fake=True, no_tray=True, no_attach=True, verbose=False))
    a.sp.show = lambda img: None
    a.set_language("en")
    assert c.load()["language"] == "en"
    assert "not found" in a.status_text()
    assert a.labels_for("freecad.exe")[1][5] == "Undo"
    from spacepilot_tray import tray
    icon = tray.build_icon(a)
    texts = [str(i.text) for i in icon.menu.items]
    assert "Quit" in texts and "Reconnect" in texts
    a.set_language("de")
    assert a.labels_for("freecad.exe")[1][5] == "Rückgängig"


def test_old_german_shortcut_labels_are_migrated(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"shortcuts": {"freecad.exe": {
        "6": {"keys": "ctrl+z", "label": "Rückgängig"},
        "L": {"keys": "6", "label": "Meine Ansicht"}}}}), encoding="utf-8")
    cfg = c.load(str(p))
    assert cfg["shortcuts"]["freecad.exe"]["6"]["label"] == {"de": "Rückgängig", "en": "Undo"}
    assert cfg["shortcuts"]["freecad.exe"]["L"]["label"] == "Meine Ansicht"     # eigene bleiben
