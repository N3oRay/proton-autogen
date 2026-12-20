#!/usr/bin/env python3

#dashboard.py
import os
import gi
import threading
from datetime import datetime
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gio, Gdk, GLib
from proton_autogen.ux.widgets.system_monitor import SystemMonitor

from proton_autogen.ux.dashboard_mini import DashboardMiniMixin
from proton_autogen.ux.dashboard_ui import DashboardUIMixin
from proton_autogen.ux.dashboard_dialogs import DashboardDialogsMixin
from proton_autogen.ux.dashboard_actions import DashboardActionsMixin
from proton_autogen.ux.dashboard_mangohud import DashboardMangoHudMixin
from proton_autogen.ux.dashboard_creatshortcut import DashboardCreateShortcutMixin
from proton_autogen.ux.dashboard_settings import DashboardSettingsMixin
from proton_autogen.ux.dashboard_shortcuts import DashboardShortcutsMixin
from proton_autogen.ux.dashboard_saves import DashboardSavesMixin
from proton_autogen.ux.dashboard_import import DashboardImportMixin
from proton_autogen.ux.dashboard_running import DashboardRunningMixin
from proton_autogen.ux.dashboard_drop import DashboardDropMixin
from proton_autogen.ux.dashboard_addux import DashboardAddUxMixin, register_addux_action
from proton_autogen.ux.dashboard_proton_update import DashboardProtonUpdateMixin, register_proton_update_action
from proton_autogen.ux.dashboard_steam import DashboardSteamMixin, register_steam_action
from proton_autogen.ux.dashboard_bottles import DashboardBottlesMixin
from proton_autogen.ux.dashboard_welcome import DashboardWelcomeMixin
from proton_autogen.ux.dashboard_performance import DashboardPerformanceMixin

from proton_autogen.ux.themes import (
    load_saved_theme, save_theme, AVAILABLE_THEMES, DEFAULT_THEME,
    BACKGROUND_THEMES, STYLE_CSS,
    load_remember_window_size, save_remember_window_size,
    load_window_size, save_window_size,
    DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT,
    load_saved_language,
)
from proton_autogen.i18n import tr, detect_help_env_lang
from proton_autogen.ux.search import filter_games
from proton_autogen.ux.css_perf import load_css_text, load_reduced_effects, optimize_css
from proton_autogen import library
from proton_autogen.notify import notifications
from proton_autogen.backend import list_programs_ux


# -----------------------------
# MAIN WINDOW
# -----------------------------
class Dashboard(DashboardMiniMixin, DashboardUIMixin, DashboardDialogsMixin, DashboardActionsMixin, DashboardMangoHudMixin, DashboardCreateShortcutMixin, DashboardSettingsMixin, DashboardShortcutsMixin, DashboardSavesMixin, DashboardImportMixin, DashboardRunningMixin, DashboardDropMixin, DashboardAddUxMixin, DashboardProtonUpdateMixin, DashboardSteamMixin, DashboardBottlesMixin, DashboardWelcomeMixin, DashboardPerformanceMixin, Gtk.ApplicationWindow):
    SHOW_ADD_BUTTON = True
    SHOW_IMPORT_BUTTON = True
    SHOW_REFRESH_BUTTON = True

    def __init__(self, app):
        super().__init__(application=app)
        self.set_title("Proton-Autogen")
        self.set_icon_name("proton-autogen")

        # Taille de fenêtre : reprend la dernière taille sauvegardée si
        # remember_window_size est activé (par défaut), sinon retombe
        # sur DEFAULT_WINDOW_WIDTH/HEIGHT. set_size_request() reste fixé
        # à un minimum absolu indépendant (MIN_WINDOW_*), pour ne jamais
        # empêcher l'utilisateur de redimensionner en dessous de la
        # taille mémorisée si besoin.
        if load_remember_window_size():
            width, height = load_window_size()
        else:
            width, height = DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT

        self.set_default_size(width, height)
        self.set_size_request(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)

        # Sauvegarde la taille courante juste avant la fermeture
        # (close-request est émis avant que la fenêtre ne soit détruite,
        # get_width()/get_height() reflètent donc encore la taille
        # réelle affichée à l'écran). Retourne False pour ne jamais
        # bloquer la fermeture, quel que soit le résultat de la sauvegarde.
        self.connect("close-request", self._on_close_request)

        self.games = []
        self.current_carousel = None
        self.system_status = "◌ CPU..."
        # Priorité : préférence explicite sauvegardée via le panneau de
        # réglages, sinon détection CLI/environnement habituelle.
        self.lang = load_saved_language() or detect_help_env_lang()
        notifications.set_callback(self.notify_toast)
        self._init_save_prompt_bridge()  # vient de DashboardSavesMixin

        # Contrôle Status :
        self.system_monitor = SystemMonitor()

        self.build_ui()   # vient du mixin
        self.refresh_games() # chargement de la liste des applications
        self._init_running_watch()  # vient de DashboardRunningMixin (jeux lancés via le CLI)
        self._init_drop_target()    # vient de DashboardDropMixin (import .exe par glisser-déposer)



    def _on_close_request(self, *_):
        if load_remember_window_size():
            save_window_size(self.get_width(), self.get_height())
        return False  # ne jamais empêcher la fermeture

    # -------------------------
    # Réglage utilisateur (extension point pour une future case à cocher
    # dans les préférences ; fonctionne dès maintenant tel quel)
    # -------------------------
    def set_remember_window_size(self, enabled: bool):
        save_remember_window_size(enabled)
        if enabled:
            # Mémorise immédiatement la taille actuelle plutôt que
            # d'attendre la fermeture, pour un effet visible tout de suite.
            save_window_size(self.get_width(), self.get_height())


    def on_import_game(self, _btn=None):
        """Lance le dialog d'import."""
        self.show_import_dialog()


    # Notify Toast
    def notify_toast(self, status, timeout=3):

        self.toast.show(
            title=status.get("title", ""),
            message=status.get("message", ""),
            timeout=timeout,
        )

    # Progres Barre
    def progress_callback(self, percent, message, is_spinner_tick=False):
        def update():
            self.status.set_text(
                f"{message} ({percent}%)",
                record_history=not is_spinner_tick,
            )
            return False

        GLib.idle_add(update)


    # -------------------------
    # Change Theme
    # -------------------------
    def on_change_style(self, _btn):
        app = self.get_application()
        # on fait défiler les thèmes
        if hasattr(app, "cycle_style"):
            app.cycle_style()
            # Changement du background
            self.update_background(app.current_style)
            # feedback rapide
            self.status.set_text(tr("style_label").format(style=app.current_style))
        else:
            # fallback ancien comportement
            if app.current_style == "fluent":
                app.apply_style("adwaita")
            else:
                app.apply_style("fluent")
            self.status.set_text(tr("style_label").format(style=app.current_style))
            self.update_background(app.current_style)

    # update css carousel
    def update_carousel_buttons(self):
        self.favorites_btn.remove_css_class("suggested-action")
        self.recent_btn.remove_css_class("suggested-action")

        if self.current_carousel == "favorites":
            self.favorites_btn.add_css_class("suggested-action")
        elif self.current_carousel == "recent":
            self.recent_btn.add_css_class("suggested-action")

    # -------------------------
    # STATS
    # -------------------------
    def build_global_stats(self, games):
        total = len(games)

        total_seconds = sum(
            g.get("playtime", {}).get("seconds", 0)
            for g in games
        )

        favorites = sum(g.get("favorite", False) for g in games)

        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60

        return { "total_games": total, "hours": hours, "minutes": minutes, "favorites": favorites, }

    def _check_system_status(self):
        system = self.system_monitor.get_status()

        GLib.idle_add(self._apply_system_status, system)


    def _apply_system_status(self, system):
        level = system["level"]
        cpu = system["cpu"]
        memory = system["memory"]

        if level == "critical":
            self.system_status = (
                f"🔴 CPU {cpu:.0f}% • RAM {memory:.0f}%"
            )
        elif level == "warning":
            self.system_status = (
                f"🟠 CPU {cpu:.0f}% • RAM {memory:.0f}%"
            )
        else:
            self.system_status = (
                f"🟢 CPU {cpu:.0f}% • RAM {memory:.0f}%"
            )

        if self.games:
            self.update_stats(self.games)

        return False




    def update_stats(self, games):
        stats = self.build_global_stats(games)

        self.stats_label.set_text(
            f"🎮 {stats['total_games']} games  •  "
            f"⏱ {stats['hours']}h {stats['minutes']}m  •  "
            f"⭐ {stats['favorites']}  •  "
            f"{self.system_status}"
        )

        self.stats_label.add_css_class("home-label")


    def update_background(self, theme):
        base = os.path.dirname(__file__)
        filename = BACKGROUND_THEMES.get(theme, "logo-pa.jpg")

        if not filename:
            # Thème système : aucun fond personnalisé.
            self.background.set_filename(None)
            return

        self.background.set_filename(
            os.path.join(base, "assets", filename)
        )



    # ---------------------------------
    # SEARCH Recent games for Caroussel
    # ---------------------------------
    def get_recent_games(self, games, limit=6):
        # Logique extraite dans library.py (pure, testée sans GTK).
        return library.get_recent_games(games, limit)


    def get_favorite_games(self, games, limit=6):
        # Logique extraite dans library.py (pure, testée sans GTK).
        return library.get_favorite_games(games, limit)

    def _set_game_views(self, games):
        """Met à jour simultanément les vues liste, grille et bibliothèque.

        Le filtre « favoris » (bouton ★ de la grille et de la bibliothèque)
        ne s'applique qu'à ces deux vues : la liste n'a pas de bouton pour
        le désactiver, elle montre donc toujours tous les jeux.
        """
        # Mémorisé pour pouvoir ré-appliquer le filtre au basculement du ★.
        self._view_games = games

        if hasattr(self, "game_list"):
            self.game_list.set_games(games)

        shown = library.visible_games(
            games, getattr(self, "_favorites_only", False)
        )

        if hasattr(self, "game_grid"):
            self.game_grid.set_games(shown)

        if hasattr(self, "game_biblio"):
            self.game_biblio.set_games(shown)

    def on_favorites_filter_toggled(self, active):
        """Bouton ★ de la grille / bibliothèque : filtre les favoris."""
        self._favorites_only = bool(active)

        # Les deux vues partagent le même état : on aligne l'autre bouton.
        for name in ("game_grid", "game_biblio"):
            view = getattr(self, name, None)
            if view is not None:
                view.set_favorites_filter_active(self._favorites_only)

        games = getattr(self, "_view_games", None)
        if games is None:
            games = self.games

        self._set_game_views(games)

        shown_count = len(
            library.visible_games(games, self._favorites_only)
        )
        self.status.set_text(tr("apps_count").format(count=shown_count))

    # -------------------------
    # SEARCH
    # -------------------------
    def on_search_changed(self, entry):

        text = entry.get_text()
        games = filter_games(self.games, text)
        # Liste + grille
        self._set_game_views(games)

        # Caroussel
        if hasattr(self, "recent_carousel"):
            self.recent_carousel.set_games(
                self.get_recent_games(
                    self.games,
                    6
                )
            )
        self.status.set_text(tr("apps_count").format(count=len(games)))
        self.update_stats(games)


    # -------------------------
    # DATA
    # -------------------------
    def refresh_games(self):
        self.status.set_text(tr("loading_apps"))
        self.toast.info(tr("loading_apps"))
        self.spinner.set_visible(True)
        self.spinner.start()

        def worker():
            try:
                games = list_programs_ux(self.lang) or []
            except Exception as e:
                GLib.idle_add(self._on_refresh_error, str(e))
                return
            GLib.idle_add(self._on_games_loaded, games)

        threading.Thread(target=worker, daemon=True).start()


    def _on_refresh_error(self, error_msg):
        self.spinner.stop()
        self.spinner.set_visible(False)
        self.status.set_text(tr("loading_failed"))
        self.toast.error(tr("loading_failed_detail").format(error=error_msg))
        return False


    def _on_games_loaded(self, games):
        self.spinner.stop()
        self.spinner.set_visible(False)

        # Plus de liste de champs à tenir à jour ici : tout ce que fournit
        # backend.list_programs_ux traverse (voir library.normalize_game).
        self.games = library.normalize_games(games)

        if hasattr(self, "game_list"):
            filtered = (
                filter_games(self.games, self.search.get_text())
                if hasattr(self, "search")
                else self.games
            )
            #self.game_list.set_games(filtered)
            self._set_game_views(filtered)
            self.update_stats(filtered)

            if hasattr(self, "recent_carousel"):
                self.recent_carousel.set_games(self.get_recent_games(self.games, 20))
            if hasattr(self, "favorites_carousel"):
                self.favorites_carousel.set_games(self.get_favorite_games(self.games, 20))

        self.status.set_text(
            tr("apps_installed").format(count=len(self.games))
            if self.games else tr("no_apps_found")
        )
        self.status.add_css_class("label-bottom")

        # Dernières sessions de jeu (une seule fois par lancement)
        self._show_welcome_toast()

        # `proton-autogen addux` : ouvre l'éditeur du jeu demandé (si besoin)
        self._addux_after_load()

        # Check System Status :
        threading.Thread(
            target=self._check_system_status,
            daemon=True
        ).start()

        return False


# -----------------------------
# GTK APPLICATION
# -----------------------------
class ProtonAutogenApp(Gtk.Application):

    def __init__(self):
        super().__init__(application_id="io.github.N3oRay.ProtonAutogen")

        base = os.path.dirname(__file__)
        # CSS provider réutilisable
        self.css_provider = Gtk.CssProvider()
        # map des fichiers CSS (assure-toi que les fichiers existent dans assets/)
        style_map = STYLE_CSS
        self._style_map = style_map

        # charge le thème sauvegardé (ou défaut)
        saved = load_saved_theme()
        if saved not in AVAILABLE_THEMES:
            saved = DEFAULT_THEME
        self.current_style = saved

        # applique le thème initial
        self.apply_style(self.current_style)

    def apply_style(self, style_name):

        path = self._style_map.get(style_name)
        if not path:
            return

        display = Gdk.Display.get_default()
        if display is None:
            return

        # Retire l'ancien provider
        if hasattr(self, "css_provider") and self.css_provider:
            Gtk.StyleContext.remove_provider_for_display(
                display,
                self.css_provider
            )

        # Nouveau provider propre
        provider = Gtk.CssProvider()

        try:
            if load_reduced_effects():
                # « Effets visuels réduits » : le thème est allégé en mémoire
                # (ombres floues des lignes/cartes) ; le fichier sur disque
                # n'est pas modifié. Voir ux/css_perf.py.
                with open(path, encoding="utf-8") as css_file:
                    load_css_text(provider, optimize_css(css_file.read()))
            else:
                provider.load_from_path(path)
        except Exception as e:
            print(f"[WARN] CSS error {path}: {e}")
            return

        Gtk.StyleContext.add_provider_for_display(
            display,
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.css_provider = provider
        self.current_style = style_name

        save_theme(style_name)

    def cycle_style(self):
        # choisis l'indice suivant dans AVAILABLE_THEMES et applique
        try:
            idx = AVAILABLE_THEMES.index(self.current_style)
        except ValueError:
            idx = 0
        next_idx = (idx + 1) % len(AVAILABLE_THEMES)
        next_theme = AVAILABLE_THEMES[next_idx]
        self.apply_style(next_theme)

    def do_activate(self):
        self._create_actions()
        win = Dashboard(self)

        # Demande `proton-autogen addux` reçue au démarrage (voir start_dashboard)
        pending = getattr(self, "pending_addux_path", None)
        if pending:
            self.pending_addux_path = None
            win.addux_open(pending, refresh=False)

        win.present()


    def _create_actions(self):

        # `proton-autogen addux` depuis une UX déjà ouverte (action app.addux)
        register_addux_action(self)

        # Menu « Mise à jour Proton » : ouvre ProtonPlus ou propose de l'installer (app.proton_update)
        register_proton_update_action(self)

        # Menu « Configuration Steam » : installer / désinstaller l'outil Steam (app.steam_config)
        register_steam_action(self)

        # Mangohud SENSORS
        mgh = Gio.SimpleAction.new("mangohud", None)

        def open_mgh(*a):
            win = self.get_active_window()
            if win:
                win.show_mangohud_advice_dialog()

        mgh.connect("activate", open_mgh)
        self.add_action(mgh)

        # SENSORS
        sensors = Gio.SimpleAction.new("sensors", None)

        def open_sensors(*a):
            win = self.get_active_window()
            if win:
                win.show_sensors_dialog()

        sensors.connect("activate", open_sensors)
        self.add_action(sensors)

        # DIAGNOSTIC
        diag = Gio.SimpleAction.new("diag", None)

        def open_diag(*args):
            win = self.get_active_window()
            if win:
                win.show_diagnostic_dialog()

        diag.connect("activate", open_diag)
        self.add_action(diag)

        # HELP
        help_ = Gio.SimpleAction.new("help", None)

        def open_help(*a):
            win = self.get_active_window()
            if win:
                win.show_help_dialog()

        help_.connect("activate", open_help)
        self.add_action(help_)

        # ABOUT
        about = Gio.SimpleAction.new("about", None)

        def open_about(*a):
            win = self.get_active_window()
            if win:
                win.show_about_dialog()

        about.connect("activate", open_about)
        self.add_action(about)

        # ABOUT PROTON
        about_proton = Gio.SimpleAction.new("aboutproton", None)

        def open_about_proton(*a):
            win = self.get_active_window()
            if win:
                win.show_about_proton_dialog()

        about_proton.connect("activate", open_about_proton)
        self.add_action(about_proton)

        # Requis
        requis = Gio.SimpleAction.new("requis", None)

        def open_requis(*a):
            win = self.get_active_window()
            if win:
                win.show_requis_dialog()

        requis.connect("activate", open_requis)
        self.add_action(requis)

        # SETTINGS
        settings = Gio.SimpleAction.new("settings", None)

        def open_settings(*a):
            win = self.get_active_window()
            if win:
                win.show_settings_dialog()

        settings.connect("activate", open_settings)
        self.add_action(settings)

        # -------------------------
        # ZOOM VUE GRILLE (icônes)
        # -------------------------
        def zoomable_view(win):
            """Vue à zoomer : la Bibliothèque si elle est affichée, sinon
            la grille d'icônes (comportement historique)."""
            if win is None:
                return None
            stack = getattr(win, "game_view_stack", None)
            if stack is not None and stack.get_visible_child_name() == "biblio":
                return getattr(win, "game_biblio", None)
            return getattr(win, "game_grid", None)

        grid_zoom_in = Gio.SimpleAction.new("grid-zoom-in", None)

        def on_grid_zoom_in(*a):
            view = zoomable_view(self.get_active_window())
            if view:
                view.zoom_in()

        grid_zoom_in.connect("activate", on_grid_zoom_in)
        self.add_action(grid_zoom_in)

        grid_zoom_out = Gio.SimpleAction.new("grid-zoom-out", None)

        def on_grid_zoom_out(*a):
            view = zoomable_view(self.get_active_window())
            if view:
                view.zoom_out()

        grid_zoom_out.connect("activate", on_grid_zoom_out)
        self.add_action(grid_zoom_out)

        # -------------------------
        # RACCOURCIS CLAVIER (fenêtre récapitulative)
        # -------------------------
        shortcuts = Gio.SimpleAction.new("shortcuts", None)

        def open_shortcuts(*a):
            win = self.get_active_window()
            if win and hasattr(win, "show_shortcuts_window"):
                win.show_shortcuts_window()

        shortcuts.connect("activate", open_shortcuts)
        self.add_action(shortcuts)


        # -------------------------
        # SHORTCUTS
        # -------------------------
        self.set_accels_for_action("app.diag", ["<Ctrl>D"])
        self.set_accels_for_action("app.help", ["F1"])
        self.set_accels_for_action("app.sensors", ["F2"])
        self.set_accels_for_action("app.mangohud", ["F3"])
        self.set_accels_for_action("app.requis", ["F4"])
        self.set_accels_for_action("app.aboutproton", ["F5"])
        self.set_accels_for_action("app.about", ["F6"])
        self.set_accels_for_action("app.settings", ["<Ctrl>comma"])

        # <Ctrl>plus nécessite Shift sur la plupart des dispositions
        # clavier (le "+" partage sa touche avec "="); <Ctrl>equal et le
        # pavé numérique (<Ctrl>KP_Add) sont ajoutés pour que le
        # raccourci fonctionne sans avoir à jongler avec Shift.
        self.set_accels_for_action(
            "app.grid-zoom-in", ["<Ctrl>plus", "<Ctrl>equal", "<Ctrl>KP_Add"]
        )
        self.set_accels_for_action(
            "app.grid-zoom-out", ["<Ctrl>minus", "<Ctrl>KP_Subtract"]
        )

        # Convention GNOME standard pour "afficher les raccourcis
        # clavier" : Ctrl+? (Ctrl+Maj+/ sur la plupart des dispositions)
        # et Ctrl+/ directement pour les dispositions où le point
        # d'interrogation n'est pas accessible sans modificateur en plus.
        self.set_accels_for_action(
            "app.shortcuts", ["<Ctrl>question", "<Ctrl>slash"]
        )


def start_dashboard(open_path=None):
    """Lance l'UX. open_path : programme dont l'éditeur doit s'ouvrir."""
    app = ProtonAutogenApp()

    if open_path:
        app.pending_addux_path = open_path

        # UX déjà ouverte dans un autre processus : on lui délègue la demande
        # (pas de seconde fenêtre) puis on quitte.
        app.register(None)
        if app.get_is_remote():
            app.activate_action("addux", GLib.Variant("s", open_path))
            try:
                # Le processus va se terminer : on s'assure que le message
                # D-Bus est bien parti.
                app.get_dbus_connection().flush_sync(None)
            except Exception:
                pass
            return

    app.run()
