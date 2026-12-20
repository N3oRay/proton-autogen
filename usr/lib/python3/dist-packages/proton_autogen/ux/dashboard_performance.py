#!/usr/bin/env python3

# dashboard_performance.py
"""
Fenêtre « Performances » (style htop, version légère).

Ouverte en cliquant sur l'icône CPU de la ligne « CPU x% • RAM x% » du tableau
de bord. Pas de thread : un seul minuteur GLib, actif uniquement tant que la
fenêtre est ouverte, et supprimé à sa fermeture. Fenêtre non modale : on peut
la garder ouverte en lançant un jeu. Une seule fenêtre à la fois.

Intégration : le mixin DashboardPerformanceMixin dans dashboard.py et le bouton
construit dans dashboard_ui.py (_build_stats).
"""

from gi.repository import GLib

from proton_autogen import performance
from proton_autogen.i18n import tr

REFRESH_SECONDS = 2


class DashboardPerformanceMixin:
    def show_performance_dialog(self):
        existing = getattr(self, "_performance_win", None)
        if existing is not None:
            existing.present()
            return

        scroll, textview = self._build_text_view(wrap=False, left_margin=8, right_margin=8)
        buffer = textview.get_buffer()

        def refresh():
            buffer.set_text(performance.render_text(performance.take_snapshot()))

        performance.take_snapshot()        # amorce les compteurs CPU de psutil
        refresh()

        title = tr("dialog_title_performance") or "Performance"
        win = self.build_dialog(title, scroll, width=780, height=520)
        win.set_modal(False)
        self._performance_win = win

        sources = []

        def tick():
            if not win.get_visible():
                return False
            refresh()
            return True

        def first_tick():                   # 1 s : premières valeurs CPU par processus
            refresh()
            sources.append(GLib.timeout_add_seconds(REFRESH_SECONDS, tick))
            return False

        sources.append(GLib.timeout_add(1000, first_tick))

        def on_close(_win):
            for source in sources:
                if GLib.MainContext.default().find_source_by_id(source):
                    GLib.source_remove(source)
            self._performance_win = None
            return False

        win.connect("close-request", on_close)
