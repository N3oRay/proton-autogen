"""Jeux lancés depuis Steam : détection, filtre des redistribuables, enregistrement.

Aucun accès à une vraie config / un vrai préfixe / un vrai Proton : tout se passe
dans un dossier temporaire (même principe que test_auto_register.py).
"""

import json
import os

import pytest

from proton_autogen import auto_register, backend, core, editor, loader
from proton_autogen.utils import steam_games as sg

pytestmark = pytest.mark.unit


# --- une bibliothèque Steam factice ------------------------------------------------- #

ACF = """"AppState"
{
\t"appid"\t\t"{appid}"
\t"Universe"\t\t"1"
\t"name"\t\t"{name}"
\t"StateFlags"\t\t"4"
\t"installdir"\t\t"{installdir}"
\t"UserConfig"
\t{
\t\t"language"\t\t"english"
\t}
}
"""


@pytest.fixture
def library(tmp_path):
    steamapps = tmp_path / "SteamLibrary" / "steamapps"
    install = steamapps / "common" / "Red Alert 2"
    install.mkdir(parents=True)
    exe = install / "ra2.exe"
    exe.write_bytes(b"MZ")
    (steamapps / "compatdata" / "2229840").mkdir(parents=True)
    return {
        "steamapps": steamapps, "install": install, "exe": str(exe),
        "prefix": str(steamapps / "compatdata" / "2229840"),
    }


def write_manifest(steamapps, appid="2229840", name="Command & Conquer™ Red Alert 2",
                   installdir="Red Alert 2"):
    (steamapps / f"appmanifest_{appid}.acf").write_text(
        ACF.replace("{appid}", appid).replace("{name}", name).replace("{installdir}", installdir),
        encoding="utf-8")


def steam_env(library, **over):
    env = {
        "SteamAppId": "2229840", "SteamGameId": "2229840",
        "STEAM_COMPAT_DATA_PATH": library["prefix"],
        "STEAM_COMPAT_INSTALL_PATH": str(library["install"]),
    }
    env.update(over)
    return env


# --- contexte Steam --------------------------------------------------------------------- #

def test_no_steam_environment_means_no_launch():
    assert sg.steam_launch_from_env({}) is None
    assert sg.steam_launch_from_env({"HOME": "/x", "PATH": "/bin"}) is None
    assert sg.steam_launch_from_env({"SteamAppId": "", "STEAM_COMPAT_DATA_PATH": " "}) is None


def test_launch_reads_the_steam_variables(library):
    launch = sg.steam_launch_from_env(steam_env(library))
    assert launch == sg.SteamLaunch(
        appid="2229840", game_id="2229840", prefix=library["prefix"],
        install_path=str(library["install"]))


def test_non_steam_shortcut_has_no_appid(library):
    launch = sg.steam_launch_from_env(steam_env(library, SteamAppId="0", SteamGameId="4294967295"))
    assert launch.appid is None and launch.game_id == "4294967295"


def test_prefix_alone_is_enough_to_recognise_steam():
    launch = sg.steam_launch_from_env({"STEAM_COMPAT_DATA_PATH": "/x/compatdata/9"})
    assert launch is not None and launch.appid is None and launch.prefix == "/x/compatdata/9"


def test_launch_reads_the_process_environment_by_default(library, monkeypatch):
    for key, value in steam_env(library).items():
        monkeypatch.setenv(key, value)
    assert sg.steam_launch_from_env().appid == "2229840"


# --- nom du jeu ---------------------------------------------------------------------------- #

def test_name_comes_from_the_steam_manifest(library):
    write_manifest(library["steamapps"])
    launch = sg.steam_launch_from_env(steam_env(library))
    assert sg.steam_game_name(launch) == "Command & Conquer™ Red Alert 2"


def test_name_handles_escaped_quotes(library):
    write_manifest(library["steamapps"], name='Say \\"Hello\\"')
    assert sg.steam_game_name(sg.steam_launch_from_env(steam_env(library))) == 'Say "Hello"'


def test_name_found_through_the_prefix_when_install_path_is_missing(library):
    write_manifest(library["steamapps"])
    launch = sg.steam_launch_from_env(steam_env(library, STEAM_COMPAT_INSTALL_PATH=""))
    assert sg.steam_game_name(launch) == "Command & Conquer™ Red Alert 2"


def test_name_falls_back_to_the_install_folder(library):
    launch = sg.steam_launch_from_env(steam_env(library))   # pas de manifeste
    assert sg.steam_game_name(launch) == "Red Alert 2"


def test_name_is_none_without_any_hint(tmp_path):
    exe_dir = tmp_path / "somewhere"
    launch = sg.steam_launch_from_env({"SteamGameId": "1", "STEAM_COMPAT_INSTALL_PATH": str(exe_dir)})
    assert sg.steam_game_name(launch) is None


def test_manifest_of_another_app_is_ignored(library):
    write_manifest(library["steamapps"], appid="1", name="Other game")
    assert sg.steam_game_name(sg.steam_launch_from_env(steam_env(library))) == "Red Alert 2"


# --- jeu ou programme auxiliaire ? ------------------------------------------------------------- #

@pytest.mark.parametrize("path", [
    "/lib/steamapps/common/Steamworks Shared/_CommonRedist/vcredist/2015/vc_redist.x64.exe",
    "/lib/steamapps/common/Game/_CommonRedist/DirectX/Jun2010/DXSETUP.exe",
    "/lib/steamapps/common/Game/redist/vcredist_x86.exe",
    "/lib/steamapps/common/Game/Redist/dotnetfx35setup.exe",
    "/lib/steamapps/common/Game/installscript/setup.exe",
    "/lib/steamapps/common/Game/oalinst.exe",
    "/lib/steamapps/common/Game/PhysX_9.13_SystemSoftware.exe",
    "/lib/steamapps/common/Game/dotnet-runtime-6.0.5-win-x64.exe",
    "/lib/steamapps/common/Game/windowsdesktop-runtime-8.0.exe",
    "/lib/steamapps/common/Game/ndp48-web.exe",
])
def test_helper_programs_are_recognised(path):
    assert sg.is_helper_executable(path)


@pytest.mark.parametrize("path", [
    "/lib/steamapps/common/Game/Game.exe",
    "/lib/steamapps/common/Game/bin/win64/Game-Win64-Shipping.exe",
    "/lib/steamapps/common/Districts/Districts.exe",
    "/lib/steamapps/common/Game/launcher.exe",
    "/lib/steamapps/common/Game/Game Editor.exe",
])
def test_games_are_not_helpers(path):
    assert not sg.is_helper_executable(path)


def test_a_real_game_must_run_from_its_own_install_folder(library):
    launch = sg.steam_launch_from_env(steam_env(library))
    assert not sg.is_helper_executable(library["exe"], launch)
    other = library["steamapps"] / "common" / "Another Game" / "other.exe"
    assert sg.is_helper_executable(str(other), launch)       # hors du dossier du jeu


def test_non_steam_shortcut_may_run_from_anywhere(tmp_path):
    exe = tmp_path / "Games" / "Foo" / "foo.exe"
    launch = sg.steam_launch_from_env({
        "SteamGameId": "4294967295", "STEAM_COMPAT_INSTALL_PATH": str(tmp_path / "Games")})
    assert not sg.is_helper_executable(str(exe), launch)


def test_should_register(library):
    launch = sg.steam_launch_from_env(steam_env(library))
    assert sg.should_register(library["exe"], launch)
    assert not sg.should_register(library["exe"], None)       # pas lancé par Steam
    redist = str(library["install"] / "_CommonRedist" / "vc_redist.x64.exe")
    assert not sg.should_register(redist, launch)


# --- enregistrement : clés ajoutées --------------------------------------------------------------- #

def test_record_extra_for_a_steam_game(library):
    write_manifest(library["steamapps"])
    extra = sg.build_record_extra(library["exe"], sg.steam_launch_from_env(steam_env(library)))
    assert extra == {
        "source": "steam",
        "name": "Command & Conquer™ Red Alert 2",
        "app_id": "2229840",
        "steam": {"appid": "2229840", "prefix": library["prefix"],
                  "install_path": str(library["install"])},
    }


def test_record_extra_for_a_non_steam_shortcut(tmp_path):
    launch = sg.steam_launch_from_env({
        "SteamGameId": "4294967295", "STEAM_COMPAT_DATA_PATH": "/x/compatdata/4294967295"})
    extra = sg.build_record_extra(str(tmp_path / "f.exe"), launch)
    assert extra["source"] == "steam"
    assert "app_id" not in extra and "name" not in extra       # rien d'inventé
    assert extra["steam"] == {"prefix": "/x/compatdata/4294967295"}


def test_reading_a_configuration():
    config = {"source": "steam", "steam": {"prefix": "/p/compatdata/1"}}
    assert sg.is_steam_game(config) and sg.steam_prefix(config) == "/p/compatdata/1"
    for other in (None, {}, {"source": "lutris"}, {"steam": {"prefix": "/x"}}):
        assert not sg.is_steam_game(other)
    for missing in (None, {}, {"steam": None}, {"steam": {}}, {"steam": {"prefix": " "}}):
        assert sg.steam_prefix(missing) is None


# --- ensure_game_config : création, jamais de réécriture ----------------------------------------------- #

@pytest.fixture
def env(tmp_path, monkeypatch, library):
    games = tmp_path / "games"
    prefixes = tmp_path / "env"
    for module in (loader, editor):
        monkeypatch.setattr(module, "CONFIG_DIR", str(games))
    for module in (core, editor):
        monkeypatch.setattr(module, "load_prefix_dir", lambda: str(prefixes))
    monkeypatch.setattr(editor, "find_proton", lambda: {"path": "/fake/GE-Proton"})
    monkeypatch.setattr(editor, "detect_exe_type", lambda _p: "dx11")
    return {"games": games, "prefixes": prefixes, **library}


def configs(env):
    return sorted(env["games"].glob("*.json")) if env["games"].exists() else []


def steam_launch(env):
    return sg.steam_launch_from_env(steam_env(env))


def test_steam_launch_creates_a_steam_record(env):
    write_manifest(env["steamapps"])
    config = auto_register.ensure_game_config(env["exe"], "main", steam=steam_launch(env))

    saved = json.loads(configs(env)[0].read_text())
    assert config is not None and len(configs(env)) == 1
    assert saved["source"] == "steam"
    assert saved["name"] == "Command & Conquer™ Red Alert 2"
    assert saved["app_id"] == "2229840"
    assert saved["steam"]["prefix"] == env["prefix"]
    # le reste d'une configuration normale est là, avec le préfixe PROTON-AUTOGEN
    assert saved["path"] == env["exe"] and saved["proton"] == "/fake/GE-Proton"
    assert saved["prefix"] == {"name": "main", "path": str(env["prefixes"] / "main")}
    assert saved["features"]["mangohud"] is False and saved["env"] == {"DXVK_ASYNC": "1"}


def test_steam_launch_does_not_touch_an_existing_record(env):
    path, _gid = loader.get_game_config_path(env["exe"])
    path.parent.mkdir(parents=True)
    original = '{"name": "Mon réglage", "path": "%s", "proton": "mine"}' % env["exe"]
    path.write_text(original)

    config = auto_register.ensure_game_config(env["exe"], "main", steam=steam_launch(env))

    assert config["name"] == "Mon réglage"
    assert path.read_text() == original                 # octet pour octet
    assert "source" not in json.loads(path.read_text())


def test_second_steam_launch_does_not_create_or_rewrite(env):
    first = auto_register.ensure_game_config(env["exe"], "main", steam=steam_launch(env))
    path = configs(env)[0]
    content = path.read_text()
    second = auto_register.ensure_game_config(env["exe"], "main", steam=steam_launch(env))
    assert len(configs(env)) == 1 and path.read_text() == content
    assert second["id"] == first["id"]


@pytest.mark.parametrize("helper", [
    "_CommonRedist/vcredist/2015/vc_redist.x64.exe", "redist/DXSETUP.exe", "oalinst.exe"])
def test_steam_helper_programs_are_not_registered(env, helper):
    exe = env["install"] / helper
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_bytes(b"MZ")
    assert auto_register.ensure_game_config(str(exe), "main", steam=steam_launch(env)) is None
    assert configs(env) == []


def test_without_steam_context_nothing_changes(env):
    config = auto_register.ensure_game_config(env["exe"], "main")
    saved = json.loads(configs(env)[0].read_text())
    assert "source" not in saved and "steam" not in saved
    assert saved["name"] == "ra2.exe"                  # nom par défaut inchangé
    assert config is not None


def test_registration_never_raises(env, monkeypatch):
    monkeypatch.setattr(sg, "build_record_extra", lambda *_a: 1 / 0)
    assert auto_register.ensure_game_config(env["exe"], "main", steam=steam_launch(env)) is None
    assert configs(env) == []


# --- backend.run : le contexte Steam n'est lu que pour un lancement Steam ------------------------------ #

class _Stop(Exception):
    pass


@pytest.fixture
def run_probe(monkeypatch):
    calls = []

    def fake_ensure(*args, **kwargs):
        calls.append((args, kwargs))
        raise _Stop

    monkeypatch.setattr(backend, "ensure_game_config", fake_ensure)
    monkeypatch.setattr(backend, "load_game_config", lambda _p: None)
    return calls


def test_run_from_steam_passes_the_steam_context(env, monkeypatch, run_probe):
    for key, value in steam_env(env).items():
        monkeypatch.setenv(key, value)
    with pytest.raises(_Stop):
        backend.run(env["exe"], "proton", "main", from_steam=True)
    (args, kwargs), = run_probe
    assert args == (os.path.abspath(env["exe"]), "main")
    assert kwargs["steam"].appid == "2229840" and kwargs["steam"].prefix == env["prefix"]


def test_normal_run_keeps_the_old_call(env, monkeypatch, run_probe):
    for key, value in steam_env(env).items():       # variables Steam présentes, mais pas --steam
        monkeypatch.setenv(key, value)
    with pytest.raises(_Stop):
        backend.run(env["exe"], "proton", "main")
    (args, kwargs), = run_probe
    assert args == (os.path.abspath(env["exe"]), "main") and kwargs == {}


# --- list_programs_ux : champs exposés aux vues --------------------------------------------------------- #

def test_list_programs_exposes_source_and_steam_only_for_steam_games(env, monkeypatch):
    other = env["install"] / "other.exe"
    other.write_bytes(b"MZ")
    auto_register.ensure_game_config(env["exe"], "main", steam=steam_launch(env))
    auto_register.ensure_game_config(str(other), "main")          # jeu normal

    monkeypatch.setattr(backend, "find_windows_programs_ux", lambda: [env["exe"], str(other)])
    monkeypatch.setattr(backend, "detect_steam_appid", lambda *a, **k: None)
    games = {g["path"]: g for g in backend.list_programs_ux()}

    steam, normal = games[env["exe"]], games[str(other)]
    assert steam["source"] == "steam" and steam["steam"]["prefix"] == env["prefix"]
    assert "source" not in normal and "steam" not in normal
