"""Kleine Windows-Helfer: aktives Programm, Einzelinstanz, Meldungsfenster, Autostart."""
import os
import sys

IS_WINDOWS = sys.platform == "win32"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "SpacePilotTray"

if IS_WINDOWS:
    import ctypes
    import ctypes.wintypes as wt

    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _u32.GetForegroundWindow.restype = wt.HWND
    _u32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    _u32.GetWindowTextLengthW.argtypes = [wt.HWND]
    _u32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    _u32.MessageBoxW.argtypes = [wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.UINT]
    _k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    _k32.OpenProcess.restype = wt.HANDLE
    _k32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    _k32.QueryFullProcessImageNameW.restype = wt.BOOL
    _k32.CloseHandle.argtypes = [wt.HANDLE]
    _k32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
    _k32.CreateMutexW.restype = wt.HANDLE
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    ERROR_ALREADY_EXISTS = 183


def foreground_exe():
    """Dateiname (klein) des Programms im Vordergrund, z. B. 'freecad.exe', sonst None."""
    return foreground_window()[0]


def foreground_window():
    """(Prozessname klein, Fenstertitel, Fensterhandle) des Vordergrundfensters, sonst (None, "", None)."""
    if not IS_WINDOWS:
        return None, "", None
    hwnd = _u32.GetForegroundWindow()
    if not hwnd:
        return None, "", None
    return _exe_of(hwnd), _title_of(hwnd), hwnd


def _title_of(hwnd):
    n = _u32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    _u32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _exe_of(hwnd):
    pid = wt.DWORD(0)
    _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return None
    h = _k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wt.DWORD(len(buf))
        if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return os.path.basename(buf.value).lower()
        return None
    finally:
        _k32.CloseHandle(h)


_mutex = None


def acquire_single_instance(name="Local\\SpacePilotTray"):
    """True, wenn diese Instanz die einzige ist."""
    global _mutex
    if not IS_WINDOWS:
        return True
    _mutex = _k32.CreateMutexW(None, False, name)
    return ctypes.get_last_error() != ERROR_ALREADY_EXISTS


def message_box(text, title="SpacePilot Tray", error=False):
    if IS_WINDOWS:
        _u32.MessageBoxW(None, text, title, 0x10 if error else 0x40)
    else:
        print("%s: %s" % (title, text))


def launch_command():
    """Befehlszeile, mit der die App beim Anmelden gestartet wird."""
    if getattr(sys, "frozen", False):
        return '"%s"' % sys.executable
    pyw = sys.executable
    if pyw.lower().endswith("python.exe"):
        cand = pyw[:-len("python.exe")] + "pythonw.exe"
        if os.path.exists(cand):
            pyw = cand
    src = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return '"%s" -c "import sys; sys.path.insert(0, r\'%s\'); from spacepilot_tray.app import main; main()"' % (pyw, src)


def autostart_enabled():
    if not IS_WINDOWS:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_VALUE)
            return True
    except OSError:
        return False


def set_autostart(enabled):
    if not IS_WINDOWS:
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, RUN_VALUE, 0, winreg.REG_SZ, launch_command())
        else:
            try:
                winreg.DeleteValue(k, RUN_VALUE)
            except FileNotFoundError:
                pass


def open_file(path):
    if IS_WINDOWS:
        os.startfile(path)
