"""Arbeitsbereichsmeldung von Hand an SpacePilotTray senden (Test ohne FreeCAD).

    python tools/send_workbench.py SketcherWorkbench
    python tools/send_workbench.py PartDesignWorkbench --port 3241

Das Display muss auf FreeCAD im Vordergrund stehen (oder in config.json "workbench.apps" anpassen).
"""
import argparse
import socket

p = argparse.ArgumentParser()
p.add_argument("name", help="z. B. SketcherWorkbench, PartDesignWorkbench, DraftWorkbench")
p.add_argument("--host", default="127.0.0.1")
p.add_argument("--port", type=int, default=3241)
a = p.parse_args()
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
    s.sendto(("workbench:" + a.name).encode("utf-8"), (a.host, a.port))
print("gesendet: workbench:%s -> %s:%d" % (a.name, a.host, a.port))
