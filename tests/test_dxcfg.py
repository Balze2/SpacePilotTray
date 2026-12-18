"""Tests für den 3DxWare-Import mit selbst erstellten Mini-Profilen (gleiche Struktur wie 3DxWare)."""
import os
import time

from spacepilot_tray import dxcfg


def cfg_xml(cid, inherits, name="STR_X", exe=None, buttons=(), actions=(), menus=(), root="AppCfg"):
    sig = "<AppInfo><Signature><Name>%s</Name><ExecutableName>%s</ExecutableName></Signature></AppInfo>" % (
        name, exe) if exe else ""
    acts = "".join("<ButtonAction><ID>%s</ID><Name>%s</Name></ButtonAction>" % a for a in actions)
    mens = "".join("<Menu><ID>%s</ID><Name>%s</Name></Menu>" % m for m in menus)
    btns = "".join("<Button><Input><ActionID>%s</ActionID></Input><Output><ActionID>%s</ActionID></Output></Button>"
                   % b for b in buttons)
    return ('<?xml version="1.0" encoding="UTF-8"?><%s><CfgProperties><ID>%s</ID><Name>%s</Name>'
            '<InheritsFromID>%s</InheritsFromID></CfgProperties>%s<ButtonActions>%s</ButtonActions>'
            '<Menus>%s</Menus><Devices><Device><ID>ID_Standard_3D_Mouse</ID><ButtonBank><ID>Default</ID>%s'
            '</ButtonBank><ButtonBank><ID>Other</ID><Button><Input><ActionID>V3DK_1</ActionID></Input>'
            '<Output><ActionID>Macro_Other</ActionID></Output></Button></ButtonBank></Device>'
            '<Device><ID>ID_Standard_Keyboard</ID><ButtonBank><ID>Default</ID><Button><Input><ActionID>V3DK_2'
            '</ActionID></Input><Output><ActionID>Macro_Kbd</ActionID></Output></Button></ButtonBank></Device>'
            '</Devices></%s>') % (root, cid, name, inherits, sig, acts, mens, btns, root)


def write(d, fn, text):
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, fn), "w", encoding="utf-8") as f:
        f.write(text)


def make_tree(tmp_path):
    inst, user = str(tmp_path / "inst"), str(tmp_path / "user")
    write(inst, "Base.xml", cfg_xml("ID_Base_Cfg", "ID_Base_Cfg",
                                    actions=[("Macro_Copy", "STR_COPY"), ("V3DCMD_VIEW_FIT", "STR_V3DCMD_VIEW_FIT")],
                                    buttons=[("V3DK_FIT", "V3DCMD_VIEW_FIT")]))
    write(inst, "AppDefCfg.xml", cfg_xml("ID_Default_Cfg", "ID_Base_Cfg",
                                         buttons=[("V3DK_1", "Macro_Copy"), ("V3DK_2", "Macro_Copy")]))
    write(inst, "Navlib.xml", cfg_xml("ID_Nav", "ID_Default_Cfg", buttons=[("V3DK_3", "V3DCMD_VIEW_FIT")]))
    write(inst, "CadOld.xml", cfg_xml("ID_Cad", "ID_Default_Cfg", name="Cad alt", exe=r"cad\.exe",
                                      buttons=[("V3DK_1", "AppCommand_X|Old")]))
    write(inst, "CadNav.xml", cfg_xml("ID_Cad_Navlib", "ID_Nav", name="Cad", exe=r"cad\.exe",
                                      actions=[("AppCommand_File|Std_Save", "Save")],
                                      menus=[("MenuRM1", "Werkzeuge")],
                                      buttons=[("V3DK_1", "AppCommand_File|Std_Save"),
                                               ("V3DK_4", "AppCommand_Sketcher|Sketcher_LeaveSketch"),
                                               ("V3DK_5", "RadialMenu_MenuRM1"),
                                               ("V3DK_6", "RadialMenu_Unbekannt")]))
    write(inst, "en-US.xml", '<LocalizationTables><StringTable>'
          '<StringEntry><Key>STR_COPY</Key><Value>Copy</Value></StringEntry>'
          '<StringEntry><Key>STR_V3DCMD_VIEW_FIT</Key><Value>Fit</Value></StringEntry>'
          '</StringTable></LocalizationTables>')
    write(inst, "de-DE.xml", '<LocalizationTables><StringTable>'
          '<StringEntry><Key>STR_COPY</Key><Value>Kopieren</Value></StringEntry>'
          '</StringTable></LocalizationTables>')
    os.makedirs(user, exist_ok=True)
    return inst, user


def test_default_profile_for_unknown_program(tmp_path):
    inst, user = make_tree(tmp_path)
    d = dxcfg.DxConfig(inst, user, "de-DE")
    name, labels = d.labels_1_to_6("claude.exe")
    assert name is None
    assert labels[:3] == ["Kopieren", "Kopieren", ""]


def test_program_profile_inheritance_and_names(tmp_path):
    inst, user = make_tree(tmp_path)
    d = dxcfg.DxConfig(inst, user, "de-DE")
    assert d.find_app("CAD.EXE") == "ID_Cad_Navlib"          # Navlib bevorzugt, Groß/klein egal
    name, labels = d.labels_1_to_6("cad.exe")
    assert name == "Cad"
    assert labels == ["Save", "Kopieren", "Fit", "Leave Sketch", "Werkzeuge", "Radialmenü"]
    _, all_labels = d.resolve("cad.exe")
    assert all_labels["V3DK_FIT"] == "Fit"                    # aus der Basis geerbt, englischer Fallback


def test_user_override_wins_and_is_picked_up_live(tmp_path):
    inst, user = make_tree(tmp_path)
    d = dxcfg.DxConfig(inst, user, "de-DE")
    assert d.labels_1_to_6("cad.exe")[1][0] == "Save"
    time.sleep(0.01)
    write(user, "CadOld.xml", cfg_xml("ID_Cad", "ID_Cad", buttons=[("V3DK_2", "Macro_Copy")]))
    # eigene Änderungen gibt es nur für das Profil, das 3DxWare wirklich benutzt -> dieses gewinnt
    d.resolve("cad.exe")
    assert d.find_app("cad.exe") == "ID_Cad"
    write(user, "CadNav.xml", cfg_xml("ID_Cad_Navlib", "ID_Cad_Navlib",
                                      buttons=[("V3DK_1", "V3DCMD_VIEW_FIT"), ("V3DK_3", "")]))
    name, labels = d.labels_1_to_6("cad.exe")
    assert labels[0] == "Fit"          # überschrieben
    assert labels[2] == ""             # Belegung entfernt


def test_missing_installation(tmp_path):
    d = dxcfg.DxConfig(str(tmp_path / "gibtsnicht"), str(tmp_path / "auch nicht"), "de-DE")
    assert not d.available


def test_app_uses_imported_labels_with_own_overrides(tmp_path, monkeypatch):
    import argparse
    from spacepilot_tray import app as appmod
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    inst, user = make_tree(tmp_path)
    a = appmod.App(argparse.Namespace(fake=True, no_tray=True, no_attach=True, verbose=False))
    a.dx = dxcfg.DxConfig(inst, user, "de-DE")
    a.cfg["labels"]["cad.exe"] = ["", "Eigen", "", "", "", ""]
    title, labels = a.labels_for("cad.exe")
    assert title == "Cad"
    assert labels[:3] == ["Save", "Eigen", "Fit"]
    a.cfg["app_names"]["cad.exe"] = "Mein CAD"
    assert a.labels_for("cad.exe")[0] == "Mein CAD"
    a.cfg["lcd"]["import_3dxware"] = False
    assert a.labels_for("cad.exe")[1][0] == ""


def test_web_app_profile_by_siopenappname(tmp_path):
    inst, user = make_tree(tmp_path)
    web = cfg_xml("ID_STR_ONSHAPE", "ID_Nav", name="Onshape", exe="3DxNLServer.exe",
                  buttons=[("V3DK_1", "V3DCMD_VIEW_FIT")])
    web = web.replace("</ExecutableName>", "</ExecutableName><SiOpenAppName>Onshape</SiOpenAppName>")
    write(inst, "Onshape.xml", web)
    write(inst, "Other.xml", cfg_xml("ID_Other_Web", "ID_Nav", name="Other", exe="3DxNLServer.exe")
          .replace("</ExecutableName>", "</ExecutableName><SiOpenAppName>Other</SiOpenAppName>"))
    d = dxcfg.DxConfig(inst, user, "de-DE")
    assert d.find_app("onshape") == "ID_STR_ONSHAPE"
    assert d.find_app("unbekannt") == dxcfg.DEFAULT_APP_ID
    name, labels = d.labels_1_to_6("onshape")
    assert name == "Onshape" and labels[0] == "Fit"
