"""Toast d'accueil : dernières sessions de jeu (pur, sans GTK ni disque)."""

import pytest

from proton_autogen.ux.dashboard_welcome import (
    DashboardWelcomeMixin, format_session, welcome_message,
)

pytestmark = pytest.mark.unit


def game(name, last_launch, last_session):
    return {"name": name, "playtime": {"last_launch": last_launch,
                                       "last_session": last_session}}


GAMES = [
    game("Old", "2026-12-01T20:00:00", 600),
    game("Newest", "2026-12-17T21:00:00", 5000),
    game("Middle", "2026-12-10T18:30:00", 90),
    game("Never played", None, 0),
    game("Four", "2026-12-05T10:00:00", 3600),
]


@pytest.mark.parametrize("seconds, expected", [
    (0, "<1m"), (59, "<1m"), (60, "1m"), (1380, "23m"),
    (3600, "1h 00m"), (4980, "1h 23m"), (-5, "<1m"),
])
def test_format_session(seconds, expected):
    assert format_session(seconds) == expected


def test_most_recent_first_limited_to_three():
    lines = welcome_message(GAMES).splitlines()
    assert lines[0].startswith("🎮")
    assert lines[1:] == ["• Newest — 1h 23m", "• Middle — 1m", "• Four — 1h 00m"]


def test_games_without_a_session_are_skipped():
    games = [game("A", "2026-12-17T21:00:00", 0), game("B", "2026-12-16T21:00:00", 120)]
    assert welcome_message(games).splitlines()[1:] == ["• B — 2m"]


@pytest.mark.parametrize("games", [[], [game("A", None, 0)], [{"name": "A"}]])
def test_nothing_to_show(games):
    assert welcome_message(games) == ""


def test_toast_is_shown_only_once():
    class Toast:
        shown = []
        def show(self, **kw): self.shown.append(kw)

    class Window(DashboardWelcomeMixin):
        games, toast = GAMES, Toast()

    window = Window()
    window._show_welcome_toast()
    window._show_welcome_toast()
    assert len(Window.toast.shown) == 1
    assert Window.toast.shown[0]["message"].startswith("🎮")


def test_every_locale_has_the_title():
    import json
    from pathlib import Path
    import proton_autogen
    folder = Path(proton_autogen.__file__).parent / "locales"
    for path in folder.glob("*.json"):
        if "_" not in path.name:
            assert json.loads(path.read_text(encoding="utf-8")).get("welcome_last_sessions"), path.name
