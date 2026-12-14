"""Diagnose: 3Dconnexion-HID-Geräte auflisten und Reports der SpacePilot mitschneiden.

  python tools/hid_probe.py list
  python tools/hid_probe.py record [sekunden]
"""
import os
import struct
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from spacepilot_tray import hid_win  # noqa: E402

VIDS = (0x046D, 0x256F)


def devices():
    return [d for d in hid_win.enumerate_devices(usage_page=0x01, usage=0x08) if d.vid in VIDS]


def cmd_list():
    for d in devices():
        print("%s / %s  VID=%04x PID=%04x ver=%04x  In=%d Out=%d Feat=%d" %
              (d.manufacturer, d.product, d.vid, d.pid, d.version, d.in_len, d.out_len, d.feat_len))
        print("  " + d.path)


def cmd_record(seconds):
    sp = [d for d in devices() if d.pid == 0xC625]
    if not sp:
        print("Keine SpacePilot (046d:c625) gefunden.")
        return
    dev = hid_win.HidDevice(sp[0])
    t0 = time.time()
    try:
        while time.time() - t0 < seconds:
            rep = dev.read(200)
            if not rep:
                continue
            t = time.time() - t0
            if rep[0] in (1, 2):
                print("%7.2f  %s %6d %6d %6d" % ((t, "T" if rep[0] == 1 else "R") + struct.unpack_from("<3h", rep, 1)))
            elif rep[0] == 3:
                m = int.from_bytes(rep[1:4], "little") & 0x1FFFFF
                print("%7.2f  Tasten %06x %s" % (t, m, [i for i in range(21) if m >> i & 1]))
    except KeyboardInterrupt:
        pass
    finally:
        dev.close()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "record":
        cmd_record(float(sys.argv[2]) if len(sys.argv) > 2 else 60)
    else:
        cmd_list()
