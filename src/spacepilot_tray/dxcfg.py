"""Tastenbelegungen aus der 3DxWare-Konfiguration lesen (nur lesend).

3DxWare speichert:
  - Standardprofile je Programm:  %ProgramFiles%\\3Dconnexion\\3DxWare\\3DxWinCore\\Cfg\\*.xml
    (Vererbung über <InheritsFromID>, Grundlage ist ID_Default_Cfg -> ID_Shared_Cfg -> ID_Base_Cfg)
  - eigene Änderungen (nur Abweichungen, gleiche <ID>): %APPDATA%\\3Dconnexion\\3DxWare\\Cfg\\*.xml
  - Übersetzungen: de-DE.xml, en-US.xml (StringTable, STR_* -> Text)

Belegt werden virtuelle Tasten (V3DK_1, V3DK_FIT, ...). Die SpaceMouse-Pro-Tasten 1..6 entsprechen
V3DK_1..V3DK_6; das ist genau das, was die SP1-Tasten 1..6 auslösen.
"""
import glob
import logging
import os
import re
import threading
import xml.etree.ElementTree as ET

log = logging.getLogger(__name__)

DEVICE_3D = "ID_Standard_3D_Mouse"
DEFAULT_APP_ID = "ID_Default_Cfg"
HEAD_BYTES = 8192

_RE_ID = re.compile(r"<CfgProperties>.*?<ID>(.*?)</ID>", re.S)
_RE_INHERITS = re.compile(r"<InheritsFromID>(.*?)</InheritsFromID>", re.S)
_RE_EXE = re.compile(r"<ExecutableName>(.*?)</ExecutableName>", re.S)
_RE_SINAME = re.compile(r"<SiOpenAppName>(.*?)</SiOpenAppName>", re.S)
_RE_NAME = re.compile(r"<CfgProperties>.*?<Name>(.*?)</Name>", re.S)


def default_dirs():
    pf = os.environ.get("ProgramW6432") or os.environ.get("ProgramFiles") or r"C:\Program Files"
    install = os.path.join(pf, "3Dconnexion", "3DxWare", "3DxWinCore", "Cfg")
    user = os.path.join(os.environ.get("APPDATA", ""), "3Dconnexion", "3DxWare", "Cfg")
    return install, user


def windows_locale():
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(85)
        if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 85):
            return buf.value
    except Exception:
        pass
    return "en-US"


def _head(path):
    with open(path, "rb") as f:
        return f.read(HEAD_BYTES).decode("utf-8", "replace")


def _parse(path):
    try:
        return ET.parse(path).getroot()
    except (ET.ParseError, OSError) as e:
        log.warning("3DxWare-Datei nicht lesbar: %s (%s)", path, e)
        return None


class _CfgFile:
    def __init__(self, path):
        self.path = path
        h = _head(path)
        m = _RE_ID.search(h)
        self.id = m.group(1).strip() if m else None
        m = _RE_INHERITS.search(h)
        self.inherits = m.group(1).strip() if m else None
        m = _RE_NAME.search(h)
        self.name = m.group(1).strip() if m else None
        self.si_names = [n.strip().lower() for n in _RE_SINAME.findall(h) if n.strip()]
        self.exe_patterns = []
        for pat in _RE_EXE.findall(h):
            try:
                self.exe_patterns.append(re.compile(r"(?i)^(?:%s)$" % pat.strip()))
            except re.error:
                pass
        self._root = None
        self._mtime = None

    def root(self):
        mtime = os.path.getmtime(self.path)
        if self._root is None or mtime != self._mtime:
            self._root = _parse(self.path)
            self._mtime = mtime
        return self._root


class DxConfig:
    """Liest Profile, Vererbung, eigene Änderungen und Übersetzungen."""

    def __init__(self, install_dir=None, user_dir=None, locale=None):
        d_inst, d_user = default_dirs()
        self.install_dir = install_dir or d_inst
        self.user_dir = user_dir or d_user
        self.locale = locale or windows_locale()
        self._lock = threading.Lock()
        self.available = os.path.isdir(self.install_dir)
        self._installed = {}      # id -> _CfgFile
        self._user = {}           # id -> _CfgFile
        self._apps = []           # installierte Profile mit ExecutableName
        self._user_apps = []      # Benutzerprofile mit ExecutableName
        self._user_stamp = None
        self._strings = {}
        if self.available:
            self._index()

    # ---------------- Index
    def _index(self):
        for path in sorted(glob.glob(os.path.join(self.install_dir, "*.xml"))):
            try:
                cf = _CfgFile(path)
            except OSError:
                continue
            if cf.id and cf.id not in self._installed:
                self._installed[cf.id] = cf
            if cf.exe_patterns:
                self._apps.append(cf)
        self._index_user()
        self._load_strings()
        log.info("3DxWare-Konfiguration: %d Profile, %d Programme, %d Texte (%s)",
                 len(self._installed), len(self._apps) + len(self._user_apps), len(self._strings), self.locale)

    def _user_dir_stamp(self):
        try:
            paths = glob.glob(os.path.join(self.user_dir, "*.xml"))
            return tuple(sorted((p, os.path.getmtime(p)) for p in paths))
        except OSError:
            return None

    def _index_user(self):
        self._user, self._user_apps = {}, []
        self._user_stamp = self._user_dir_stamp()
        for path in glob.glob(os.path.join(self.user_dir, "*.xml")):
            try:
                cf = _CfgFile(path)
            except OSError:
                continue
            if cf.id:
                self._user[cf.id] = cf
                if cf.exe_patterns:
                    self._user_apps.append(cf)

    def _refresh_user(self):
        """Benutzerordner neu einlesen, wenn dort Dateien hinzugekommen oder geändert sind."""
        if self._user_dir_stamp() != self._user_stamp:
            self._index_user()

    def _load_strings(self):
        files = ["en-US.xml"]
        if self.locale and self.locale != "en-US":
            files.append(self.locale + ".xml")
        for fn in files:
            path = os.path.join(self.install_dir, fn)
            if not os.path.exists(path):
                continue
            root = _parse(path)
            if root is None:
                continue
            for e in root.iter("StringEntry"):
                k, v = e.findtext("Key"), e.findtext("Value")
                if k and v is not None:
                    self._strings[k.strip()] = v.strip()

    # ---------------- Abfragen
    def find_app(self, exe):
        """Profil-ID für einen Prozessnamen (z. B. 'freecad.exe'), sonst ID_Default_Cfg."""
        if not exe:
            return DEFAULT_APP_ID
        apps = self._apps + self._user_apps
        if not exe.lower().endswith(".exe"):
            # Browser-Anwendung (z. B. "onshape"): Profil ueber <SiOpenAppName>, alle laufen ueber 3DxNLServer.exe
            matches = [cf for cf in apps if exe.lower() in cf.si_names]
        else:
            matches = [cf for cf in apps if any(p.match(exe) for p in cf.exe_patterns)]
        if not matches:
            return DEFAULT_APP_ID

        # Mehrere Profile möglich (z. B. FreeCAD.xml alt, FreeCAD_Navlib.xml ab 0.22):
        # bevorzugt das, für das eigene Änderungen existieren, dann Navlib-Profile (aktuelle Programme).
        def rank(cf):
            return (cf.id in self._user, cf.id.lower().endswith("_navlib"))
        return max(matches, key=rank).id

    def _chain(self, app_id):
        """Liste der Dateien von der Wurzel bis zum Programmprofil (Standard vor Benutzer je Ebene)."""
        levels, seen, cur = [], set(), app_id
        while cur and cur not in seen:
            seen.add(cur)
            inst, user = self._installed.get(cur), self._user.get(cur)
            if inst is None and user is None:
                break
            levels.append([f for f in (inst, user) if f is not None])
            nxt = (inst.inherits if inst else None) or (user.inherits if user else None)
            cur = nxt if nxt != cur else None
        levels.reverse()
        return [f for lvl in levels for f in lvl]

    def text(self, s):
        if s and s.startswith("STR_"):
            return self._strings.get(s, s)
        return s

    def resolve(self, exe, bank="Default"):
        """(Programmname, {virtuelle Taste: Anzeigename}) für ein Programm.

        ``bank`` ist die ButtonBank, z. B. der FreeCAD-Arbeitsbereich ("SketcherWorkbench"). Sie wird über die
        Default-Bank gelegt; gibt es sie im Profil nicht, bleibt es bei "Default".
        """
        with self._lock:
            self._refresh_user()
            app_id = self.find_app(exe)
            files = self._chain(app_id)
            buttons, names, menus = {}, {}, {}
            app_name = None
            # Erst die Default-Bank über die ganze Vererbungskette, dann die gewünschte Bank darüber:
            # Tasten, die eine Workbench-Bank nicht belegt (z. B. Fit, Ansichten, Roll), behalten ihre Default-Belegung.
            banks = ["Default"] if bank == "Default" else ["Default", bank]
            for current_bank in banks:
                for cf in files:
                    root = cf.root()
                    if root is None:
                        continue
                    if current_bank == banks[0]:
                        for a in root.iterfind("ButtonActions/ButtonAction"):
                            aid, nm = a.findtext("ID"), a.findtext("Name")
                            if aid and nm:
                                names[aid.strip()] = nm.strip()
                        for m in root.iterfind("Menus/Menu"):
                            mid, nm = m.findtext("ID"), m.findtext("Name")
                            if mid and nm:
                                menus[mid.strip()] = nm.strip()
                        if cf.name and not cf.name.startswith("STR_"):
                            app_name = cf.name
                    for dev in root.iterfind("Devices/Device"):
                        if (dev.findtext("ID") or "").strip() != DEVICE_3D:
                            continue
                        for bb in dev.iterfind("ButtonBank"):
                            if (bb.findtext("ID") or "").strip() != current_bank:
                                continue
                            for b in bb.iterfind("Button"):
                                key = (b.findtext("Input/ActionID") or "").strip()
                                if key:
                                    buttons[key] = (b.findtext("Output/ActionID") or "").strip()
            labels = {k: self.action_name(v, names, menus) for k, v in buttons.items() if v}
            if app_id == DEFAULT_APP_ID:
                app_name = None
            return app_name, labels

    def action_name(self, action_id, names=None, menus=None):
        names, menus = names or {}, menus or {}
        nm = names.get(action_id)
        if nm:
            return self.text(nm)
        if action_id.startswith("RadialMenu_"):
            menu = menus.get(action_id[len("RadialMenu_"):])
            if menu:
                return self.text(menu)
            from .i18n import tr
            return tr("dx.radial_menu")
        for key in ("STR_" + action_id, "STR_" + action_id.upper()):
            if key in self._strings:
                return self._strings[key]
        if action_id.startswith("AppCommand_"):
            cmd = action_id.split("|")
            last = cmd[1] if len(cmd) > 1 else cmd[0][len("AppCommand_"):]
            last = re.sub(r"^[A-Za-z0-9]+_", "", last)              # Std_Save -> Save
            return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", last)        # LeaveSketch -> Leave Sketch
        return action_id

    def labels_1_to_6(self, exe, bank="Default"):
        """(Programmname oder None, [Text für Taste 1..6])."""
        app_name, labels = self.resolve(exe, bank)
        return app_name, [labels.get("V3DK_%d" % i, "") for i in range(1, 7)]
