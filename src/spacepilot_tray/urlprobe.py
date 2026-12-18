"""Adresse (URL) im Browserfenster per UI Automation lesen - fuer Programme im Browser wie Onshape.

Onshape-Dokumente heissen im Fenstertitel nur "Dokument | Part Studio 1 - Google Chrome"; erkennbar sind sie
sicher erst an der Adresse cad.onshape.com. Chrome, Edge und Firefox stellen ihre Adressleiste ueber
UI Automation als Eingabefeld bereit. Gelesen wird nur, wenn sich Fenster oder Titel geaendert haben.
"""
import logging
import sys

log = logging.getLogger(__name__)

UIA_ControlTypePropertyId = 30003
UIA_EditControlTypeId = 50004
UIA_ValueValuePropertyId = 30045
TreeScope_Descendants = 4


class UrlProbe:
    def __init__(self):
        self._uia = None
        self._cond = None
        self._failed = sys.platform != "win32"
        self._cache_key = None
        self._cache_val = ""

    def _init(self):
        """Im aufrufenden Thread initialisieren (COM ist threadgebunden)."""
        import comtypes
        import comtypes.client
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_APARTMENTTHREADED)
        except OSError:
            pass                                # Thread ist schon initialisiert (z. B. durch import comtypes)
        mod = comtypes.client.GetModule("UIAutomationCore.dll")
        self._uia = comtypes.client.CreateObject(mod.CUIAutomation, interface=mod.IUIAutomation)
        self._cond = self._uia.CreatePropertyCondition(UIA_ControlTypePropertyId, UIA_EditControlTypeId)

    def url(self, hwnd, title=""):
        """Inhalt der Adressleiste (klein geschrieben) oder "" - Ergebnis je (Fenster, Titel) zwischengespeichert."""
        if self._failed or not hwnd:
            return ""
        key = (int(hwnd), title)
        if key == self._cache_key:
            return self._cache_val
        val = ""
        try:
            if self._uia is None:
                self._init()
            el = self._uia.ElementFromHandle(hwnd)
            edit = el.FindFirst(TreeScope_Descendants, self._cond) if el else None
            if edit:
                v = edit.GetCurrentPropertyValue(UIA_ValueValuePropertyId)
                val = (v or "").strip().lower() if isinstance(v, str) else ""
        except ImportError:
            log.info("comtypes fehlt - Browser-Adressen werden nicht gelesen")
            self._failed = True
        except Exception as e:
            log.debug("Adressleiste nicht lesbar: %s", e)
        self._cache_key, self._cache_val = key, val
        return val
