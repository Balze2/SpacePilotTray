"""Emulierte SpaceMouse Pro (046d:c62b) als USB/IP-Server (Protokollversion 1.1.1).

usbip-win2 verbindet sich als Client (usbip attach -r 127.0.0.1 -b 1-1) und sieht
dann ein echtes USB-HID-Gerät. Der Server beantwortet Control-Transfers auf EP0
und liefert Input-Reports auf dem Interrupt-Endpunkt 0x81.
"""
import collections
import logging
import socket
import struct
import threading

log = logging.getLogger(__name__)

VID, PID, BCD_DEVICE = 0x046D, 0xC62B, 0x0434
STRINGS = {1: "3Dconnexion", 2: "SpaceMouse Pro", 3: "SP1EMU0001"}
AXIS_LIMIT = 500

REPORT_DESC = bytes([
    0x05, 0x01, 0x09, 0x08, 0xA1, 0x01,               # Generic Desktop / Multi-axis Controller
      0xA1, 0x00, 0x85, 0x01,                          #  Report 1: Translation
        0x16, 0x0C, 0xFE, 0x26, 0xF4, 0x01,            #   Logical -500..500
        0x36, 0x00, 0x80, 0x46, 0xFF, 0x7F,            #   Physical -32768..32767
        0x09, 0x30, 0x09, 0x31, 0x09, 0x32,            #   X Y Z
        0x75, 0x10, 0x95, 0x03, 0x81, 0x02,
      0xC0,
      0xA1, 0x00, 0x85, 0x02,                          #  Report 2: Rotation
        0x16, 0x0C, 0xFE, 0x26, 0xF4, 0x01,
        0x36, 0x00, 0x80, 0x46, 0xFF, 0x7F,
        0x09, 0x33, 0x09, 0x34, 0x09, 0x35,            #   Rx Ry Rz
        0x75, 0x10, 0x95, 0x03, 0x81, 0x02,
      0xC0,
      0xA1, 0x00, 0x85, 0x03,                          #  Report 3: 32 Tasten
        0x05, 0x09, 0x19, 0x01, 0x29, 0x20,
        0x15, 0x00, 0x25, 0x01, 0x35, 0x00, 0x45, 0x01,
        0x75, 0x01, 0x95, 0x20, 0x81, 0x02,
      0xC0,
      0xA1, 0x02, 0x85, 0x04,                          #  Report 4: LED (Output)
        0x05, 0x08, 0x09, 0x4B,
        0x15, 0x00, 0x25, 0x01, 0x95, 0x01, 0x75, 0x01, 0x91, 0x02,
        0x95, 0x01, 0x75, 0x07, 0x91, 0x03,
      0xC0,
    0xC0,
])

DEVICE_DESC = struct.pack("<BBHBBBBHHHBBBB", 18, 1, 0x0200, 0, 0, 0, 64, VID, PID, BCD_DEVICE, 1, 2, 3, 1)
HID_DESC = struct.pack("<BBHBBBH", 9, 0x21, 0x0111, 0, 1, 0x22, len(REPORT_DESC))
_IFACE = struct.pack("<BBBBBBBBB", 9, 4, 0, 0, 1, 3, 0, 0, 0)
_EP = struct.pack("<BBBBHB", 7, 5, 0x81, 3, 64, 1)
CONFIG_DESC = struct.pack("<BBHBBBBB", 9, 2, 9 + len(_IFACE + HID_DESC + _EP), 1, 1, 0, 0x80, 50) + _IFACE + HID_DESC + _EP


def string_desc(idx):
    if idx == 0:
        return bytes([4, 3, 0x09, 0x04])
    s = STRINGS.get(idx)
    if s is None:
        return None
    b = s.encode("utf-16-le")
    return bytes([2 + len(b), 3]) + b


def axes_report(report_id, values):
    v = [max(-AXIS_LIMIT, min(AXIS_LIMIT, int(round(a)))) for a in values]
    return struct.pack("<B3h", report_id, *v)


def buttons_report(mask):
    return bytes([3]) + struct.pack("<I", mask & 0xFFFFFFFF)


# ------------------------------------------------------------------ USB/IP-Konstanten
USBIP_VERSION = 0x0111
OP_REQ_DEVLIST, OP_REP_DEVLIST = 0x8005, 0x0005
OP_REQ_IMPORT, OP_REP_IMPORT = 0x8003, 0x0003
CMD_SUBMIT, CMD_UNLINK, RET_SUBMIT, RET_UNLINK = 1, 2, 3, 4
EPIPE, ECONNRESET = -32, -104
SPEED_FULL = 2


def _recv_exact(conn, n):
    buf = b""
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("Verbindung geschlossen")
        buf += chunk
    return buf


class UsbipServer:
    """USB/IP-Server mit genau einem exportierten Gerät.

    Callbacks (optional, werden aus Server-Threads aufgerufen):
      on_led(bool)           LED-Befehl des Treibers (Output-Report 4)
      on_attached()          Host hat das Gerät konfiguriert (SET_CONFIGURATION)
      on_detached(expected)  Verbindung zum Host beendet
    """

    def __init__(self, host="127.0.0.1", port=3240, busid="1-1",
                 on_led=None, on_attached=None, on_detached=None):
        self.host, self.port, self.busid = host, port, busid.encode()
        self.on_led, self.on_attached, self.on_detached = on_led, on_attached, on_detached
        self._srv = None
        self._conn = None
        self._wlock = threading.Lock()
        self._lock = threading.Lock()
        self._pending = collections.deque()      # (seqnum, maxlen) offener Interrupt-IN-URBs
        self._reports = collections.deque()
        self._configured = False
        self._stopping = False
        self.attached = False
        self.thread = None

    # ---------------- öffentlich
    def start(self):
        self._srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):           # Windows: Port nicht doppelt belegen
            self._srv.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            self._srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._srv.bind((self.host, self.port))
        self.port = self._srv.getsockname()[1]
        self._srv.listen(2)
        self.thread = threading.Thread(target=self._serve, name="usbip-server", daemon=True)
        self.thread.start()
        log.info("USB/IP-Server lauscht auf %s:%d (busid %s)", self.host, self.port, self.busid.decode())

    def stop(self):
        self._stopping = True
        for s in (self._conn, self._srv):
            if s is not None:
                try:
                    s.close()
                except OSError:
                    pass

    def push_report(self, rep):
        """Input-Report einreihen. Achs-Reports gleicher ID werden zusammengefasst."""
        if not self.attached:
            return
        with self._lock:
            rid = rep[0]
            if rid in (1, 2):
                for i, r in enumerate(self._reports):
                    if r[0] == rid:
                        self._reports[i] = rep
                        break
                else:
                    self._reports.append(rep)
            else:
                self._reports.append(rep)
            while len(self._reports) > 64:
                self._reports.popleft()
        self._flush()

    # ---------------- intern
    def _flush(self):
        while True:
            with self._lock:
                if not (self._pending and self._reports and self._conn):
                    return
                seq, maxlen = self._pending.popleft()
                rep = self._reports.popleft()
            self._ret_submit(seq, 0, rep[:maxlen])

    def _send(self, data):
        with self._wlock:
            conn = self._conn
            if conn is not None:
                try:
                    conn.sendall(data)
                except OSError as e:
                    log.debug("Senden fehlgeschlagen: %s", e)

    def _ret_submit(self, seq, status, data=b""):
        self._send(struct.pack(">IIIIIiiiii", RET_SUBMIT, seq, 0, 0, 0, status, len(data), 0, 0, 0)
                   + b"\x00" * 8 + data)

    def _dev_record(self):
        path = b"/sys/devices/platform/spacepilot-tray/usb1/" + self.busid
        return (struct.pack(">256s32sIII", path, self.busid, 1, 1, SPEED_FULL) +
                struct.pack(">HHHBBBBBB", VID, PID, BCD_DEVICE, 0, 0, 0, 1, 1, 1))

    def _serve(self):
        while not self._stopping:
            try:
                conn, addr = self._srv.accept()
            except OSError:
                break
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            log.debug("Verbindung von %s:%d", *addr)
            try:
                self._handle(conn)
            except (ConnectionError, OSError) as e:
                log.info("Verbindung zum Host beendet: %s", e)
            finally:
                with self._lock:
                    owned = self._conn is conn
                    if owned:
                        self._conn = None
                        self._pending.clear()
                        self._reports.clear()
                try:
                    conn.close()
                except OSError:
                    pass
                if owned:
                    was = self.attached
                    self.attached = False
                    self._configured = False
                    if was and self.on_detached:
                        self.on_detached(self._stopping)

    def _handle(self, conn):
        version, code, _status = struct.unpack(">HHI", _recv_exact(conn, 8))
        if code == OP_REQ_DEVLIST:
            log.debug("OP_REQ_DEVLIST")
            conn.sendall(struct.pack(">HHII", USBIP_VERSION, OP_REP_DEVLIST, 0, 1) + self._dev_record()
                         + struct.pack(">BBBB", 3, 0, 0, 0))
            return False
        if code != OP_REQ_IMPORT:
            log.warning("Unbekannte USB/IP-Operation %#06x", code)
            return False
        busid = _recv_exact(conn, 32).rstrip(b"\x00")
        if busid != self.busid:
            log.warning("Import für unbekannte busid %r abgelehnt", busid)
            conn.sendall(struct.pack(">HHI", USBIP_VERSION, OP_REP_IMPORT, 1))
            return False
        with self._lock:
            if self._conn is not None:
                log.warning("Gerät ist bereits importiert - zweiter Import abgelehnt")
                conn.sendall(struct.pack(">HHI", USBIP_VERSION, OP_REP_IMPORT, 1))
                return False
            self._conn = conn
        conn.sendall(struct.pack(">HHI", USBIP_VERSION, OP_REP_IMPORT, 0) + self._dev_record())
        log.info("Gerät importiert (Protokoll %#06x)", version)
        self.attached = True
        while True:
            hdr = _recv_exact(conn, 48)
            cmd, seq, _devid, direction, ep = struct.unpack(">IIIII", hdr[:20])
            if cmd == CMD_SUBMIT:
                _flags, buflen, _sf, _np, _iv = struct.unpack(">IiiiI", hdr[20:40])
                data = _recv_exact(conn, buflen) if (direction == 0 and buflen > 0) else b""
                if ep == 0:
                    self._control(seq, direction, hdr[40:48], buflen, data)
                elif direction == 1 and ep == 1:
                    with self._lock:
                        self._pending.append((seq, buflen))
                    self._flush()
                else:
                    log.debug("SUBMIT ep=%d dir=%d -> STALL", ep, direction)
                    self._ret_submit(seq, EPIPE)
            elif cmd == CMD_UNLINK:
                (target,) = struct.unpack(">I", hdr[20:24])
                found = False
                with self._lock:
                    for item in list(self._pending):
                        if item[0] == target:
                            self._pending.remove(item)
                            found = True
                self._send(struct.pack(">IIIIIi", RET_UNLINK, seq, 0, 0, 0, ECONNRESET if found else 0)
                           + b"\x00" * 24)
            else:
                raise ConnectionError("unbekanntes USB/IP-Kommando %#x" % cmd)

    def _control(self, seq, direction, setup, buflen, data):
        bmrt, breq, wval, _widx, wlen = struct.unpack("<BBHHH", setup)
        dtype, didx = wval >> 8, wval & 0xFF
        reply = None
        if bmrt == 0x80 and breq == 6:
            if dtype == 1:
                reply = DEVICE_DESC
            elif dtype == 2:
                reply = CONFIG_DESC
            elif dtype == 3:
                reply = string_desc(didx)
        elif bmrt == 0x81 and breq == 6:
            if dtype == 0x22:
                reply = REPORT_DESC
            elif dtype == 0x21:
                reply = HID_DESC
        elif bmrt in (0x80, 0x81, 0x82) and breq == 0:
            reply = b"\x00\x00"                                   # GET_STATUS
        elif bmrt == 0x80 and breq == 8:
            reply = b"\x01"                                       # GET_CONFIGURATION
        elif bmrt == 0x00 and breq == 9:                          # SET_CONFIGURATION
            reply = b""
            if not self._configured:
                self._configured = True
                log.info("Host hat das Gerät konfiguriert")
                if self.on_attached:
                    self.on_attached()
        elif (bmrt, breq) in ((0x01, 11), (0x21, 0x0A), (0x21, 0x0B), (0x00, 1), (0x00, 3), (0x02, 1), (0x02, 3)):
            reply = b""                                           # SET_INTERFACE/IDLE/PROTOCOL, Features
        elif bmrt == 0x21 and breq == 0x09:                       # SET_REPORT
            reply = b""
            rid = wval & 0xFF
            if rid == 4 and len(data) >= 2 and self.on_led:
                self.on_led(bool(data[1] & 1))
            else:
                log.debug("SET_REPORT ID %d: %s", rid, data.hex(" "))
        elif bmrt == 0xA1 and breq == 0x01:                       # GET_REPORT
            rid = wval & 0xFF
            reply = bytes([rid]) + b"\x00" * max(0, wlen - 1)
            log.debug("GET_REPORT Typ %d ID %d -> Nullen", wval >> 8, rid)

        if reply is None:
            log.debug("EP0 bmRequestType=%#04x bRequest=%#04x wValue=%#06x -> STALL", bmrt, breq, wval)
            self._ret_submit(seq, EPIPE)
        elif direction == 1:
            self._ret_submit(seq, 0, reply[:min(wlen, buflen)])
        else:
            self._ret_submit(seq, 0)
