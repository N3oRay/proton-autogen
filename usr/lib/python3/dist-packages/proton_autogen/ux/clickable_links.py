#!/usr/bin/env python3

# clickable_links.py
"""
Liens http(s) cliquables dans un Gtk.TextView en lecture seule.

L'apparence (couleur, soulignement) vient déjà du moteur de texte ; ce module
ajoute seulement le comportement : clic = ouverture dans le navigateur par défaut,
curseur « main » au survol.

- `find_links(texte)` : pure, sans GTK (testée sans écran).
- `enable_links(textview)` : à appeler une fois le texte inséré. Aucun calcul
  en arrière-plan : les liens sont repérés une seule fois, puis seul le clic
  et le survol sont traités.
"""

import re

_URL_RE = re.compile(r"https?://[^\s<>\"']+")
_TRAILING = ".,;:!?)]}"


def find_links(text):
    """[(début, fin, url)] des liens http(s) de `text` (indices de caractères)."""
    links = []
    for match in _URL_RE.finditer(text):
        url = match.group(0).rstrip(_TRAILING)
        if "://" in url and len(url) > len("https://"):
            links.append((match.start(), match.start() + len(url), url))
    return links


def link_at(links, offset):
    """URL du lien qui contient `offset`, ou None."""
    for start, end, url in links:
        if start <= offset < end:
            return url
    return None


def enable_links(textview):
    """Rend cliquables les liens du buffer de `textview` (texte déjà inséré)."""
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gio, Gtk

    buffer = textview.get_buffer()
    links = find_links(buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False))
    textview._pa_links = links
    if not links:
        return links

    def url_under(x, y):
        bx, by = textview.window_to_buffer_coords(Gtk.TextWindowType.WIDGET, int(x), int(y))
        found, it = textview.get_iter_at_location(bx, by)
        return link_at(links, it.get_offset()) if found else None

    def on_click(gesture, n_press, x, y):
        # Un glisser (sélection de texte) n'ouvre pas le lien.
        if buffer.get_has_selection():
            return
        url = url_under(x, y)
        if url:
            try:
                Gio.AppInfo.launch_default_for_uri(url, None)
            except Exception as exc:          # pas de navigateur / portail indisponible
                print(f"[proton-autogen] Cannot open {url}: {exc}")

    def on_motion(controller, x, y):
        textview.set_cursor_from_name("pointer" if url_under(x, y) else "text")

    click = Gtk.GestureClick()
    click.set_button(1)
    click.connect("released", on_click)
    textview.add_controller(click)

    motion = Gtk.EventControllerMotion()
    motion.connect("motion", on_motion)
    textview.add_controller(motion)
    return links
