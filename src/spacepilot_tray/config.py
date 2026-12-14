"""Konfiguration (JSON) im Benutzerprofil: %APPDATA%\\SpacePilotTray\\config.json

Fehlende Schlüssel werden mit Standardwerten ergänzt, sodass alte Konfigurationsdateien
nach Updates weiter funktionieren.
"""
import copy
import json
import os
import sys

APP_NAME = "SpacePilotTray"

# SP1-Tastenbits (Bit 0..20)
SP1_BUTTONS = ["1", "2", "3", "4", "5", "6", "T", "L", "R", "F", "Esc", "Alt", "Shift", "Ctrl",
               "Fit", "Panel", "+", "-", "Dom", "3D", "Config"]

# SpaceMouse-Pro-/3Dconnexion-Tastencodes (Bit = Code - 1)
PRO_BUTTONS = {
    "Menu": 0, "Fit": 1, "T": 2, "L": 3, "R": 4, "F": 5, "Bottom": 6, "Back": 7,
    "RollCW": 8, "RollCCW": 9, "ISO1": 10, "ISO2": 11,
    "1": 12, "2": 13, "3": 14, "4": 15, "5": 16, "6": 17, "7": 18, "8": 19, "9": 20, "10": 21,
    "Esc": 22, "Alt": 23, "Shift": 24, "Ctrl": 25, "Rotation": 26, "PanZoom": 27,
    "Dominant": 28, "Plus": 29, "Minus": 30,
}

DEFAULTS = {
    "_hinweis": "Aenderungen werden ueber das Tray-Menue 'Konfiguration neu laden' aktiv.",
    # Achszuordnung: Ausgang i (x, y, z, rx, ry, rz der SpaceMouse) bekommt SP1-Achse axis_map[i]
    #   0=x (links/rechts) 1=y (vor/zurueck) 2=z (heben/senken) 3=rx 4=ry 5=rz
    #   [0, 2, 1, 3, 5, 4] = Draufsicht-Modus (Tray-Menue): Heben/Senken zoomt, Drehen dreht um die Blickachse
    "axis_map": [0, 1, 2, 3, 4, 5],
    # Vorzeichen je Ausgangsachse: x, y, z, rx, ry, rz (-1 = umkehren)
    "axis_sign": [1, 1, 1, 1, 1, 1],
    # Skalierung der Achswerte (1.0 = unverändert, SP1 liefert ca. +/-500)
    "axis_scale": 1.0,
    # Zuordnung SP1-Taste -> SpaceMouse-Pro-Taste (Namen siehe README)
    "button_map": {
        "1": "1", "2": "2", "3": "3", "4": "4", "5": "5", "6": "6",
        "T": "T", "L": "L", "R": "R", "F": "F",
        "Esc": "Esc", "Alt": "Alt", "Shift": "Shift", "Ctrl": "Ctrl",
        "Fit": "Fit", "Panel": "Menu", "+": "Plus", "-": "Minus",
        "Dom": "Dominant", "3D": "Rotation", "Config": "ISO1",
    },
    "lcd": {
        "enabled": True,
        "show_labels": True,          # Tastenbeschriftung des aktiven Programms anzeigen
        "import_3dxware": True,       # Beschriftung aus der 3DxWare-Belegung übernehmen
        "layout": "2x3",              # "2x3": links 1-3 / rechts 4-6, "3x2": oben 1-3 / unten 4-6
    },
    # LED-Ring folgt dem LED-Befehl des 3Dconnexion-Treibers
    "led_follow_driver": True,
    # Eigene Beschriftung der Tasten 1-6 je Programm (Prozessname, klein geschrieben).
    # Nicht leere Einträge überschreiben die aus 3DxWare importierte Beschriftung.
    "labels": {
        "default": ["", "", "", "", "", ""],
        "freecad.exe": ["", "", "", "", "", ""],
    },
    # Anzeigenamen für Programme in der Kopfzeile
    "app_names": {
        "freecad.exe": "FreeCAD",
        "explorer.exe": "Windows",
    },
    "usbip": {
        "exe": "",                    # leer = automatisch suchen
        "host": "127.0.0.1",
        "port": 3240,
        "busid": "1-1",
        "auto_attach": True,
    },
}


def config_dir():
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, APP_NAME)


def config_path():
    return os.path.join(config_dir(), "config.json")


def _merge(defaults, user):
    out = copy.deepcopy(defaults)
    for k, v in (user or {}).items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict) and k not in ("labels", "app_names"):
            out[k] = _merge(out[k], v)
        elif k in ("labels", "app_names") and isinstance(v, dict):
            merged = copy.deepcopy(out[k])
            merged.update({str(kk).lower(): vv for kk, vv in v.items()})
            out[k] = merged
        else:
            out[k] = v
    return out


class ConfigError(ValueError):
    pass


def validate(cfg):
    sign = cfg["axis_sign"]
    if len(sign) != 6 or any(s not in (1, -1) for s in sign):
        raise ConfigError("axis_sign muss 6 Werte aus 1/-1 enthalten")
    amap = cfg["axis_map"]
    if sorted(amap) != [0, 1, 2, 3, 4, 5]:
        raise ConfigError("axis_map muss jede Zahl 0..5 genau einmal enthalten")
    for sp1, pro in cfg["button_map"].items():
        if sp1 not in SP1_BUTTONS:
            raise ConfigError("unbekannte SP1-Taste in button_map: %r" % sp1)
        if pro not in PRO_BUTTONS and pro not in ("", None):
            raise ConfigError("unbekannte SpaceMouse-Pro-Taste in button_map: %r" % pro)
    if cfg["lcd"]["layout"] not in ("2x3", "3x2"):
        raise ConfigError("lcd.layout muss '2x3' oder '3x2' sein")
    return cfg


def load(path=None):
    """Konfiguration laden; legt die Datei mit Standardwerten an, falls sie fehlt."""
    path = path or config_path()
    user = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            try:
                user = json.load(f)
            except json.JSONDecodeError as e:
                raise ConfigError("config.json ist kein gültiges JSON: %s" % e)
    else:
        save(DEFAULTS, path)
    cfg = validate(_merge(DEFAULTS, user))
    if migrate(cfg):
        save(cfg, path)
    return cfg


def save(cfg, path=None):
    path = path or config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


# Draufsicht-Modus: die Kappe wird wie eine Draufsicht auf den Tisch benutzt.
#   Translation: y <-> z (Heben/Senken zoomt, vor/zurück verschiebt senkrecht)
#   Rotation:   ry <-> rz (Drehen der Kappe dreht um die Blickachse, seitlich Kippen um die Senkrechte)
TOP_VIEW_MAP = [0, 2, 1, 3, 5, 4]
TOP_VIEW_SIGN_RY = -1          # Kappe im Uhrzeigersinn drehen -> Modell dreht im Uhrzeigersinn
LEGACY_ZOOM_LIFT_MAP = [0, 2, 1, 3, 4, 5]   # Version 0.2.0 tauschte nur die Translation


def top_view(cfg):
    return list(cfg["axis_map"]) == TOP_VIEW_MAP


def set_top_view(cfg, enabled):
    sign = list(cfg["axis_sign"])
    if enabled:
        cfg["axis_map"] = list(TOP_VIEW_MAP)
        sign[4] = TOP_VIEW_SIGN_RY
    else:
        cfg["axis_map"] = [0, 1, 2, 3, 4, 5]
        sign[4] = 1
    cfg["axis_sign"] = sign
    return cfg


def migrate(cfg):
    """Ältere Einstellungen auf den aktuellen Stand bringen. Gibt True zurück, wenn geändert."""
    if list(cfg["axis_map"]) == LEGACY_ZOOM_LIFT_MAP:
        set_top_view(cfg, True)
        return True
    return False


def map_axes(raw6, axis_map, axis_sign, scale=1.0):
    """6 SP1-Rohwerte -> 6 Ausgangswerte (x, y, z, rx, ry, rz)."""
    return [raw6[axis_map[i]] * axis_sign[i] * scale for i in range(6)]


def build_button_table(cfg):
    """Liste (sp1_bit, pro_bit) aus der Konfiguration."""
    table = []
    for sp1_name, pro_name in cfg["button_map"].items():
        if pro_name:
            table.append((SP1_BUTTONS.index(sp1_name), PRO_BUTTONS[pro_name]))
    return table


def map_buttons(sp1_mask, table):
    out = 0
    for b_in, b_out in table:
        if sp1_mask >> b_in & 1:
            out |= 1 << b_out
    return out
