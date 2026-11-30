"""Affichage des jeux Steam avec le VRAI GTK4 : liste, grille, bibliothèque, « Modifier ».

Widgets, rendu SVG et clics réels. Ignorés sans GTK4, sans affichage ou sans
chargeur SVG :
    xvfb-run -a pytest tests/test_steam_games_gtk.py
"""

import importlib
import json
import sys
import time

import pytest

gi = pytest.importorskip("gi")
try:
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, Gio, GLib, GdkPixbuf, Gtk
except (ValueError, ImportError):  # pragma: no cover - GTK4 absent
    pytest.skip("GTK 4 indisponible", allow_module_level=True)

from conftest import create_test_application
from proton_autogen import auto_register, backend, core, editor, loader
from proton_autogen.i18n import tr
from proton_autogen.utils import steam_games as sg

UX_MODULES = (
    "proton_autogen.ux.widgets.steam_badge", "proton_autogen.ux.widgets.game_more_menu",
    "proton_autogen.ux.game_list", "proton_autogen.ux.game_grid",
    "proton_autogen.ux.game_biblio", "proton_autogen.ux.game_editor",
    "proton_autogen.ux.dialogs", "proton_autogen.ux.dashboard_status",
)


@pytest.fixture
def display():
    try:
        available = Gtk.init_check() and Gdk.Display.get_default() is not None
    except RuntimeError:
        available = False
    if not available:
        pytest.skip("pas d'affichage (utiliser xvfb-run)")
    if not any("svg" in (f.get_name() or "") for f in GdkPixbuf.Pixbuf.get_formats()):
        pytest.skip("chargeur SVG de gdk-pixbuf absent (librsvg)")


@pytest.fixture
def ux(display):
    for name in UX_MODULES:
        sys.modules.pop(name, None)
    modules = {
        "badge": importlib.import_module("proton_autogen.ux.widgets.steam_badge"),
        "list": importlib.import_module("proton_autogen.ux.game_list"),
        "grid": importlib.import_module("proton_autogen.ux.game_grid"),
        "biblio": importlib.import_module("proton_autogen.ux.game_biblio"),
        "editor": importlib.import_module("proton_autogen.ux.game_editor"),
    }
    yield modules

    for top in list(Gtk.Window.list_toplevels()):
        app = top.get_application() if hasattr(top, "get_application") else None
        top.destroy()
        if app is not None and app.is_registered():
            app.unregister()

    pump()

    for name in UX_MODULES:
        sys.modules.pop(name, None)


def pump(seconds=0.05):
    ctx = GLib.MainContext.default()
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while ctx.iteration(False):
            pass


def walk(widget):
    yield widget
    child = widget.get_first_child()
    while child is not None:
        yield from walk(child)
        child = child.get_next_sibling()


STEAM_ICON_NAME = "badge-steam_source"      # l'icône Steam (type « Steam »)
LEGACY_BADGE_NAME = "badge-steam"            # badge 🚂 historique : chemin contenant « steam »


def steam_badges(root):
    return [w for w in walk(root) if w.get_name() == STEAM_ICON_NAME]


def legacy_badges(root):
    return [w for w in walk(root) if w.get_name() == LEGACY_BADGE_NAME]


def show(widget, width=900, height=420):
    win = Gtk.Window(default_width=width, default_height=height)
    win.set_child(widget)
    win.present()
    pump(0.4)
    return win


# --- jeux de test --------------------------------------------------------------------- #

def make_game(tmp_path, name, steam=False, folder=None):
    """`folder` : sous-dossier d'installation (ex. « steamapps/common »)."""
    exe = tmp_path / (folder or "") / name / f"{name}.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"MZ")
    game = {"name": name, "path": str(exe), "exe_type": "dx11", "proton": "",
            "prefix": {"name": "main"}, "features": {}, "env": {}}
    if steam:
        game["source"] = "steam"
        game["steam"] = {"appid": "2229840", "install_path": str(exe.parent),
                         "prefix": f"/lib/steamapps/compatdata/2229840"}
    return game


def kwargs():
    noop = lambda game: None
    return dict(on_launch=noop, on_edit=noop, on_delete=noop, on_export_lutris=noop, lang="en")


# --- l'icône ---------------------------------------------------------------------------- #

def test_the_steam_icon_is_the_project_svg_and_renders(ux):
    badge = ux["badge"]
    assert badge.STEAM_ICON_PATH.endswith("ux/assets/svg/Steam_icon_logo.svg")
    icon = badge.make_steam_icon(16)
    assert isinstance(icon, Gtk.Image) and icon.get_pixel_size() == 16
    assert icon.get_paintable() is not None            # le SVG est bien chargé
    assert icon.get_tooltip_text() == tr("steam_badge_tooltip")


def test_steam_icon_does_not_collide_with_the_legacy_path_badge(ux):
    badge = ux["badge"]
    assert badge.BADGE_TYPE != badge.LEGACY_PATH_BADGE
    assert badge.WIDGET_NAME == STEAM_ICON_NAME != LEGACY_BADGE_NAME


def test_missing_svg_falls_back_to_a_text_badge(ux, monkeypatch):
    monkeypatch.setattr(ux["badge"], "STEAM_ICON_PATH", "/nonexistent/steam.svg")
    widget = ux["badge"].make_steam_icon()
    assert isinstance(widget, Gtk.Label) and widget.get_label() == "Steam"


# --- liste ---------------------------------------------------------------------------------- #

def test_list_marks_only_steam_games(ux, tmp_path):
    view = ux["list"].GameList(**kwargs())
    view.set_games([make_game(tmp_path, "Alpha", steam=True), make_game(tmp_path, "Beta")])
    show(view)

    rows = {}
    for title in [w for w in walk(view) if isinstance(w, Gtk.Label) and w.has_css_class("title-4")]:
        rows[title.get_label()] = steam_badges(title.get_parent())
    assert rows["Alpha"] and not rows["Beta"]
    assert len(steam_badges(view)) == 1


def test_list_subtitle_shows_the_steam_type(ux, tmp_path):
    view = ux["list"].GameList(**kwargs())
    steam, normal = make_game(tmp_path, "Alpha", steam=True), make_game(tmp_path, "Beta")
    assert view._format_subtitle(steam).startswith(f"{tr('game_type')}: {tr('game_type_steam')} | ")
    assert view._format_subtitle(normal) == "Profile: dx11 | Proton: default"   # inchangé


def test_list_stays_correct_when_rows_are_recycled(ux, tmp_path):
    view = ux["list"].GameList(**kwargs())
    games = [make_game(tmp_path, "Alpha", steam=True), make_game(tmp_path, "Beta"),
             make_game(tmp_path, "Gamma", steam=True)]
    view.set_games(games)
    show(view)
    view.set_games(list(reversed(games)))
    pump(0.4)
    marked = sorted(t.get_label() for t in walk(view)
                    if isinstance(t, Gtk.Label) and t.has_css_class("title-4")
                    and steam_badges(t.get_parent()))
    assert marked == ["Alpha", "Gamma"]


def test_steam_game_has_a_single_steam_marker_even_under_steamapps(ux, tmp_path):
    """Chemin steamapps/common : le badge 🚂 historique serait aussi posé. Pour un jeu de
    type Steam l'icône le remplace (pas de doublon) ; sans type Steam il reste, inchangé."""
    typed = make_game(tmp_path, "Alpha", steam=True, folder="steamapps/common")
    legacy = make_game(tmp_path, "Beta", folder="steamapps/common")
    for key in ("list", "grid"):
        cls = ux["list"].GameList if key == "list" else ux["grid"].GameGrid
        view = cls(**kwargs())
        view.set_games([typed, legacy])
        show(view)
        if key == "list":
            boxes = {t.get_label(): t.get_parent() for t in walk(view)
                     if isinstance(t, Gtk.Label) and t.has_css_class("title-4")}
        else:
            boxes = {c.game["name"]: c.badges_box for c in walk(view) if getattr(c, "game", None)}
        assert len(steam_badges(boxes["Alpha"])) == 1 and not legacy_badges(boxes["Alpha"])
        assert not steam_badges(boxes["Beta"]) and len(legacy_badges(boxes["Beta"])) == 1


# --- grille et bibliothèque --------------------------------------------------------------------- #

def test_grid_marks_only_steam_games(ux, tmp_path):
    view = ux["grid"].GameGrid(**kwargs())
    view.set_games([make_game(tmp_path, "Alpha", steam=True), make_game(tmp_path, "Beta")])
    show(view)

    cards = [w for w in walk(view) if getattr(w, "game", None)]
    assert {c.game["name"] for c in cards} == {"Alpha", "Beta"}
    for card in cards:
        assert bool(steam_badges(card.badges_box)) == (card.game["name"] == "Alpha")


def test_biblio_shows_the_icon_on_steam_covers_only(ux, tmp_path):
    view = ux["biblio"].GameBiblio(**kwargs())
    view.set_games([make_game(tmp_path, "Alpha", steam=True), make_game(tmp_path, "Beta")])
    show(view)

    cards = [w for w in walk(view) if getattr(w, "game", None)]
    assert {c.game["name"] for c in cards} == {"Alpha", "Beta"}
    for card in cards:
        assert card.cover_steam.get_visible() == (card.game["name"] == "Alpha")
        assert card.cover_steam.get_pixel_size() == ux["badge"].ICON_SIZE_COVER
        assert card.cover_steam.has_css_class("game-biblio-steam")


def test_biblio_recycling_hides_the_icon_again(ux, tmp_path):
    view = ux["biblio"].GameBiblio(**kwargs())
    steam, normal = make_game(tmp_path, "Alpha", steam=True), make_game(tmp_path, "Beta")
    view.set_games([steam])
    show(view)
    view.set_games([normal])
    pump(0.4)
    cards = [w for w in walk(view) if getattr(w, "game", None)]
    assert cards and not any(c.cover_steam.get_visible() for c in cards)


# --- « Modifier » ---------------------------------------------------------------------------------- #

@pytest.fixture
def stored_games(tmp_path, monkeypatch):
    """Vraie chaîne : config sur disque -> list_programs_ux -> éditeur -> sauvegarde."""
    games_dir, prefixes = tmp_path / "games", tmp_path / "env"
    for module in (loader, editor):
        monkeypatch.setattr(module, "CONFIG_DIR", str(games_dir))
    for module in (core, editor):
        monkeypatch.setattr(module, "load_prefix_dir", lambda: str(prefixes))
    monkeypatch.setattr(editor, "find_proton", lambda: {"path": "/fake/GE-Proton"})
    monkeypatch.setattr(editor, "detect_exe_type", lambda _p: "dx11")
    monkeypatch.setattr(backend, "detect_steam_appid", lambda *a, **k: None)

    install = tmp_path / "SteamLibrary" / "steamapps" / "common" / "Red Alert 2"
    install.mkdir(parents=True)
    steam_exe = install / "ra2.exe"
    other_exe = tmp_path / "other" / "other.exe"
    other_exe.parent.mkdir()
    for exe in (steam_exe, other_exe):
        exe.write_bytes(b"MZ")

    launch = sg.steam_launch_from_env({
        "SteamAppId": "2229840", "STEAM_COMPAT_INSTALL_PATH": str(install),
        "STEAM_COMPAT_DATA_PATH": str(install.parents[1] / "compatdata" / "2229840")})
    auto_register.ensure_game_config(str(steam_exe), "main", steam=launch)
    auto_register.ensure_game_config(str(other_exe), "main")
    monkeypatch.setattr(backend, "find_windows_programs_ux",
                        lambda: [str(steam_exe), str(other_exe)])
    return {g["path"]: g for g in backend.list_programs_ux()} | {
        "steam_exe": str(steam_exe), "other_exe": str(other_exe), "launch": launch}


def open_editor(ux, game):
    app = create_test_application("io.github.test.steamedit")
    win = ux["editor"].GameEditor(app, game, "en")
    win.present()
    pump(0.4)
    return win


def row_labels(window):
    """Libellés des lignes (« Type », « Profile », « Prefix », « Prefix Steam »...), dans l'ordre."""
    return [w.get_label() for w in walk(window)
            if isinstance(w, Gtk.Label) and w.has_css_class("form-label")]


def test_editor_shows_type_and_a_readonly_steam_prefix_under_prefix(ux, stored_games):
    game = stored_games[stored_games["steam_exe"]]
    win = open_editor(ux, game)
    labels = row_labels(win)

    assert labels.index("Prefix Steam") == labels.index("Prefix") + 1      # juste en dessous
    assert labels.index(tr("game_type")) < labels.index("Profile")         # Type en tête

    entry = win.steam_prefix_entry
    assert not entry.get_editable()
    assert entry.get_text() == game["steam"]["prefix"]
    assert entry.get_tooltip_text() == f"{tr('steam_prefix_tooltip')}\n{game['steam']['prefix']}"
    assert entry.has_css_class("dim-label")
    assert steam_badges(win)                                                  # icône dans la ligne Type


def test_editor_of_a_normal_game_is_unchanged(ux, stored_games):
    win = open_editor(ux, stored_games[stored_games["other_exe"]])
    labels = row_labels(win)
    assert "Prefix Steam" not in labels and tr("game_type") not in labels
    assert not hasattr(win, "steam_prefix_entry") and not steam_badges(win)


def test_saving_keeps_the_steam_data_and_ignores_the_readonly_field(ux, stored_games):
    game = stored_games[stored_games["steam_exe"]]
    path = stored_games["steam_exe"]
    before = json.loads(loader.get_game_config_path(path)[0].read_text())

    win = open_editor(ux, game)
    win.steam_prefix_entry.set_text("/tmp/tentative-de-modification")   # même par programme
    win.favorite.set_active(True)                                         # une autre option, modifiable
    win.on_save(None)
    pump(0.2)

    after = json.loads(loader.get_game_config_path(path)[0].read_text())
    assert after["favorite"] is True                                       # les autres options marchent
    assert after["source"] == "steam"
    assert after["steam"] == before["steam"]                               # « Prefix Steam » intact
    assert after["name"] == before["name"]
    assert after["prefix"]["name"] == "main"                               # Prefix Proton-Autogen gardé


def test_the_steam_prefix_survives_a_change_of_proton_autogen_prefix(ux, stored_games, tmp_path):
    game = stored_games[stored_games["steam_exe"]]
    path = stored_games["steam_exe"]
    before = json.loads(loader.get_game_config_path(path)[0].read_text())

    win = open_editor(ux, game)
    current = win.prefix_model[win.prefix.get_selected()]
    other = next(name for name in win.prefix_model if name != current)
    win.prefix.set_selected(win.prefix_model.index(other))        # on change de Prefix (Proton-Autogen)
    win.on_save(None)
    pump(0.2)

    after = json.loads(loader.get_game_config_path(path)[0].read_text())
    assert other != before["prefix"]["name"]
    assert after["prefix"]["name"] == other                          # le changement est bien pris en compte
    assert after["steam"]["prefix"] == before["steam"]["prefix"]     # « Prefix Steam » : inchangé
    assert after["source"] == "steam"
