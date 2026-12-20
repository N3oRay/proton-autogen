"""Fenêtre « Performances » : branchement GTK (ignoré sans affichage, comme les autres tests GTK)."""

import pytest

gi = pytest.importorskip("gi")
try:
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, GLib, Gtk
except (ValueError, ImportError):
    pytest.skip("GTK 4 indisponible", allow_module_level=True)


@pytest.fixture(scope="module")
def display():
    try:
        available = Gtk.init_check() and Gdk.Display.get_default() is not None
    except Exception:
        available = False
    if not available:
        pytest.skip("pas d'affichage (utiliser xvfb-run)")


@pytest.fixture
def window(display):
    from proton_autogen.ux.dashboard_dialogs import DashboardDialogsMixin
    from proton_autogen.ux.dashboard_performance import DashboardPerformanceMixin

    class Host(DashboardPerformanceMixin, DashboardDialogsMixin, Gtk.Window):
        pass

    return Host()


def pump():
    context = GLib.MainContext.default()
    while context.iteration(False):
        pass


def text_of(win):
    def find(widget):
        if isinstance(widget, Gtk.TextView):
            return widget
        child = widget.get_first_child()
        while child:
            found = find(child)
            if found:
                return found
            child = child.get_next_sibling()
    buffer = find(win).get_buffer()
    return buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)


def test_dialog_shows_htop_like_content_and_is_not_modal(window):
    window.show_performance_dialog()
    win = window._performance_win
    assert not win.get_modal()
    assert "CPU[" in text_of(win) and "COMMAND" in text_of(win)
    win.close()


def test_only_one_window_and_closing_releases_it(window):
    window.show_performance_dialog()
    first = window._performance_win
    window.show_performance_dialog()
    assert window._performance_win is first          # pas de seconde fenêtre
    first.close()
    pump()
    assert window._performance_win is None
    window.show_performance_dialog()                  # peut être rouverte
    assert window._performance_win is not first
    window._performance_win.close()
