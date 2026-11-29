#!/usr/bin/env python3
# game_list.py
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gdk, Pango, GObject, Gio
from proton_autogen.stats import get_game_badges
from proton_autogen.i18n import tr, set_language
from proton_autogen.ux.icon_manager import load_game_icon
from proton_autogen.ux.widgets.steam_badge import (
    BADGE_TYPE as STEAM_BADGE_TYPE, is_steam_game, make_steam_icon,
    steam_type_text, with_steam_badge,
)
from proton_autogen.ux.widgets.game_more_menu import (
    ACTION_EXPORT_BOTTLES, ACTION_EXPORT_LUTRIS, ACTION_OPEN_FOLDER, ACTION_REMOVE,
    build_more_menu, make_more_button,
)

LUTRIS_EXPORT_ENABLED = True


class GameItem(GObject.GObject):
    """Wrapper GObject autour d'un dict 'game', requis par Gio.ListStore."""

    def __init__(self, game_data):
        super().__init__()
        self.data = game_data


class GameList(Gtk.Box):

    def __init__(self, on_launch=None, on_edit=None, on_delete=None,
                 on_export_lutris=None, on_refresh=None, on_install=None,
                 on_protondb=None, lang="en", on_open_folder=None,
                 on_export_bottles=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        self.on_launch = on_launch
        self.on_edit = on_edit
        self.on_delete = on_delete
        self.on_export_lutris = on_export_lutris
        self.on_open_folder = on_open_folder
        self.on_export_bottles = on_export_bottles
        self.on_install = on_install   # <-- nouveau
        self.on_protondb = on_protondb   # <-- nouveau
        self.refresh_games = on_refresh
        self.lang = lang
        set_language(self.lang)

        self.games = []
        self.store = Gio.ListStore(item_type=GameItem)
        self.path_index = {}  # path -> index dans le store

        selection_model = Gtk.NoSelection(model=self.store)

        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self._on_setup)
        factory.connect("bind", self._on_bind)
        factory.connect("unbind", self._on_unbind)

        self.list_view = Gtk.ListView(model=selection_model, factory=factory)
        self.list_view.add_css_class("game-list")

        scroll = Gtk.ScrolledWindow()
        scroll.add_css_class("game-scroll")
        scroll.set_vexpand(True)
        scroll.set_child(self.list_view)

        self.append(scroll)

    # -------------------------
    # PUBLIC API
    # -------------------------
    def set_games(self, games):
        self.games = games
        self.refresh()

    def refresh(self):
        self.store.remove_all()
        self.path_index.clear()

        for i, game in enumerate(self.games):
            self.store.append(GameItem(game))
            self.path_index[game.get("path")] = i

    def update_game(self, updated_game):
        path = updated_game.get("path")
        if not path or path not in self.path_index:
            return

        index = self.path_index[path]
        item = self.store.get_item(index)
        if item is None:
            return

        item.data = updated_game
        # Force le ré-affichage de cette ligne (déclenche unbind + bind)
        self.store.items_changed(index, 1, 1)

    # -------------------------
    # FACTORY: SETUP (construction des widgets, une fois par ligne recyclée)
    # -------------------------
    def _on_setup(self, factory, list_item):
        container = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        container.add_css_class("game-container")
        container.set_margin_top(6)
        container.set_margin_bottom(6)
        container.set_margin_start(1)
        container.set_margin_end(1)

        left_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        left_box.set_valign(Gtk.Align.CENTER)

        icon_holder = Gtk.Box()  # l'icône réelle est injectée au bind (dépend du jeu)

        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        info_box.set_hexpand(True)
        info_box.set_valign(Gtk.Align.CENTER)
        # info_box.set_size_request(300, -1)

        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        header_box.set_halign(Gtk.Align.START)

        title = self._make_label("", "title-4")
        badges_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        badges_box.set_halign(Gtk.Align.START)
        badges_box.add_css_class("badges")

        header_box.append(title)
        header_box.append(badges_box)

        subtitle = self._make_label("", "dim-label1")
        subtitle1 = self._make_label("", "dim-label1")
        subtitle2 = self._make_label("", "dim-label2", wrap=True)
        subtitle3 = self._make_label("", "dim-label2", wrap=True)

        info_box.append(header_box)
        info_box.append(subtitle)
        info_box.append(subtitle1)
        info_box.append(subtitle2)
        info_box.append(subtitle3)

        left_box.append(icon_holder)
        left_box.append(info_box)

        # Menu ⋮ : Ouvrir le dossier, Exporter vers Lutris / Bottles, Retirer de la
        # bibliothèque. Le popover est construit une seule fois (la ligne est
        # recyclée) : il agit sur container.game, renseigné au bind.
        more_popover = build_more_menu(
            lambda name: self._more_action(container, name),
            lutris_enabled=LUTRIS_EXPORT_ENABLED,
        )
        btn_more = make_more_button(more_popover, css_classes=("btn-export",))

        # bouton creation de raccourci bureau:
        btn_install = Gtk.Button()
        btn_install.set_icon_name("system-run-symbolic")
        btn_install.add_css_class("btn-install")
        btn_install.set_valign(Gtk.Align.CENTER)
        btn_install.set_size_request(24, 18)
        btn_install.set_tooltip_text(tr("install_shortcut"))

        # bouton launch:
        btn_launch = Gtk.Button(label="▶")
        btn_launch.add_css_class("btn-launch")
        btn_launch.set_valign(Gtk.Align.CENTER)
        btn_launch.set_size_request(24, 18)

        # bouton edit:
        btn_edit = Gtk.Button(label=tr("edit"))
        btn_edit.add_css_class("btn-edit")
        btn_edit.set_valign(Gtk.Align.CENTER)
        btn_edit.set_size_request(80, 18)

        container.append(left_box)
        container.append(btn_install)
        container.append(btn_edit)
        container.append(btn_launch)
        container.append(btn_more)

        # Références gardées sur le container pour être réutilisées au bind()
        container.icon_holder = icon_holder
        container.title_label = title
        container.badges_box = badges_box
        container.subtitle_label = subtitle
        container.subtitle1_label = subtitle1
        container.subtitle2_label = subtitle2
        container.subtitle3_label = subtitle3
        container.btn_more = btn_more
        container.game = None   # jeu de la ligne, renseigné au bind
        container.btn_launch = btn_launch
        container.btn_install = btn_install     # <-- nouveau
        container.btn_edit = btn_edit
        container.handler_ids = {}  # signal handlers connectés au bind, à retirer à l'unbind

        list_item.set_child(container)

    # -------------------------
    # FACTORY: BIND (remplissage des données pour la ligne visible)
    # -------------------------
    def _on_bind(self, factory, list_item):
        item = list_item.get_item()
        container = list_item.get_child()
        game = item.data

        # ICON
        icon = load_game_icon(game, size=48)
        icon.set_size_request(48, 48)
        icon.add_css_class("game-icon")

        old_icon = container.icon_holder.get_first_child()
        if old_icon:
            container.icon_holder.remove(old_icon)
        container.icon_holder.append(icon)

        # TEXTE
        container.title_label.set_text(game.get("name", "Unknown"))
        container.subtitle_label.set_text(self._format_subtitle(game))
        container.subtitle1_label.set_text(self._format_subtitle_options(game))
        container.subtitle2_label.set_text(self._format_subtitle_path(game))
        container.subtitle3_label.set_text(self._format_subtitle_env(game))

        # BADGES
        child = container.badges_box.get_first_child()
        while child:
            next_child = child.get_next_sibling()
            container.badges_box.remove(child)
            child = next_child

        for b in self._format_badges(game):
            container.badges_box.append(self._create_badge(b, game))

        # CALLBACKS (connectés au bind, retirés à l'unbind pour éviter les doublons)
        container.game = game
        container.handler_ids["launch"] = container.btn_launch.connect(
            "clicked", lambda _b: self._launch(item.data)
        )
        container.handler_ids["edit"] = container.btn_edit.connect(
            "clicked", lambda _b: self._edit(item.data)
        )
        #nouveau bouton create shortcut install
        container.handler_ids["install"] = container.btn_install.connect(
            "clicked", lambda _b: self._install(item.data)
        )

    # -------------------------
    # FACTORY: UNBIND (nettoyage avant recyclage de la ligne)
    # -------------------------
    def _on_unbind(self, factory, list_item):
        container = list_item.get_child()
        if not container:
            return

        for name, btn in (
            ("install", container.btn_install),   # <-- nouveau
            ("launch", container.btn_launch),
            ("edit", container.btn_edit),
        ):
            handler_id = container.handler_ids.pop(name, None)
            if handler_id is not None and btn is not None:
                btn.disconnect(handler_id)

        # Ligne recyclée : fermer un éventuel menu ⋮ resté ouvert et oublier le jeu.
        container.btn_more.popdown()
        container.game = None

    # -------------------------
    # BADGES  protondb
    # -------------------------
    def _format_badges(self, game):
        badges = list(get_game_badges(game, self.lang))
        protondb_info = game.get("protondb")

        if protondb_info:
            badges.insert(0, {
                "type": "protondb",
                "label": f"{protondb_info.emoji}",
                "text": f"ProtonDB — confiance : {protondb_info.tier.upper()} - {protondb_info.confidence} ({protondb_info.total_votes} rapports)",
                "css": ["badge-protondb"],
            })

        # Jeu enregistré depuis Steam : icône Steam en tête des badges.
        return with_steam_badge(badges, game)

    # -------------------------
    # BADGES
    # -------------------------
    def _create_badge(self, b, game=None):
        if b.get("type") == STEAM_BADGE_TYPE:
            return make_steam_icon()

        label_text = b.get("label", "")
        label = Gtk.Label(label=label_text)
        label.add_css_class("badge")
        css = b.get("css")

        if isinstance(css, str):
            css = [css]

        if isinstance(css, list):
            for c in css:
                if isinstance(c, str) and c.strip():
                    label.add_css_class(c.strip())

        tooltip = b.get("text")
        if isinstance(tooltip, str) and tooltip.strip():
            label.set_tooltip_text(tooltip.strip())

        label.set_name(f"badge-{b.get('type', 'unknown')}")

        # Badge ProtonDB : cliquable, ouvre le dialogue de détail
        # (show_protondb_dialog côté Dashboard, via self.on_protondb).
        #
        # Gtk.Button plutôt que Gtk.Label + GestureClick : focusable au
        # Tab, activable au clavier (Entrée/Espace), et annoncé comme
        # "bouton" avec un nom accessible complet par les lecteurs
        # d'écran (Orca) — un Label cliqué à la souris n'offre aucun de
        # ces trois points.
        if b.get("type") == "protondb" and game is not None:
            button = Gtk.Button()
            button.set_has_frame(False)
            button.add_css_class("flat")
            button.add_css_class("badge-clickable")
            button.set_cursor(Gdk.Cursor.new_from_name("pointer"))
            button.set_child(label)

            accessible_name = tooltip.strip() if isinstance(tooltip, str) and tooltip.strip() else "ProtonDB"
            button.set_tooltip_text(accessible_name)
            button.update_property(
                [Gtk.AccessibleProperty.LABEL],
                [accessible_name],
            )

            button.connect("clicked", lambda *_: self._on_protondb_clicked(game))

            return button

        return label

    def _make_label(self, text, css_class, wrap=False):
        label = Gtk.Label(label=text, xalign=0)
        label.set_halign(Gtk.Align.FILL)
        label.set_valign(Gtk.Align.CENTER)
        label.set_hexpand(True)

        label.add_css_class(css_class)

        if wrap:
            # Les informations secondaires restent sur une ligne
            # et sont tronquées proprement si nécessaire.
            label.set_wrap(False)
            label.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            label.set_single_line_mode(True)
            label.set_selectable(True)
        else:
            label.set_ellipsize(Pango.EllipsizeMode.END)
            label.set_single_line_mode(True)

        return label


    # -------------------------
    # FORMAT
    # -------------------------
    def _format_subtitle(self, game):
        profile = game.get("exe_type", "auto")
        proton = game.get("proton", "")
        proton_name = proton.split("/")[-1] if proton else "default"
        text = f"Profile: {profile} | Proton: {proton_name}"
        if is_steam_game(game):
            text = f"{steam_type_text()} | {text}"
        return text

    def _format_subtitle_options(self, game):
        # Fix: game.get("prefix") peut valoir None (pas seulement absent)
        prefix = (game.get("prefix") or {}).get("name", "main")

        features = game.get("features", {})
        options = []
        if features.get("mangohud"):
            fps_limit = features.get("fps_limit")
            if fps_limit:
                options.append(f"MangoHud ({fps_limit} fps)")
            else:
                options.append("MangoHud")
        if features.get("gamemode"):
            options.append("GameMode")
        if features.get("gamescope"):
            options.append("GameScope")

        features_text = ", ".join(options) if options else "None"
        return f"Prefix: {prefix} | Features: {features_text}"

    def _format_subtitle_path(self, game):
        return game.get("path", "")

    def _format_subtitle_env(self, game):
        env = game.get("env", {}) or {}
        if not env:
            return ""

        pairs = ", ".join(f"{k}={v}" for k, v in env.items())
        return f"{tr('env_vars')}: {pairs}"

    # -------------------------
    # CALLBACKS
    # -------------------------
    def _delete(self, game):
        if self.on_delete:
            self.on_delete(game)

    def _export_lutris(self, game):
        if self.on_export_lutris:
            self.on_export_lutris(game)

    def _open_folder(self, game):
        if self.on_open_folder:
            self.on_open_folder(game)

    def _export_bottles(self, game):
        if self.on_export_bottles:
            self.on_export_bottles(game)

    def _more_action(self, container, name):
        """Action choisie dans le menu ⋮ d'une ligne."""
        game = getattr(container, "game", None)
        if not game:
            return
        {
            ACTION_OPEN_FOLDER: self._open_folder,
            ACTION_EXPORT_LUTRIS: self._export_lutris,
            ACTION_EXPORT_BOTTLES: self._export_bottles,
            ACTION_REMOVE: self._delete,
        }[name](game)

    def _launch(self, game):
        if self.on_launch:
            self.on_launch(game)

    def _edit(self, game):
        if self.on_edit:
            self.on_edit(game)

    def _install(self, game):
        if self.on_install:
            self.on_install(game)

    def _on_protondb_clicked(self, game):
        if self.on_protondb:
            self.on_protondb(game)
