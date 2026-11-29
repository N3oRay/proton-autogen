#!/usr/bin/env python3

# steam_badge.py
"""
Icône « Steam » des jeux enregistrés depuis un lancement Steam
(configuration `source == "steam"`, voir utils/steam_games.py).

  - is_steam_game(game)       : le jeu est-il de type Steam ?
  - steam_badge_info()        : badge (dict) pour _format_badges de la liste / grille
  - with_steam_badge(badges, game) : ajoute l'icône (et retire le badge 🚂 historique)
  - make_steam_icon(size)     : l'icône (Gtk.Image) avec son info-bulle
  - steam_type_text()         : « Type: Steam » pour les sous-titres

L'icône est `ux/assets/svg/Steam_icon_logo.svg`, chargée comme les autres SVG
du projet (Gtk.Image.new_from_file + pixel_size).
"""

import os

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from proton_autogen.i18n import tr
from proton_autogen.utils.steam_games import is_steam_game, steam_prefix  # noqa: F401

STEAM_ICON_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets", "svg", "Steam_icon_logo.svg",
)

# Type distinct de celui du badge historique « 🚂 » de stats.py (type "steam", posé
# sur tout chemin contenant « steam ») : les deux ne doivent pas se confondre.
BADGE_TYPE = "steam_source"
WIDGET_NAME = f"badge-{BADGE_TYPE}"
LEGACY_PATH_BADGE = "steam"
ICON_SIZE_LIST = 16     # liste et grille : à la hauteur d'un badge
ICON_SIZE_COVER = 22    # jaquette de la bibliothèque


def steam_badge_info():
    """Badge Steam au format de get_game_badges (type / label / text / css)."""
    return {
        "type": BADGE_TYPE,
        "label": "Steam",
        "text": tr("steam_badge_tooltip"),
        "css": ["badge-steam"],
    }


def with_steam_badge(badges, game):
    """Badges d'un jeu, avec l'icône Steam en tête s'il est de type Steam.

    Pour un jeu de type Steam, le badge « 🚂 » historique (déduit du chemin) est
    retiré : l'icône le remplace. Les autres jeux ne changent pas."""
    if not is_steam_game(game):
        return badges
    return [steam_badge_info()] + [b for b in badges if b.get("type") != LEGACY_PATH_BADGE]


def steam_type_text():
    """« Type: Steam », pour les sous-titres de la liste."""
    return f"{tr('game_type')}: {tr('game_type_steam')}"


def make_steam_icon(size=ICON_SIZE_LIST, css_class="badge-steam"):
    """Icône Steam (Gtk.Image) ; repli sur le texte « Steam » si le SVG manque."""
    if os.path.isfile(STEAM_ICON_PATH):
        widget = Gtk.Image.new_from_file(STEAM_ICON_PATH)
        widget.set_pixel_size(size)
    else:  # fichier absent : ne jamais empêcher l'affichage du jeu
        widget = Gtk.Label(label="Steam")
        widget.add_css_class("badge")

    widget.add_css_class(css_class)
    widget.set_name(WIDGET_NAME)
    widget.set_valign(Gtk.Align.CENTER)
    widget.set_tooltip_text(tr("steam_badge_tooltip"))
    return widget
