"""Prueft die Adresserkennung mit echten Browsern (Windows): startet den Browser mit einer Adresse und liest sie.

    python tools/urlprobe_check.py "C:/Program Files/Mozilla Firefox/firefox.exe" https://example.org/
"""
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from spacepilot_tray.urlprobe import UrlProbe  # noqa: E402

u32 = ctypes.windll.user32


def windows_of(pids_exe):
    found = []
    cb_t = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def cb(hwnd, _):
        if not u32.IsWindowVisible(hwnd):
            return True
        n = u32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        u32.GetWindowTextW(hwnd, buf, n + 1)
        found.append((hwnd, buf.value))
        return True
    u32.EnumWindows(cb_t(cb), 0)
    return [(h, t) for h, t in found if pids_exe.lower() in t.lower()]


def dump(probe, hwnd):
    """Oberflaechenbaum ausgeben (Diagnose), Webseiteninhalt ausgelassen."""
    uia = probe._uia
    for name, walker in (("Control", uia.ControlViewWalker), ("Raw", uia.RawViewWalker)):
        print("---", name)
        stack = [(uia.ElementFromHandle(hwnd), 0)]
        n = 0
        while stack and n < 400:
            el, d = stack.pop()
            c = walker.GetFirstChildElement(el)
            kids = []
            while c and n < 400:
                n += 1
                try:
                    v = c.GetCurrentPropertyValue(30045)
                except Exception as e:
                    v = "ERR %s" % e
                print("%s%d %r id=%r cls=%r val=%r" % ("  " * d, c.CurrentControlType, c.CurrentName,
                                                       c.CurrentAutomationId, c.CurrentClassName, v), flush=True)
                if c.CurrentControlType != 50030 and d < 14:
                    kids.append((c, d + 1))
                c = walker.GetNextSiblingElement(c)
            stack.extend(reversed(kids))


def main():
    exe, url = sys.argv[1], sys.argv[2]
    marker = "Firefox" if "firefox" in exe.lower() else ("Edge" if "edge" in exe.lower() else "Chrome")
    prof = tempfile.mkdtemp()
    if marker == "Firefox":                    # Begruessungs-/Nutzungsbedingungs-Dialog unterdruecken
        with open(os.path.join(prof, "user.js"), "w") as f:
            for k, v in (("browser.preonboarding.enabled", "false"), ("browser.aboutwelcome.enabled", "false"),
                         ("trailhead.firstrun.didSeeAboutWelcome", "true"),
                         ("datareporting.policy.dataSubmissionPolicyBypassNotification", "true"),
                         ("termsofuse.bypassNotification", "true"),
                         ("browser.startup.homepage_override.mstone", '"ignore"'),
                         ("browser.shell.checkDefaultBrowser", "false")):
                f.write('user_pref("%s", %s);\n' % (k, v))
    args = [exe, "-profile", prof, "-no-remote", url] if marker == "Firefox" else \
        [exe, "--user-data-dir=" + prof, "--no-first-run", "--no-default-browser-check", url]
    proc = subprocess.Popen(args)
    try:
        probe = UrlProbe()
        for _ in range(40):
            time.sleep(1)
            wins = windows_of(marker)
            for hwnd, title in wins:
                t0 = time.time()
                v = probe.url(hwnd, title + str(time.time()))
                print("%s | %r -> %r (%.0f ms)" % (marker, title, v, (time.time() - t0) * 1000), flush=True)
                if "example" in v:
                    print("OK", marker)
                    return 0
        print("NICHT GEFUNDEN", marker)
        for hwnd, title in windows_of(marker)[:1]:
            dump(probe, hwnd)
        return 1
    finally:
        proc.kill()


if __name__ == "__main__":
    sys.exit(main())
