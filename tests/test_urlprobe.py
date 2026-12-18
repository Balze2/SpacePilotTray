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


def test_empty_result_is_retried_then_cached(monkeypatch):
    from spacepilot_tray import urlprobe
    p = UrlProbe()
    p._failed = False
    p._uia = type("U", (), {"ElementFromHandle": lambda self, h: object()})()
    answers = iter([[], [], ["cad.onshape.com/documents/x"]])
    calls = []

    def fake_values(el):
        calls.append(1)
        return next(answers)
    p._edit_values = fake_values
    clock = [100.0]
    monkeypatch.setattr(urlprobe.time, "monotonic", lambda: clock[0])
    assert p.url(1, "t") == ""
    assert p.url(1, "t") == "" and len(calls) == 1          # zu frueh: aus dem Speicher
    clock[0] += 2
    assert p.url(1, "t") == "" and len(calls) == 2
    clock[0] += 2
    assert p.url(1, "t") == "cad.onshape.com/documents/x"
    clock[0] += 10
    assert p.url(1, "t") == "cad.onshape.com/documents/x" and len(calls) == 3
