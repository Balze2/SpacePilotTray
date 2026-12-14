import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("PYSTRAY_BACKEND", "dummy")

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def german_ui(monkeypatch):
    """Tests prüfen die deutschen Texte, unabhängig von der Systemsprache ("auto" -> Deutsch)."""
    from spacepilot_tray import i18n
    monkeypatch.setattr(i18n, "system_language", lambda: "de")
    i18n.set_language("de")
    yield
    i18n.set_language("de")
