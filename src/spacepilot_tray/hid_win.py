"""Minimaler HID-Zugriff unter Windows, nur mit ctypes (keine Zusatzpakete).

Funktionen:
  enumerate_devices()  -> Liste von DeviceInfo
  HidDevice(path)      -> read(timeout_ms), set_feature(data), set_output(data), close()

Auf anderen Betriebssystemen ist das Modul importierbar, die Funktionen
werfen dann aber HidUnavailable.
"""
import sys
from dataclasses import dataclass


class HidUnavailable(RuntimeError):
    pass


class DeviceGone(IOError):
    """Das Gerät wurde abgezogen oder ist nicht mehr erreichbar."""


@dataclass
class DeviceInfo:
    path: str
    vid: int
    pid: int
    version: int
    product: str
    manufacturer: str
    usage_page: int
    usage: int
    in_len: int
    out_len: int
    feat_len: int


IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    import ctypes
    import ctypes.wintypes as wt

    _setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
    _hid = ctypes.WinDLL("hid", use_last_error=True)
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    HANDLE = ctypes.c_void_p
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD), ("Data4", ctypes.c_ubyte * 8)]

    class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("InterfaceClassGuid", GUID), ("Flags", wt.DWORD),
                    ("Reserved", ctypes.c_size_t)]

    class HIDD_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("Size", wt.ULONG), ("VendorID", wt.USHORT), ("ProductID", wt.USHORT),
                    ("VersionNumber", wt.USHORT)]

    class HIDP_CAPS(ctypes.Structure):
        _fields_ = [("Usage", wt.USHORT), ("UsagePage", wt.USHORT),
                    ("InputReportByteLength", wt.USHORT), ("OutputReportByteLength", wt.USHORT),
                    ("FeatureReportByteLength", wt.USHORT), ("Reserved", wt.USHORT * 17),
                    ("NumberLinkCollectionNodes", wt.USHORT),
                    ("NumberInputButtonCaps", wt.USHORT), ("NumberInputValueCaps", wt.USHORT),
                    ("NumberInputDataIndices", wt.USHORT),
                    ("NumberOutputButtonCaps", wt.USHORT), ("NumberOutputValueCaps", wt.USHORT),
                    ("NumberOutputDataIndices", wt.USHORT),
                    ("NumberFeatureButtonCaps", wt.USHORT), ("NumberFeatureValueCaps", wt.USHORT),
                    ("NumberFeatureDataIndices", wt.USHORT)]

    class OVERLAPPED(ctypes.Structure):
        _fields_ = [("Internal", ctypes.c_size_t), ("InternalHigh", ctypes.c_size_t),
                    ("Offset", wt.DWORD), ("OffsetHigh", wt.DWORD), ("hEvent", HANDLE)]

    _hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
    _hid.HidD_GetAttributes.argtypes = [HANDLE, ctypes.POINTER(HIDD_ATTRIBUTES)]
    _hid.HidD_GetAttributes.restype = wt.BOOLEAN
    for _fn in ("HidD_GetProductString", "HidD_GetManufacturerString"):
        getattr(_hid, _fn).argtypes = [HANDLE, ctypes.c_void_p, wt.ULONG]
        getattr(_hid, _fn).restype = wt.BOOLEAN
    for _fn in ("HidD_SetFeature", "HidD_SetOutputReport"):
        getattr(_hid, _fn).argtypes = [HANDLE, ctypes.c_void_p, wt.ULONG]
        getattr(_hid, _fn).restype = wt.BOOLEAN
    _hid.HidD_GetPreparsedData.argtypes = [HANDLE, ctypes.POINTER(ctypes.c_void_p)]
    _hid.HidD_GetPreparsedData.restype = wt.BOOLEAN
    _hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
    _hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
    _hid.HidP_GetCaps.restype = ctypes.c_long

    _setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wt.LPCWSTR, wt.HWND, wt.DWORD]
    _setupapi.SetupDiGetClassDevsW.restype = HANDLE
    _setupapi.SetupDiEnumDeviceInterfaces.argtypes = [HANDLE, ctypes.c_void_p, ctypes.POINTER(GUID), wt.DWORD,
                                                       ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
    _setupapi.SetupDiEnumDeviceInterfaces.restype = wt.BOOL
    _setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [HANDLE, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
                                                            ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD),
                                                            ctypes.c_void_p]
    _setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wt.BOOL
    _setupapi.SetupDiDestroyDeviceInfoList.argtypes = [HANDLE]

    _k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, HANDLE]
    _k32.CreateFileW.restype = HANDLE
    _k32.CloseHandle.argtypes = [HANDLE]
    _k32.ReadFile.argtypes = [HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD),
                              ctypes.POINTER(OVERLAPPED)]
    _k32.ReadFile.restype = wt.BOOL
    _k32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
    _k32.CreateEventW.restype = HANDLE
    _k32.WaitForSingleObject.argtypes = [HANDLE, wt.DWORD]
    _k32.WaitForSingleObject.restype = wt.DWORD
    _k32.GetOverlappedResult.argtypes = [HANDLE, ctypes.POINTER(OVERLAPPED), ctypes.POINTER(wt.DWORD), wt.BOOL]
    _k32.GetOverlappedResult.restype = wt.BOOL
    _k32.CancelIoEx.argtypes = [HANDLE, ctypes.POINTER(OVERLAPPED)]
    _k32.CancelIoEx.restype = wt.BOOL
    _k32.ResetEvent.argtypes = [HANDLE]
    _k32.DeviceIoControl.argtypes = [HANDLE, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD,
                                     ctypes.POINTER(wt.DWORD), ctypes.POINTER(OVERLAPPED)]
    _k32.DeviceIoControl.restype = wt.BOOL
    IOCTL_HID_SET_FEATURE = 0x000B0191

    DIGCF_PRESENT, DIGCF_DEVICEINTERFACE = 0x2, 0x10
    GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
    FILE_SHARE_RW, OPEN_EXISTING, FILE_FLAG_OVERLAPPED = 0x3, 3, 0x40000000
    ERROR_IO_PENDING, WAIT_OBJECT_0, WAIT_TIMEOUT = 997, 0, 0x102


def _require_windows():
    if not IS_WINDOWS:
        raise HidUnavailable("HID-Zugriff ist nur unter Windows implementiert")


def _enum_paths():
    g = GUID()
    _hid.HidD_GetHidGuid(ctypes.byref(g))
    hinfo = _setupapi.SetupDiGetClassDevsW(ctypes.byref(g), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if hinfo in (None, INVALID_HANDLE_VALUE):
        return
    try:
        i = 0
        while True:
            d = SP_DEVICE_INTERFACE_DATA()
            d.cbSize = ctypes.sizeof(d)
            if not _setupapi.SetupDiEnumDeviceInterfaces(hinfo, None, ctypes.byref(g), i, ctypes.byref(d)):
                break
            i += 1
            need = wt.DWORD(0)
            _setupapi.SetupDiGetDeviceInterfaceDetailW(hinfo, ctypes.byref(d), None, 0, ctypes.byref(need), None)
            if need.value < 8:
                continue
            buf = ctypes.create_string_buffer(need.value)
            # cbSize der DETAIL_DATA-Struktur: 8 unter 64 Bit, 6 unter 32 Bit
            ctypes.cast(buf, ctypes.POINTER(wt.DWORD))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if _setupapi.SetupDiGetDeviceInterfaceDetailW(hinfo, ctypes.byref(d), buf, need, None, None):
                yield ctypes.wstring_at(ctypes.addressof(buf) + 4)
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(hinfo)


def _query(path):
    h = _k32.CreateFileW(path, 0, FILE_SHARE_RW, None, OPEN_EXISTING, 0, None)
    if h in (None, INVALID_HANDLE_VALUE):
        return None
    try:
        a = HIDD_ATTRIBUTES()
        a.Size = ctypes.sizeof(a)
        if not _hid.HidD_GetAttributes(h, ctypes.byref(a)):
            return None
        s = ctypes.create_unicode_buffer(128)
        prod = s.value if _hid.HidD_GetProductString(h, s, ctypes.sizeof(s)) else ""
        s2 = ctypes.create_unicode_buffer(128)
        manu = s2.value if _hid.HidD_GetManufacturerString(h, s2, ctypes.sizeof(s2)) else ""
        caps = HIDP_CAPS()
        pp = ctypes.c_void_p()
        if _hid.HidD_GetPreparsedData(h, ctypes.byref(pp)):
            _hid.HidP_GetCaps(pp, ctypes.byref(caps))
            _hid.HidD_FreePreparsedData(pp)
        return DeviceInfo(path, a.VendorID, a.ProductID, a.VersionNumber, prod, manu,
                          caps.UsagePage, caps.Usage, caps.InputReportByteLength,
                          caps.OutputReportByteLength, caps.FeatureReportByteLength)
    finally:
        _k32.CloseHandle(h)


def enumerate_devices(vid=None, pid=None, usage_page=None, usage=None):
    """Alle passenden HID-Geräte (Filter optional)."""
    _require_windows()
    out = []
    for p in _enum_paths():
        info = _query(p)
        if info is None:
            continue
        if vid is not None and info.vid != vid:
            continue
        if pid is not None and info.pid != pid:
            continue
        if usage_page is not None and info.usage_page != usage_page:
            continue
        if usage is not None and info.usage != usage:
            continue
        out.append(info)
    return out


class HidDevice:
    """Offenes HID-Gerät: ein überlappter Handle zum Lesen, ein synchroner für Feature/Output."""

    def __init__(self, info: DeviceInfo):
        _require_windows()
        self.info = info
        self._rh = _k32.CreateFileW(info.path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_RW, None,
                                    OPEN_EXISTING, FILE_FLAG_OVERLAPPED, None)
        if self._rh in (None, INVALID_HANDLE_VALUE):
            raise DeviceGone("Öffnen (Lesen) fehlgeschlagen, Fehler %d" % ctypes.get_last_error())
        self._wh = _k32.CreateFileW(info.path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_RW, None,
                                    OPEN_EXISTING, 0, None)
        if self._wh in (None, INVALID_HANDLE_VALUE):
            err = ctypes.get_last_error()
            _k32.CloseHandle(self._rh)
            raise DeviceGone("Öffnen (Schreiben) fehlgeschlagen, Fehler %d" % err)
        # dritter, überlappter Handle für gepipelte Feature-Reports (Display)
        self._ph = _k32.CreateFileW(info.path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_RW, None,
                                    OPEN_EXISTING, FILE_FLAG_OVERLAPPED, None)
        self._event = _k32.CreateEventW(None, True, False, None)
        self._buf = ctypes.create_string_buffer(max(info.in_len, 1))
        self._ov = OVERLAPPED()
        self._got = wt.DWORD(0)
        self._pending = False
        self._closed = False

    def read(self, timeout_ms=200):
        """Liefert einen Input-Report (inkl. Report-ID) oder None bei Zeitüberschreitung."""
        if self._closed:
            raise DeviceGone("geschlossen")
        if not self._pending:
            self._ov = OVERLAPPED()
            self._ov.hEvent = self._event
            _k32.ResetEvent(self._event)
            ok = _k32.ReadFile(self._rh, self._buf, self.info.in_len, ctypes.byref(self._got), ctypes.byref(self._ov))
            if not ok:
                err = ctypes.get_last_error()
                if err != ERROR_IO_PENDING:
                    raise DeviceGone("ReadFile-Fehler %d" % err)
            self._pending = True
        r = _k32.WaitForSingleObject(self._event, timeout_ms)
        if r == WAIT_TIMEOUT:
            return None
        if r != WAIT_OBJECT_0:
            raise DeviceGone("WaitForSingleObject-Fehler %d" % ctypes.get_last_error())
        self._pending = False
        if not _k32.GetOverlappedResult(self._rh, ctypes.byref(self._ov), ctypes.byref(self._got), False):
            raise DeviceGone("GetOverlappedResult-Fehler %d" % ctypes.get_last_error())
        return self._buf.raw[:self._got.value]

    def _padded(self, data, length):
        data = bytes(data)[:length]
        return (ctypes.c_ubyte * length)(*(list(data) + [0] * (length - len(data))))

    def set_feature(self, data):
        n = self.info.feat_len
        if not _hid.HidD_SetFeature(self._wh, self._padded(data, n), n):
            raise DeviceGone("HidD_SetFeature-Fehler %d" % ctypes.get_last_error())

    def set_features_pipelined(self, reports, depth=8):
        """Mehrere Feature-Reports mit bis zu `depth` gleichzeitig offenen Anfragen senden.

        Die Anfragen werden in Reihenfolge gestellt und in Reihenfolge abgewartet. Ob das Gerät/der
        Treiber dadurch schneller wird, misst `SpacePilotTray --lcd-bench`.
        """
        if self._ph in (None, INVALID_HANDLE_VALUE):
            for r in reports:
                self.set_feature(r)
            return
        n = self.info.feat_len
        pending = []                       # (overlapped, event, buffer, transferred)
        try:
            for r in reports:
                if len(pending) >= depth:
                    self._finish(pending.pop(0))
                buf = self._padded(r, n)
                ev = _k32.CreateEventW(None, True, False, None)
                ov = OVERLAPPED()
                ov.hEvent = ev
                got = wt.DWORD(0)
                ok = _k32.DeviceIoControl(self._ph, IOCTL_HID_SET_FEATURE, buf, n, None, 0,
                                          ctypes.byref(got), ctypes.byref(ov))
                if not ok and ctypes.get_last_error() != ERROR_IO_PENDING:
                    err = ctypes.get_last_error()
                    _k32.CloseHandle(ev)
                    raise DeviceGone("IOCTL_HID_SET_FEATURE-Fehler %d" % err)
                pending.append((ov, ev, buf, got))
            while pending:
                self._finish(pending.pop(0))
        finally:
            for ov, ev, buf, got in pending:            # nur bei Fehlern übrig
                _k32.CancelIoEx(self._ph, ctypes.byref(ov))
                _k32.WaitForSingleObject(ev, 1000)
                _k32.CloseHandle(ev)

    def _finish(self, item):
        ov, ev, buf, got = item
        try:
            if _k32.WaitForSingleObject(ev, 2000) != WAIT_OBJECT_0:
                raise DeviceGone("Feature-Report: Zeitüberschreitung")
            if not _k32.GetOverlappedResult(self._ph, ctypes.byref(ov), ctypes.byref(got), False):
                raise DeviceGone("Feature-Report-Fehler %d" % ctypes.get_last_error())
        finally:
            _k32.CloseHandle(ev)

    def set_output(self, data):
        n = self.info.out_len
        if not _hid.HidD_SetOutputReport(self._wh, self._padded(data, n), n):
            raise DeviceGone("HidD_SetOutputReport-Fehler %d" % ctypes.get_last_error())

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._pending:
            _k32.CancelIoEx(self._rh, ctypes.byref(self._ov))
            # auf das Ende der abgebrochenen Operation warten, bevor der Puffer frei wird
            _k32.WaitForSingleObject(self._event, 1000)
            self._pending = False
        for h in (self._rh, self._wh, self._ph, self._event):
            if h not in (None, INVALID_HANDLE_VALUE):
                _k32.CloseHandle(h)
