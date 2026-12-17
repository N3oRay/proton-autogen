#!/usr/bin/env python3

# dashboard_welcome.py
"""
Toast d'accueil : les dernières sessions de jeu, au démarrage.

Aucun calcul ni lecture disque en plus : les jeux chargés par le
tableau de bord contiennent déjà `playtime.last_launch` et
`playtime.last_session`. Le toast s'affiche une seule fois par lancement
de l'application (pas à chaque actualisation de la bibliothèque) et
disparaît seul.

Intégration dans dashboard.py : le mixin DashboardWelcomeMixin et un
appel `self._show_welcome_toast()` à la fin de `_on_games_loaded`.
"""

from proton_autogen import library
from proton_autogen.i18n import tr

WELCOME_GAMES = 3        # nombre de jeux affichés
WELCOME_TIMEOUT = 6      # secondes


def format_session(seconds):
    """Durée compacte et neutre côté langue : « 1h 23m », « 23m », « <1m »."""
    minutes = max(0, int(seconds)) // 60
    if minutes < 1:
        return "<1m"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


def welcome_message(games, limit=WELCOME_GAMES):
    """Texte du toast, ou "" s'il n'y a aucune session à montrer."""
    lines = []
    for game in library.get_recent_games(games, len(games)):
        seconds = (game.get("playtime") or {}).get("last_session") or 0
        if seconds <= 0:
            continue
        lines.append(f"• {game.get('name', '?')} — {format_session(seconds)}")
        if len(lines) == limit:
            break

    if not lines:
        return ""

    title = tr("welcome_last_sessions") or "Last sessions"
    return "\n".join([f"🎮 {title}", *lines])


class DashboardWelcomeMixin:
    def _show_welcome_toast(self):
        if getattr(self, "_welcome_shown", False):
            return
        self._welcome_shown = True

        message = welcome_message(self.games)
        if message:
            self.toast.show(message=message, timeout=WELCOME_TIMEOUT)
