"""Adresse (URL) im Browserfenster per UI Automation lesen - fuer Programme im Browser wie Onshape.

Onshape-Dokumente heissen im Fenstertitel nur "Dokument | Part Studio 1 - Google Chrome"; erkennbar sind sie
sicher erst an der Adresse cad.onshape.com. Chrome, Edge und Firefox stellen ihre Adressleiste ueber
UI Automation als Eingabefeld bereit. Durchsucht wird nur die Browseroberflaeche (Webseiteninhalt wird
uebersprungen), und nur, wenn sich Fenster oder Titel geaendert haben.
"""
import logging
import sys

log = logging.getLogger(__name__)

UIA_EditControlTypeId = 50004
UIA_DocumentControlTypeId = 50030
UIA_ValueValuePropertyId = 30045
MAX_DEPTH = 25
MAX_NODES = 3000


def looks_like_url(v):
    v = (v or "").strip()
    return bool(v) and " " not in v and ("." in v or v.startswith("about:")) and len(v) < 4096


def host_of(url):
    u = url.split("://", 1)[-1]
    return u.split("/", 1)[0]


class UrlProbe:
    def __init__(self):
        self._uia = None
        self._walker = None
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
        self._walker = self._uia.ControlViewWalker

    def _edit_values(self, root):
        """Werte aller Eingabefelder der Browseroberflaeche, Webseiten (Document) werden nicht betreten."""
        out, stack, seen = [], [(root, 0)], 0
        while stack and seen < MAX_NODES:
            el, depth = stack.pop()
            try:
                child = self._walker.GetFirstChildElement(el)
            except Exception:
                child = None
            kids = []
            while child and seen < MAX_NODES:
                seen += 1
                try:
                    ct = child.CurrentControlType
                except Exception:
                    ct = 0
                if ct == UIA_EditControlTypeId:
                    try:
                        v = child.GetCurrentPropertyValue(UIA_ValueValuePropertyId)
                    except Exception:
                        v = None
                    if isinstance(v, str) and v:
                        out.append(v)
                elif ct != UIA_DocumentControlTypeId and depth < MAX_DEPTH:
                    kids.append((child, depth + 1))
                try:
                    child = self._walker.GetNextSiblingElement(child)
                except Exception:
                    child = None
            stack.extend(reversed(kids))         # Reihenfolge wie im Fenster (Tiefensuche)
        return out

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
            if el:
                vals = self._edit_values(el)
                val = next((v.strip().lower() for v in vals if looks_like_url(v)), "")
            log.debug("Adressleiste: %s", host_of(val) if val else "(nicht gefunden)")
        except ImportError:
            log.info("comtypes fehlt - Browser-Adressen werden nicht gelesen")
            self._failed = True
        except Exception as e:
            log.debug("Adressleiste nicht lesbar: %s", e)
        self._cache_key, self._cache_val = key, val
        return val
