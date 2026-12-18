"""Konfiguration (JSON) im Benutzerprofil: %APPDATA%\\SpacePilotTray\\config.json

Fehlende Schlüssel werden mit Standardwerten ergänzt, sodass alte Konfigurationsdateien
nach Updates weiter funktionieren.
"""
import copy
import re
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

# virtuelle 3DxWare-Taste je SpaceMouse-Pro-Taste (für die Beschriftung aus 3DxWare)
PRO_TO_V3DK = {
    "Menu": "V3DK_MENU", "Fit": "V3DK_FIT", "T": "V3DK_TOP", "L": "V3DK_LEFT", "R": "V3DK_RIGHT",
    "F": "V3DK_FRONT", "Bottom": "V3DK_BOTTOM", "Back": "V3DK_BACK", "RollCW": "V3DK_ROLL_CW",
    "RollCCW": "V3DK_ROLL_CCW", "ISO1": "V3DK_ISO1", "ISO2": "V3DK_ISO2",
    "Esc": "V3DK_ESC", "Alt": "V3DK_ALT", "Shift": "V3DK_SHIFT", "Ctrl": "V3DK_CTRL",
    "Rotation": "V3DK_ROTATE", "PanZoom": "V3DK_PANZOOM", "Dominant": "V3DK_DOMINANT",
    "Plus": "V3DK_PLUS", "Minus": "V3DK_MINUS",
}
PRO_TO_V3DK.update({str(i): "V3DK_%d" % i for i in range(1, 11)})

# Aktionen, die die App selbst ausführt (die echte SpaceMouse Pro hat dafür keine Taste).
# Anzeigetexte: i18n-Schlüssel "action.<name>"
LOCAL_ACTIONS = ("local:dominant", "local:speed+", "local:speed-", "shortcut")

DEFAULTS = {
    "_hinweis": "Aenderungen werden ueber das Tray-Menue 'Konfiguration neu laden' aktiv.",
    # Sprache der Oberfläche: "auto" (Windows-Sprache), "de" oder "en"
    "language": "auto",
    # Achszuordnung: Ausgang i (x, y, z, rx, ry, rz der SpaceMouse) bekommt SP1-Achse axis_map[i]
    #   0=x (links/rechts) 1=y (vor/zurueck) 2=z (heben/senken) 3=rx 4=ry 5=rz
    #   [0, 2, 1, 3, 5, 4] = Draufsicht-Modus (Tray-Menue): Heben/Senken zoomt, Drehen dreht um die Blickachse
    "axis_map": [0, 1, 2, 3, 4, 5],
    # Vorzeichen je Ausgangsachse: x, y, z, rx, ry, rz (-1 = umkehren)
    "axis_sign": [1, 1, 1, 1, 1, 1],
    # Skalierung der Achswerte (1.0 = unverändert, SP1 liefert ca. +/-500)
    "axis_scale": 1.0,
    # Zuordnung SP1-Taste -> SpaceMouse-Pro-Taste oder eigene Aktion (Namen siehe README).
    # 3DxWare kennt nur die 15 Tasten der echten SpaceMouse Pro; die übrigen SP1-Tasten
    # erledigt die App selbst: "local:dominant", "local:speed+", "local:speed-", "shortcut".
    "button_map": {
        "1": "1", "2": "2", "3": "3", "4": "4", "5": "RollCW", "6": "shortcut",
        "T": "T", "L": "shortcut", "R": "R", "F": "F",
        "Esc": "Esc", "Alt": "Alt", "Shift": "Shift", "Ctrl": "Ctrl",
        "Fit": "Fit", "Panel": "Menu", "+": "local:speed+", "-": "local:speed-",
        "Dom": "local:dominant", "3D": "Rotation", "Config": "shortcut",
    },
    # Tastenkürzel für SP1-Tasten mit "shortcut", je Programm (Prozessname klein) oder "default".
    # keys: z. B. "ctrl+z", "6", "f5", "ctrl+shift+s"; label: Text fürs Display
    # (ein Text oder {"de": ..., "en": ...})
    "shortcuts": {
        "default": {},
        "freecad.exe": {
            "L": {"keys": "6", "label": {"de": "Ansicht links", "en": "Left view"}},
            "6": {"keys": "ctrl+z", "label": {"de": "Rückgängig", "en": "Undo"}},
            "Config": {"keys": "0", "label": {"de": "Isometrisch", "en": "Isometric"}},
        },
    },
    # Stufen der Empfindlichkeit in Prozent (Tasten + / -)
    "speed_steps": [25, 50, 75, 100, 125, 150, 200, 300],
    "lcd": {
        "enabled": True,
        "show_labels": True,          # Tastenbeschriftung des aktiven Programms anzeigen
        "import_3dxware": True,       # Beschriftung aus der 3DxWare-Belegung übernehmen
        "packed": True,               # gepackte Display-Reports (schneller bei Leerflächen)
        "pipeline": 1,                # >1: so viele Display-Reports gleichzeitig übergeben (siehe --lcd-bench)
        # "2x3": links 1-3 / rechts 4-6, "3x2": oben 1-3 / unten 4-6,
        # "pairs": 1/2 links, 3/4 Mitte, 5/6 rechts (wie die Tasten unter dem Display)
        "layout": "2x3",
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
        "onshape": "Onshape",
    },
    # Programme im Browser: Ist einer der Browser im Vordergrund und enthaelt die Adresse (url) oder der
    # Fenstertitel (title) einen der Texte, gilt der Schluessel (z. B. "onshape") als aktives Programm - fuer
    # Display, Beschriftung und Tastenkuerzel. Die 3DxWare-Belegung kommt aus dem Profil mit passendem
    # <SiOpenAppName> (Onshape.xml: "Onshape"). Die Adresse wird per UI Automation aus der Adressleiste gelesen.
    "web_apps": {
        "browsers": ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe"],
        "read_url": True,
        "apps": {
            "onshape": {"url": ["onshape.com"], "title": ["Onshape"]},
        },
        # ButtonBank (3DxWare-Belegung je Bereich) aus dem Namen des Onshape-Tabs im Fenstertitel
        # "Dokument | Part Studio 1 - Google Chrome": Anfang des Tab-Namens -> Bank. Passt keiner, gilt
        # "default" (umbenannte Tabs sind meist Part Studios). Der Skizzenmodus ist von aussen nicht erkennbar.
        "banks": {
            "onshape": {
                "Part Studio": "Part Studio",
                "Assembly": "Assembly",
                "Baugruppe": "Assembly",
                "Render Studio": "Render Studio",
                "default": "Part Studio",
            },
        },
    },
    # Aktiver FreeCAD-Arbeitsbereich: das FreeCAD-Modul "SpacePilotTrayBridge" sendet den Namen per UDP an
    # host:port; damit zeigt das Display die Belegung des Arbeitsbereichs (ButtonBank) statt "Default".
    "workbench": {
        "enabled": True,
        "host": "127.0.0.1",
        "port": 3241,
        "apps": ["freecad.exe"],      # Programme, fuer die die Meldung gilt (Prozessname, klein)
        "ttl": 20,                    # Sekunden ohne Meldung -> zurueck auf "Default" (FreeCAD sendet alle 5 s)
        "show_in_title": True,        # Kopfzeile "FreeCAD - Sketcher"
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


PER_APP_KEYS = ("labels", "app_names", "shortcuts")


def _merge(defaults, user):
    out = copy.deepcopy(defaults)
    for k, v in (user or {}).items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict) and k not in PER_APP_KEYS:
            out[k] = _merge(out[k], v)
        elif k in PER_APP_KEYS and isinstance(v, dict):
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
        if pro not in PRO_BUTTONS and pro not in LOCAL_ACTIONS and pro not in ("", None):
            raise ConfigError("unbekannte Zuordnung in button_map: %r" % pro)
    from . import keys as keysmod
    for app, table in cfg["shortcuts"].items():
        for sp1, sc in (table or {}).items():
            if sp1 not in SP1_BUTTONS:
                raise ConfigError("unbekannte SP1-Taste in shortcuts[%s]: %r" % (app, sp1))
            try:
                keysmod.parse(sc.get("keys", "") if isinstance(sc, dict) else sc)
            except ValueError as e:
                raise ConfigError("shortcuts[%s][%s]: %s" % (app, sp1, e))
    steps = cfg["speed_steps"]
    if not steps or any(not isinstance(x, (int, float)) or x <= 0 for x in steps):
        raise ConfigError("speed_steps muss positive Prozentwerte enthalten")
    if not isinstance(cfg["lcd"].get("pipeline"), int) or not 1 <= cfg["lcd"]["pipeline"] <= 64:
        raise ConfigError("lcd.pipeline muss eine ganze Zahl von 1 bis 64 sein")
    if cfg["language"] not in ("auto", "de", "en"):
        raise ConfigError("language muss 'auto', 'de' oder 'en' sein")
    if cfg["lcd"]["layout"] not in ("2x3", "3x2", "pairs"):
        raise ConfigError("lcd.layout muss '2x3', '3x2' oder 'pairs' sein")
    wb = cfg["workbench"]
    port = wb["port"]
    if not isinstance(port, int) or isinstance(port, bool) or not 0 <= port <= 65535:
        raise ConfigError("workbench.port muss eine Zahl 0..65535 sein")
    if not isinstance(wb["apps"], list) or any(not isinstance(a, str) for a in wb["apps"]):
        raise ConfigError("workbench.apps muss eine Liste von Prozessnamen sein")
    if not isinstance(wb["ttl"], (int, float)) or wb["ttl"] <= 0:
        raise ConfigError("workbench.ttl muss eine positive Zahl (Sekunden) sein")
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


# Belegung bis 0.3.0 für Tasten, die 3DxWare bei einer SpaceMouse Pro ignoriert
LEGACY_BUTTONS = {"5": "5", "6": "6", "L": "L", "+": "Plus", "-": "Minus", "Dom": "Dominant", "Config": "ISO1"}


def migrate(cfg):
    """Ältere Einstellungen auf den aktuellen Stand bringen. Gibt True zurück, wenn geändert."""
    changed = False
    if list(cfg["axis_map"]) == LEGACY_ZOOM_LIFT_MAP:
        set_top_view(cfg, True)
        changed = True
    for k, old in LEGACY_BUTTONS.items():
        if cfg["button_map"].get(k) == old:
            cfg["button_map"][k] = DEFAULTS["button_map"][k]
            changed = True
    # deutsche Standard-Beschriftungen aus 0.4.x -> zweisprachig
    defaults_fc = DEFAULTS["shortcuts"]["freecad.exe"]
    for key, sc in (cfg["shortcuts"].get("freecad.exe") or {}).items():
        d = defaults_fc.get(key)
        if isinstance(sc, dict) and d and sc.get("keys") == d["keys"] and sc.get("label") == d["label"]["de"]:
            sc["label"] = dict(d["label"])
            changed = True
    return changed


def map_axes(raw6, axis_map, axis_sign, scale=1.0):
    """6 SP1-Rohwerte -> 6 Ausgangswerte (x, y, z, rx, ry, rz)."""
    return [raw6[axis_map[i]] * axis_sign[i] * scale for i in range(6)]


def build_button_table(cfg):
    """Liste (sp1_bit, pro_bit) für Tasten, die an 3DxWare gehen."""
    table = []
    for sp1_name, pro_name in cfg["button_map"].items():
        if pro_name in PRO_BUTTONS:
            table.append((SP1_BUTTONS.index(sp1_name), PRO_BUTTONS[pro_name]))
    return table


def build_local_table(cfg):
    """{sp1_bit: (sp1_name, aktion)} für Tasten, die die App selbst ausführt."""
    return {SP1_BUTTONS.index(k): (k, v) for k, v in cfg["button_map"].items() if v in LOCAL_ACTIONS}


def _texts(v):
    if isinstance(v, str):
        return [v.lower()] if v else []
    return [str(x).lower() for x in (v or []) if x]


def is_browser(cfg, exe):
    return bool(exe) and exe.lower() in [b.lower() for b in (cfg.get("web_apps") or {}).get("browsers", [])]


_BROWSER_SUFFIX = re.compile(r"\s+[-\u2013\u2014]\s+[^-\u2013\u2014]*$")


def web_bank(cfg, app, title):
    """ButtonBank einer Browser-Anwendung aus dem Fenstertitel, z. B. 'Part Studio'; sonst None (= Default)."""
    banks = ((cfg.get("web_apps") or {}).get("banks") or {}).get(app or "")
    if not banks or not title or " | " not in title:
        return None                             # z. B. Onshape-Startseite: keine Dokumentansicht
    tab = _BROWSER_SUFFIX.sub("", title.split(" | ", 1)[1]).strip().lower()
    for prefix, bank in banks.items():
        if prefix != "default" and tab.startswith(prefix.lower()):
            return bank
    return banks.get("default") or None


def detect_app(cfg, exe, title, url=None):
    """Schluessel des aktiven Programms: Browser-Anwendung laut Adresse/Fenstertitel, sonst der Prozessname.

    ``url`` ist der Inhalt der Adressleiste oder eine Funktion, die ihn liefert (wird nur aufgerufen, wenn der
    Titel allein nicht reicht).
    """
    if not is_browser(cfg, exe):
        return exe
    apps = (cfg.get("web_apps") or {}).get("apps") or {}
    t = (title or "").lower()
    specs = {}
    for key, spec in apps.items():
        if isinstance(spec, dict):
            specs[key.lower()] = (_texts(spec.get("title")), _texts(spec.get("url")))
        else:                                   # alte Form 0.8.0: Liste von Titeltexten
            specs[key.lower()] = (_texts(spec), [])
    for key, (titles, _) in specs.items():
        if any(n in t for n in titles):
            return key
    if url is not None and any(urls for _, urls in specs.values()):
        u = (url() if callable(url) else url) or ""
        u = u.lower()
        if u:
            for key, (_, urls) in specs.items():
                if any(n in u for n in urls):
                    return key
    return exe


def shortcut_for(cfg, exe, sp1_name):
    """(keys, label) für eine SP1-Taste im Programm exe, sonst None."""
    from .i18n import pick
    for app in (exe or "", "default"):
        sc = (cfg["shortcuts"].get(app) or {}).get(sp1_name)
        if sc:
            if isinstance(sc, str):
                return sc, sc
            keys = sc.get("keys", "")
            if keys:
                return keys, pick(sc.get("label")) or keys
    return None


def map_buttons(sp1_mask, table):
    out = 0
    for b_in, b_out in table:
        if sp1_mask >> b_in & 1:
            out |= 1 << b_out
    return out
