"""Liens cliquables : branchement GTK (nécessite un affichage, ignoré sinon)."""

import pytest

gi = pytest.importorskip("gi")
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from proton_autogen.ux.clickable_links import enable_links  # noqa: E402


def test_enable_links_finds_the_links_in_the_buffer():
    if not Gtk.init_check():
        pytest.skip("pas d'affichage")
    view = Gtk.TextView()
    view.get_buffer().set_text("Chaîne : https://www.youtube.com/@N3oray\nsans lien")
    links = enable_links(view)
    assert [url for _, _, url in links] == ["https://www.youtube.com/@N3oray"]
    assert view._pa_links == links


def test_enable_links_without_link_adds_nothing():
    if not Gtk.init_check():
        pytest.skip("pas d'affichage")
    view = Gtk.TextView()
    view.get_buffer().set_text("rien")
    assert enable_links(view) == []
