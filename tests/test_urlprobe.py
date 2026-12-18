from spacepilot_tray.urlprobe import UrlProbe


def test_urlprobe_is_harmless_without_windows():
    p = UrlProbe()
    p._failed = True
    assert p.url(123, "x") == ""
    assert UrlProbe().url(None) == ""


import sys  # noqa: E402

import pytest  # noqa: E402


@pytest.mark.skipif(sys.platform != "win32", reason="UI Automation nur unter Windows")
def test_uia_initializes_on_windows():
    p = UrlProbe()
    p._init()
    assert p._uia is not None and p._cond is not None
    import ctypes
    assert isinstance(p.url(ctypes.windll.user32.GetDesktopWindow(), "desktop"), str)
