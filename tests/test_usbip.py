import socket
import struct
import time

import pytest

from spacepilot_tray import usbip_device as u


def rx(s, n):
    b = b""
    while len(b) < n:
        chunk = s.recv(n - len(b))
        assert chunk, "Verbindung zu"
        b += chunk
    return b


class Client:
    def __init__(self, port):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=3)
        self.seq = 0

    def import_dev(self, busid=b"1-1"):
        self.s.sendall(struct.pack(">HHI", 0x0111, 0x8003, 0) + busid.ljust(32, b"\0"))
        hdr = rx(self.s, 8)
        ver, code, status = struct.unpack(">HHI", hdr)
        if status == 0:
            rx(self.s, 312)
        return status

    def submit(self, ep, direction, setup=b"\0" * 8, length=0, data=b""):
        self.seq += 1
        self.s.sendall(struct.pack(">IIIIIIiiiI", 1, self.seq, 0x10002, direction, ep, 0, length, 0, 0, 0)
                       + setup + data)
        return self.seq

    def unlink(self, target):
        self.seq += 1
        self.s.sendall(struct.pack(">IIIIII", 2, self.seq, 0x10002, 0, 1, target) + b"\0" * 24)
        return self.seq

    def ret(self):
        h = rx(self.s, 48)
        cmd, seq, _, _, _, status, alen = struct.unpack(">IIIIIii", h[:28])
        data = rx(self.s, alen) if cmd == 3 and alen > 0 else b""
        return cmd, seq, status, data

    def control_in(self, bmrt, breq, wval, windex, wlen):
        self.submit(0, 1, struct.pack("<BBHHH", bmrt, breq, wval, windex, wlen), wlen)
        return self.ret()


@pytest.fixture
def server():
    ev = {"led": [], "attached": 0, "detached": []}
    srv = u.UsbipServer(port=0, on_led=ev["led"].append,
                        on_attached=lambda: ev.__setitem__("attached", ev["attached"] + 1),
                        on_detached=ev["detached"].append)
    srv.start()
    yield srv, ev
    srv.stop()


def test_devlist(server):
    srv, _ = server
    s = socket.create_connection(("127.0.0.1", srv.port), timeout=3)
    s.sendall(struct.pack(">HHI", 0x0111, 0x8005, 0))
    ver, code, status, n = struct.unpack(">HHII", rx(s, 12))
    rec = rx(s, 312 + 4)
    assert (code, status, n) == (5, 0, 1)
    assert rec[288:300] == struct.pack(">III", 1, 1, 2)
    assert rec[300:304] == bytes.fromhex("046dc62b")


def test_descriptors_and_reports(server):
    srv, ev = server
    c = Client(srv.port)
    assert c.import_dev() == 0
    _, _, st, d = c.control_in(0x80, 6, 0x0100, 0, 18)
    assert st == 0 and d == u.DEVICE_DESC and d[8:12] == bytes.fromhex("6d042bc6")
    _, _, st, d = c.control_in(0x80, 6, 0x0200, 0, 9)
    assert st == 0 and len(d) == 9 and struct.unpack_from("<H", d, 2)[0] == len(u.CONFIG_DESC)
    _, _, st, d = c.control_in(0x80, 6, 0x0200, 0, 255)
    assert d == u.CONFIG_DESC
    _, _, st, d = c.control_in(0x80, 6, 0x0302, 0x409, 255)
    assert d[2:].decode("utf-16-le") == "SpaceMouse Pro"
    _, _, st, d = c.control_in(0x80, 6, 0x0600, 0, 10)
    assert st == u.EPIPE
    _, _, st, d = c.control_in(0x81, 6, 0x2200, 0, 255)
    assert d == u.REPORT_DESC
    c.submit(0, 0, struct.pack("<BBHHH", 0, 9, 1, 0, 0))
    assert c.ret()[2] == 0
    time.sleep(0.05)
    assert ev["attached"] == 1 and srv.attached
    c.submit(0, 0, struct.pack("<BBHHH", 0x21, 9, 0x0204, 0, 2), 2, b"\x04\x01")
    assert c.ret()[2] == 0
    assert ev["led"] == [True]

    # Interrupt-IN: URB wartet, bis ein Report kommt
    seq = c.submit(1, 1, length=64)
    time.sleep(0.05)
    srv.push_report(u.axes_report(1, (600, -20, 3)))
    cmd, rseq, st, d = c.ret()
    assert (cmd, rseq, st) == (3, seq, 0)
    assert struct.unpack("<B3h", d) == (1, 500, -20, 3)     # auf +/-500 begrenzt

    # Achsreports werden zusammengefasst, Tasten nicht
    srv.push_report(u.axes_report(2, (1, 1, 1)))
    srv.push_report(u.axes_report(2, (2, 2, 2)))
    srv.push_report(u.buttons_report(1 << 12))
    srv.push_report(u.buttons_report(0))
    got = []
    for _ in range(3):
        c.submit(1, 1, length=64)
        got.append(c.ret()[3])
    assert got[0] == u.axes_report(2, (2, 2, 2))
    assert got[1] == u.buttons_report(1 << 12) and got[2] == u.buttons_report(0)

    # UNLINK eines wartenden URBs
    seq = c.submit(1, 1, length=64)
    time.sleep(0.05)
    useq = c.unlink(seq)
    cmd, rseq, st, _ = c.ret()
    assert (cmd, rseq, st) == (4, useq, u.ECONNRESET)

    c.s.close()
    time.sleep(0.2)
    assert ev["detached"] == [False] and not srv.attached


def test_wrong_busid_rejected(server):
    srv, _ = server
    c = Client(srv.port)
    assert c.import_dev(b"9-9") != 0


def test_reconnect_after_close(server):
    srv, _ = server
    a = Client(srv.port)
    assert a.import_dev() == 0
    b = Client(srv.port)
    # zweiter Import wartet, bis der erste getrennt ist -> eigener Thread wäre nötig;
    # der Server bedient Verbindungen nacheinander, daher hier nur Verbindungsaufbau prüfen
    a.s.close()
    time.sleep(0.2)
    assert b.import_dev() == 0


def test_report_helpers():
    assert u.buttons_report(0xFFFFFFFFFF) == b"\x03\xff\xff\xff\xff"
    assert len(u.axes_report(1, (0.4, -0.6, 499.6))) == 7
