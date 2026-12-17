"""Aktiven FreeCAD-Arbeitsbereich empfangen (UDP, nur localhost).

FreeCAD meldet den Arbeitsbereich an 3DxWare ueber die navlib-Property ``commands.activeSet``; von aussen
ist das nicht sichtbar. Darum sendet das kleine FreeCAD-Modul ``freecad/SpacePilotTrayBridge`` den Namen
(z. B. ``SketcherWorkbench``) per UDP an diesen Listener. Der Name ist zugleich die ID der ButtonBank
in ``FreeCAD_Navlib.xml``.

Nachrichtenformat (ein Datagramm, UTF-8):  ``workbench:<Klassenname>``  z. B. ``workbench:PartDesignWorkbench``
"""
import logging
import re
import socket
import threading

log = logging.getLogger(__name__)

PREFIX = "workbench:"
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")


def parse_message(data):
    """Arbeitsbereichsname aus einem Datagramm, sonst None (fremde oder fehlerhafte Pakete werden ignoriert)."""
    try:
        text = bytes(data).decode("utf-8").strip()
    except UnicodeDecodeError:
        return None
    if not text.lower().startswith(PREFIX):
        return None
    name = text[len(PREFIX):].strip()
    return name if _NAME.match(name) else None


def short_name(name):
    """'SketcherWorkbench' -> 'Sketcher' (fuer die Kopfzeile des Displays)."""
    if name and name.endswith("Workbench") and len(name) > len("Workbench"):
        return name[:-len("Workbench")]
    return name or ""


class WorkbenchListener:
    """Hoert auf Arbeitsbereichsmeldungen und ruft ``callback(name)`` fuer jede gueltige Meldung auf."""

    def __init__(self, host, port, callback):
        self.host, self.port, self.callback = host, port, callback
        self._sock = None
        self._thread = None
        self._stop = threading.Event()

    def start(self):
        """True, wenn der Port gebunden werden konnte (sonst nur Warnung, die App laeuft weiter)."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind((self.host, self.port))
        except OSError as e:
            sock.close()
            log.warning("Arbeitsbereich-Listener nicht gestartet (%s:%s): %s", self.host, self.port, e)
            return False
        sock.settimeout(0.5)
        self._sock = sock
        self.port = sock.getsockname()[1]
        self._thread = threading.Thread(target=self._run, name="workbench", daemon=True)
        self._thread.start()
        log.info("Arbeitsbereich-Listener auf %s:%s", self.host, self.port)
        return True

    def _run(self):
        while not self._stop.is_set():
            try:
                data, _addr = self._sock.recvfrom(256)
            except socket.timeout:
                continue
            except OSError:
                break
            name = parse_message(data)
            if name is None:
                log.debug("Ungueltige Arbeitsbereichsmeldung ignoriert: %r", data[:40])
                continue
            try:
                self.callback(name)
            except Exception:
                log.exception("Arbeitsbereich-Callback fehlgeschlagen")

    def stop(self):
        self._stop.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=1.0)
