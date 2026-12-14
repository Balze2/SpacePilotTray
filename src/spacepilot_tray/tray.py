"""Tray-Symbol und Menü (pystray)."""
import os

from PIL import Image, ImageDraw

from . import config as cfgmod, winutil

COLORS = {
    "ok": (46, 160, 67),         # SpacePilot + Host verbunden
    "half": (230, 150, 20),      # nur eins von beiden
    "off": (130, 130, 130),      # SpacePilot fehlt
}


def make_icon(device_ok, host_ok, size=64):
    state = "ok" if device_ok and host_ok else ("half" if device_ok or host_ok else "off")
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = COLORS[state]
    # stilisierte Kappe mit Leuchtring
    d.ellipse([4, 4, size - 5, size - 5], fill=(30, 30, 30, 255), outline=c + (255,), width=6)
    d.ellipse([size * 0.3, size * 0.3, size * 0.7, size * 0.7], fill=(200, 200, 200, 255))
    return img


def build_icon(app):
    import pystray
    from pystray import Menu, MenuItem as Item

    def open_cfg(icon, item):
        winutil.open_file(cfgmod.config_path())

    def open_log(icon, item):
        winutil.open_file(os.path.join(cfgmod.config_dir(), "log.txt"))

    def toggle_autostart(icon, item):
        winutil.set_autostart(not winutil.autostart_enabled())

    menu = Menu(
        Item(lambda item: app.status_text(), None, enabled=False),
        Menu.SEPARATOR,
        Item("Neu verbinden", lambda icon, item: app.reconnect()),
        Item("Draufsicht-Modus (Heben = Zoom, Drehen = Blickachse)", lambda icon, item: app.toggle_top_view(),
             checked=lambda item: cfgmod.top_view(app.cfg)),
        Item("Konfiguration öffnen", open_cfg),
        Item("Konfiguration neu laden", lambda icon, item: app.reload_config()),
        Item("Protokoll öffnen", open_log),
        Item("Mit Windows starten", toggle_autostart, checked=lambda item: winutil.autostart_enabled()),
        Menu.SEPARATOR,
        Item("Beenden", lambda icon, item: app.quit()),
    )
    return pystray.Icon("SpacePilotTray", make_icon(False, False), "SpacePilot Tray", menu)
