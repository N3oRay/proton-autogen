"""Page « À propos » : liens cliquables, lien YouTube, titres de sections dans toutes les langues."""

from pathlib import Path

import pytest

from proton_autogen.ux.clickable_links import find_links, link_at
from proton_autogen.ux.text_engine import parse_lines

DOCS = Path(__file__).resolve().parents[1] / "usr/share/proton-autogen/docs"
ABOUT_FILES = sorted(DOCS.glob("about_??.txt"))
YOUTUBE = "https://www.youtube.com/@N3oray"


@pytest.mark.parametrize("text, expected", [
    ("https://a.org/x", ["https://a.org/x"]),
    ("Voir https://a.org/x.", ["https://a.org/x"]),
    ("(https://a.org/x), puis http://b.net;", ["https://a.org/x", "http://b.net"]),
    ("https://www.youtube.com/@N3oray", [YOUTUBE]),
    ("aucun lien ici, ftp://x ou https://", []),
])
def test_find_links(text, expected):
    assert [url for _, _, url in find_links(text)] == expected


def test_link_at_uses_character_offsets():
    text = "🎮 voir https://a.org/x ok"
    links = find_links(text)
    start = text.index("https")
    assert link_at(links, start) == "https://a.org/x"
    assert link_at(links, start - 1) is None
    assert link_at(links, start + len("https://a.org/x")) is None


def test_there_are_about_files_for_many_languages():
    assert len(ABOUT_FILES) >= 24


@pytest.mark.parametrize("path", ABOUT_FILES, ids=lambda p: p.stem)
def test_about_links_to_github_and_youtube(path):
    urls = [url for _, _, url in find_links(path.read_text(encoding="utf-8"))]
    assert "https://github.com/N3oRay/proton-autogen" in urls
    assert YOUTUBE in urls


@pytest.mark.parametrize("path", ABOUT_FILES, ids=lambda p: p.stem)
def test_about_section_titles_are_styled_in_every_language(path):
    text = path.read_text(encoding="utf-8")
    sections = [line[0].text for line in parse_lines(text, "about") if line and line[0].style == "section"]
    assert "YOUTUBE" in sections
    assert len(sections) >= 6          # points forts, auteur, licence, dépôt, YouTube, PPA


@pytest.mark.parametrize("path", ABOUT_FILES, ids=lambda p: p.stem)
def test_about_urls_are_styled_as_links(path):
    text = path.read_text(encoding="utf-8")
    styled = [line[0].text.strip() for line in parse_lines(text, "about") if line and line[0].style == "link"]
    assert YOUTUBE in styled
