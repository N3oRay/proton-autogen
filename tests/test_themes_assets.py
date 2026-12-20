"""Chaque thème proposé dans les réglages a bien sa feuille de style et son fond."""

from pathlib import Path

import pytest

from proton_autogen.ux.themes import AVAILABLE_THEMES, BACKGROUND_THEMES, STYLE_CSS

ASSETS = Path(__file__).resolve().parents[1] / "usr/lib/python3/dist-packages/proton_autogen/ux/assets"


@pytest.mark.parametrize("theme", AVAILABLE_THEMES)
def test_theme_has_its_style_and_background(theme):
    assert Path(STYLE_CSS[theme]).is_file()
    background = BACKGROUND_THEMES[theme]      # None = thème système, sans fond
    assert background is None or (ASSETS / background).is_file()


def test_xmas_theme_is_available():
    assert "xmas" in AVAILABLE_THEMES
