import pytest

from spacepilot_tray import keys


def test_parse():
    assert keys.parse("ctrl+z") == ([0x11], ord("Z"))
    assert keys.parse("Ctrl+Shift+S") == ([0x11, 0x10], ord("S"))
    assert keys.parse("6") == ([], ord("6"))
    assert keys.parse("f5") == ([], 0x74)
    assert keys.parse("alt+f4") == ([0x12], 0x73)
    assert keys.parse("num0") == ([], 0x60)


@pytest.mark.parametrize("bad", ["", "ctrl+", "ctrl+shift", "hyper+x", "ä"])
def test_parse_rejects(bad):
    with pytest.raises(ValueError):
        keys.parse(bad)
