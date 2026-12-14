"""Aufruf von usbip-win2 (usbip.exe attach/detach)."""
import logging
import os
import re
import shutil
import subprocess
import sys

log = logging.getLogger(__name__)

CANDIDATES = [
    r"C:\Program Files\USBip\usbip.exe",
    r"C:\Program Files\usbip-win2\usbip.exe",
]
CREATE_NO_WINDOW = 0x08000000


def find_usbip(configured=""):
    if configured and os.path.exists(configured):
        return configured
    for p in CANDIDATES:
        if os.path.exists(p):
            return p
    return shutil.which("usbip") or shutil.which("usbip.exe")


def _run(exe, args, timeout=20):
    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = CREATE_NO_WINDOW
    r = subprocess.run([exe] + list(args), capture_output=True, text=True, timeout=timeout, **kwargs)
    out = (r.stdout + " " + r.stderr).strip()
    log.info("usbip %s -> rc=%d %s", " ".join(args), r.returncode, out)
    return r.returncode, out


def parse_port(output):
    m = re.search(r"port\s+(\d+)", output, re.IGNORECASE)
    return int(m.group(1)) if m else None


def attach(exe, host, busid):
    """Gibt (ok, port|None, meldung) zurück."""
    if not exe:
        return False, None, "usbip.exe nicht gefunden - ist usbip-win2 installiert?"
    try:
        rc, out = _run(exe, ["attach", "-r", host, "-b", busid])
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, None, str(e)
    return rc == 0, parse_port(out) if rc == 0 else None, out


def detach(exe, port=None):
    if not exe:
        return False
    try:
        if port is not None:
            rc, _ = _run(exe, ["detach", "-p", str(port)], timeout=5)
        else:
            rc, _ = _run(exe, ["detach", "--all"], timeout=5)
        return rc == 0
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("detach fehlgeschlagen: %s", e)
        return False
