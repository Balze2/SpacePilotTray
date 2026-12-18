import sys

import pytest

from spacepilot_tray.urlprobe import UrlProbe, host_of, looks_like_url


def test_urlprobe_is_harmless_without_windows():
    p = UrlProbe()
    p._failed = True
    assert p.url(123, "x") == ""
    assert UrlProbe().url(None) == ""


def test_url_helpers():
    assert looks_like_url("cad.onshape.com/documents/abc")
    assert looks_like_url("https://cad.onshape.com/")
    assert not looks_like_url("Suche oder Adresse eingeben")
    assert not looks_like_url("")
    assert host_of("https://cad.onshape.com/documents/x") == "cad.onshape.com"
    assert host_of("cad.onshape.com") == "cad.onshape.com"


@pytest.mark.skipif(sys.platform != "win32", reason="UI Automation nur unter Windows")
def test_uia_initializes_on_windows():
    p = UrlProbe()
    p._init()
    assert p._uia is not None and p._walker is not None
    import ctypes
    assert isinstance(p.url(ctypes.windll.user32.GetDesktopWindow(), "desktop"), str)
