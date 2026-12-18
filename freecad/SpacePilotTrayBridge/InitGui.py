# SpacePilotTrayBridge - meldet den aktiven FreeCAD-Arbeitsbereich an SpacePilotTray.
#
# Installation: Ordner "SpacePilotTrayBridge" in den Mod-Ordner von FreeCAD kopieren und FreeCAD neu starten.
# Den Mod-Ordner zeigt die Python-Konsole mit:  import os; print(os.path.join(App.getUserAppDataDir(), "Mod"))
#
# Gesendet wird ein UDP-Datagramm "workbench:<Name>" an 127.0.0.1:3241, bei jedem Wechsel und alle 5 s als
# Lebenszeichen. <Name> ist der Name, unter dem FreeCAD den Arbeitsbereich registriert hat (z. B.
# "SketcherWorkbench"); es ist dieselbe ID, die FreeCAD an 3DxWare als "commands.activeSet" uebergibt und
# die in FreeCAD_Navlib.xml als ButtonBank-ID steht.
#
# Hinweis: FreeCAD fuehrt InitGui.py innerhalb einer Funktion aus. Imports und Konstanten auf Dateiebene waeren
# fuer die Klasse darin nicht sichtbar (NameError). Darum steht der gesamte Code in _spacepilot_tray_bridge_start().


def _spacepilot_tray_bridge_start():
    import socket

    import FreeCAD
    import FreeCADGui as Gui

    try:
        from PySide import QtCore
    except ImportError:  # ohne PySide-Shim
        try:
            from PySide6 import QtCore
        except ImportError:
            from PySide2 import QtCore

    HOST = "127.0.0.1"
    PORT = 3241              # muss zu "workbench.port" in %APPDATA%\SpacePilotTray\config.json passen
    POLL_MS = 100            # Abfrage des aktiven Arbeitsbereichs (billig: nur ein Funktionsaufruf)
    HEARTBEAT_S = 5          # erneut senden, auch ohne Wechsel (TTL im Tray: 20 s)

    if getattr(Gui, "_spacepilot_tray_bridge", None) is not None:
        return               # laeuft bereits (z. B. von Hand zusaetzlich gestartet)

    def workbench_name():
        """Registrierter Name des aktiven Arbeitsbereichs oder None."""
        wb = Gui.activeWorkbench()
        if wb is None:
            return None
        candidates = [type(wb).__name__]
        try:
            candidates.append(str(wb.name()))
        except Exception:
            pass
        try:
            known = set(Gui.listWorkbenches().keys())
        except Exception:
            known = set()
        for c in candidates:
            if c in known:
                return c
        return candidates[0]

    class Bridge(object):
        def __init__(self):
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._last = None
            self._ticks = 0
            self._timer = QtCore.QTimer()
            self._timer.setInterval(POLL_MS)
            self._timer.timeout.connect(self._tick)
            self._timer.start()

        def _tick(self):
            try:
                name = workbench_name()
            except Exception:
                return
            if not name or name == "NoneWorkbench":
                return
            self._ticks += 1
            if name != self._last or self._ticks * POLL_MS >= HEARTBEAT_S * 1000:
                if name != self._last:
                    FreeCAD.Console.PrintLog("SpacePilotTrayBridge: workbench %s\n" % name)
                self._send(name)
                self._last = name
                self._ticks = 0

        def _send(self, name):
            try:
                self._sock.sendto(("workbench:" + name).encode("utf-8"), (HOST, PORT))
            except OSError:
                pass         # Tray laeuft nicht - ist in Ordnung

    # Referenz festhalten, sonst wird der Timer vom Garbage Collector entfernt
    Gui._spacepilot_tray_bridge = Bridge()
    FreeCAD.Console.PrintLog("SpacePilotTrayBridge: gestartet (UDP %s:%d)\n" % (HOST, PORT))


try:
    _spacepilot_tray_bridge_start()
except Exception as _e:
    import FreeCAD as _FreeCAD
    _FreeCAD.Console.PrintError("SpacePilotTrayBridge: Start fehlgeschlagen: %s\n" % _e)
