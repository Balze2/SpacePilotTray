"""Tastenkürzel an das Programm im Vordergrund senden (Windows SendInput).

Schreibweise: Teile mit "+" verbunden, z. B. "ctrl+z", "ctrl+shift+s", "f5", "6", "alt+f4".
"""
import sys

MODIFIERS = {"ctrl": 0x11, "strg": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B}
NAMED = {
    "esc": 0x1B, "enter": 0x0D, "return": 0x0D, "tab": 0x09, "space": 0x20, "backspace": 0x08,
    "delete": 0x2E, "del": 0x2E, "entf": 0x2E, "insert": 0x2D, "ins": 0x2D, "home": 0x24, "pos1": 0x24,
    "end": 0x23, "ende": 0x23, "pgup": 0x21, "pageup": 0x21, "pgdn": 0x22, "pagedown": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "plus": 0xBB, "minus": 0xBD,
    "comma": 0xBC, "period": 0xBE, "print": 0x2C,
}
NAMED.update({"f%d" % i: 0x6F + i for i in range(1, 25)})
NAMED.update({"num%d" % i: 0x60 + i for i in range(10)})
EXTENDED = {0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x25, 0x26, 0x27, 0x28, 0x5B}


def _vk(part):
    p = part.strip().lower()
    if p in MODIFIERS:
        return MODIFIERS[p]
    if p in NAMED:
        return NAMED[p]
    if len(p) == 1 and (p.isalpha() and p.isascii() or p.isdigit()):
        return ord(p.upper())
    raise ValueError("unbekannte Taste %r" % part)


def parse(text):
    """'ctrl+shift+s' -> ([0x11, 0x10], 0x53). Leerer Text -> ValueError."""
    if not text or not text.strip():
        raise ValueError("leeres Tastenkürzel")
    t = text.strip()
    parts = [p for p in t.split("+") if p.strip()]
    if t.endswith("++"):
        parts.append("plus")
    elif t.endswith("+"):
        raise ValueError("unvollständiges Tastenkürzel %r" % text)
    vks = [_vk(p) for p in parts]
    mods, main = vks[:-1], vks[-1]
    if main in MODIFIERS.values() and mods:
        raise ValueError("Tastenkürzel endet mit einer Modifikator-Taste: %r" % text)
    return mods, main


if sys.platform == "win32":
    import ctypes
    import ctypes.wintypes as wt

    ULONG_PTR = ctypes.c_size_t

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                    ("dwExtraInfo", ULONG_PTR)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                    ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wt.DWORD), ("u", _U)]

    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _u32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    _u32.SendInput.restype = wt.UINT
    _u32.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
    _u32.MapVirtualKeyW.restype = wt.UINT
    KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP = 0x1, 0x2

    def _event(vk, up):
        flags = (KEYEVENTF_KEYUP if up else 0) | (KEYEVENTF_EXTENDEDKEY if vk in EXTENDED else 0)
        inp = INPUT(type=1)
        inp.u.ki = KEYBDINPUT(vk, _u32.MapVirtualKeyW(vk, 0), flags, 0, 0)
        return inp

    def send(text):
        mods, main = parse(text)
        seq = [_event(m, False) for m in mods] + [_event(main, False), _event(main, True)] + \
              [_event(m, True) for m in reversed(mods)]
        arr = (INPUT * len(seq))(*seq)
        return _u32.SendInput(len(seq), arr, ctypes.sizeof(INPUT)) == len(seq)
else:
    def send(text):
        parse(text)
        return False
