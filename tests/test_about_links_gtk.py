"""Liens cliquables : branchement GTK (nécessite un affichage, ignoré sinon)."""

import pytest

gi = pytest.importorskip("gi")
try:
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, Gtk  # noqa: E402
except (ValueError, ImportError):
    pytest.skip("GTK 4 indisponible", allow_module_level=True)

from proton_autogen.ux.clickable_links import enable_links  # noqa: E402


@pytest.fixture(scope="module")
def display():
    """Même garde-fou que les autres tests GTK : sans écran, créer un widget plante
    (Gtk.init_check() seul ne suffit pas)."""
    try:
        available = Gtk.init_check() and Gdk.Display.get_default() is not None
    except Exception:
        available = False
    if not available:
        pytest.skip("pas d'affichage (utiliser xvfb-run)")


def test_enable_links_finds_the_links_in_the_buffer(display):
    view = Gtk.TextView()
    view.get_buffer().set_text("Chaîne : https://www.youtube.com/@N3oray\nsans lien")
    links = enable_links(view)
    assert [url for _, _, url in links] == ["https://www.youtube.com/@N3oray"]
    assert view._pa_links == links


def test_enable_links_without_link_adds_nothing(display):
    view = Gtk.TextView()
    view.get_buffer().set_text("rien")
    assert enable_links(view) == []
