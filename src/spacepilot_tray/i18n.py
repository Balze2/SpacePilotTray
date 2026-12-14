"""Zweisprachige Oberfläche (Deutsch / Englisch).

tr("key", **werte) liefert den Text in der aktuellen Sprache. Die Sprache kommt aus config.json
("language": "auto" | "de" | "en"); "auto" folgt der Windows-Anzeigesprache.
"""
import sys

LANGUAGES = ("de", "en")

TEXTS = {
    # Verbindungszustand
    "host.waiting": ("warte auf usbip ...", "waiting for usbip ..."),
    "host.connecting": ("verbinde ...", "connecting ..."),
    "host.connected": ("verbunden", "connected"),
    "host.disconnected": ("getrennt", "disconnected"),
    "host.manual": ("warte auf manuelles Attach", "waiting for manual attach"),
    "host.no_usbip": ("usbip-win2 nicht gefunden", "usbip-win2 not found"),
    "host.attach_failed": ("Attach fehlgeschlagen", "attach failed"),
    "dev.connected": ("verbunden", "connected"),
    "dev.missing": ("nicht gefunden", "not found"),
    "status.dominant": ("Dominant", "Dominant"),
    # Display
    "lcd.host": ("Host: {state}", "Host: {state}"),
    "lcd.active": ("aktiv", "active"),
    "lcd.stopped": ("Emulation beendet", "Emulation stopped"),
    "flash.dominant_on": ("Dominant an", "Dominant on"),
    "flash.dominant_off": ("Dominant aus", "Dominant off"),
    "flash.dominant_on_line": ("nur die stärkste Achse wirkt", "only the strongest axis"),
    "flash.dominant_off_line": ("alle Achsen wirken", "all axes active"),
    "flash.speed": ("Empfindlichkeit {p} %", "Sensitivity {p} %"),
    "flash.speed_line": ("Stufe {i} von {n}", "step {i} of {n}"),
    "flash.key": ("Taste {k}", "Button {k}"),
    "flash.no_shortcut": ("kein Tastenkürzel hinterlegt", "no shortcut assigned"),
    "flash.language": ("Sprache: Deutsch", "Language: English"),
    # eigene Aktionen (Beschriftung im Display)
    "action.local:dominant": ("Dominant an/aus", "Dominant on/off"),
    "action.local:speed+": ("Empfindlichkeit +", "Sensitivity +"),
    "action.local:speed-": ("Empfindlichkeit -", "Sensitivity -"),
    "action.shortcut": ("Tastenkürzel", "Shortcut"),
    "dx.radial_menu": ("Radialmenü", "Radial menu"),
    # Meldungen
    "notify.reloaded": ("Konfiguration neu geladen", "Configuration reloaded"),
    "msg.cfg_error": ("Konfiguration fehlerhaft:\n{e}", "Invalid configuration:\n{e}"),
    "msg.cfg_error_file": ("Konfiguration fehlerhaft:\n{e}\n\nDatei: {path}",
                           "Invalid configuration:\n{e}\n\nFile: {path}"),
    "msg.toggle_failed": ("Umschalten fehlgeschlagen:\n{e}", "Switching failed:\n{e}"),
    "msg.port_busy": ("USB/IP-Port {port} ist belegt ({e}).\nLäuft der Emulator schon?",
                      "USB/IP port {port} is in use ({e}).\nIs the emulator already running?"),
    "msg.already_running": ("SpacePilot Tray läuft bereits.", "SpacePilot Tray is already running."),
    # Tray-Menü
    "menu.reconnect": ("Neu verbinden", "Reconnect"),
    "menu.top_view": ("Draufsicht-Modus (Heben = Zoom, Drehen = Blickachse)",
                      "Top view mode (lift = zoom, twist = view axis)"),
    "menu.open_cfg": ("Konfiguration öffnen", "Open configuration"),
    "menu.reload_cfg": ("Konfiguration neu laden", "Reload configuration"),
    "menu.open_log": ("Protokoll öffnen", "Open log"),
    "menu.autostart": ("Mit Windows starten", "Start with Windows"),
    "menu.language": ("Sprache / Language", "Language / Sprache"),
    "menu.lang_auto": ("Automatisch (Windows)", "Automatic (Windows)"),
    "menu.quit": ("Beenden", "Quit"),
}

_current = "de"


def system_language():
    """'de' bei deutscher Windows-Anzeigesprache, sonst 'en'."""
    loc = ""
    if sys.platform == "win32":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(85)
            if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 85):
                loc = buf.value
        except Exception:
            pass
    else:
        import locale
        loc = (locale.getlocale()[0] or "")
    return "de" if loc.lower().startswith("de") else "en"


def resolve(setting):
    return setting if setting in LANGUAGES else system_language()


def set_language(setting):
    """Sprache setzen ("auto", "de", "en"); gibt die tatsächlich verwendete Sprache zurück."""
    global _current
    _current = resolve(setting)
    return _current


def current():
    return _current


def locale_name():
    """Sprachkennung für die 3DxWare-Texte."""
    return "de-DE" if _current == "de" else "en-US"


def tr(key, **kw):
    pair = TEXTS.get(key)
    if pair is None:
        return key
    text = pair[LANGUAGES.index(_current)]
    return text.format(**kw) if kw else text


def pick(value):
    """Text aus der Konfiguration: entweder ein String oder {"de": ..., "en": ...}."""
    if isinstance(value, dict):
        return value.get(_current) or value.get("en") or value.get("de") or next(iter(value.values()), "")
    return value
