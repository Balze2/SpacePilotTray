"""Tray-Symbol und Menü (pystray)."""
import os

from PIL import Image, ImageDraw

from . import config as cfgmod, winutil
from .i18n import tr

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

    def lang_item(setting, text):
        return Item(text, lambda icon, item: app.set_language(setting),
                    checked=lambda item: app.cfg.get("language", "auto") == setting, radio=True)

    menu = Menu(
        Item(lambda item: app.status_text(), None, enabled=False),
        Menu.SEPARATOR,
        Item(lambda item: tr("menu.reconnect"), lambda icon, item: app.reconnect()),
        Item(lambda item: tr("menu.top_view"), lambda icon, item: app.toggle_top_view(),
             checked=lambda item: cfgmod.top_view(app.cfg)),
        Item(lambda item: tr("menu.open_cfg"), open_cfg),
        Item(lambda item: tr("menu.reload_cfg"), lambda icon, item: app.reload_config()),
        Item(lambda item: tr("menu.open_log"), open_log),
        Item(lambda item: tr("menu.autostart"), toggle_autostart, checked=lambda item: winutil.autostart_enabled()),
        Item(lambda item: tr("menu.language"), Menu(
            lang_item("de", "Deutsch"),
            lang_item("en", "English"),
            Item(lambda item: tr("menu.lang_auto"), lambda icon, item: app.set_language("auto"),
                 checked=lambda item: app.cfg.get("language", "auto") == "auto", radio=True),
        )),
        Menu.SEPARATOR,
        Item(lambda item: tr("menu.quit"), lambda icon, item: app.quit()),
    )
    return pystray.Icon("SpacePilotTray", make_icon(False, False), "SpacePilot Tray", menu)
