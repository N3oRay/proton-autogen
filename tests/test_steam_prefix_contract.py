"""Contrat documenté dans l'aide : quel préfixe est utilisé quand Steam lance un jeu ?

Exécute le vrai lanceur `proton-autogen run --steam` avec un FAUX Proton qui enregistre
l'environnement qu'il reçoit (et un faux systemd-inhibit). L'aide (section STEAM) affirme :

  - le jeu s'exécute avec le préfixe Proton-Autogen de sa configuration, pas avec le
    préfixe de Steam (steamapps/compatdata/<AppID>), qu'il soit lancé depuis Steam ou
    depuis Proton-Autogen ;
  - le premier lancement depuis Steam crée un enregistrement de type « Steam » ;
  - un enregistrement existant n'est jamais modifié.

Si l'un de ces comportements change, ce test échoue : l'aide doit alors être corrigée.
"""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "usr/bin/proton-autogen"
PYTHONPATH = ROOT / "usr/lib/python3/dist-packages"


def script(path, body):
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


@pytest.fixture
def world(tmp_path):
    home = tmp_path / "home"
    library = tmp_path / "SteamLibrary" / "steamapps"
    install = library / "common" / "My Game"
    steam_prefix = library / "compatdata" / "12345"
    proton_dir = home / ".steam/root/compatibilitytools.d/GE-Proton10-34"
    bin_dir = tmp_path / "bin"
    for d in (install, steam_prefix, proton_dir, bin_dir):
        d.mkdir(parents=True)
    exe = install / "game.exe"
    exe.write_bytes(b"MZ")
    (library / "appmanifest_12345.acf").write_text(
        '"AppState"\n{\n\t"appid"\t\t"12345"\n\t"name"\t\t"My Great Game"\n}\n')

    seen = tmp_path / "proton_env.txt"
    script(proton_dir / "proton",
           f'env | grep -E "^(WINEPREFIX|STEAM_COMPAT_DATA_PATH|SteamAppId)=" | sort > "{seen}"\n'
           f'echo "ARGS: $@" >> "{seen}"\n')
    # Pas de session systemd dans l'environnement de test : on ignore les options et on exécute.
    script(bin_dir / "systemd-inhibit",
           'while [ $# -gt 0 ]; do case "$1" in --*) shift;; *) break;; esac; done\nexec "$@"\n')

    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("Steam", "STEAM_", "WINE", "PROTON"))}
    env.update({
        "HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local/share"), "XDG_CACHE_HOME": str(home / ".cache"),
        "PATH": f"{bin_dir}:{env.get('PATH', '/usr/bin:/bin')}",
        "PYTHONPATH": str(PYTHONPATH),
    })
    return {"home": home, "exe": exe, "steam_prefix": steam_prefix, "install": install,
            "seen": seen, "env": env, "prefixes": home / "Documents/Proton/env"}


def launch(world, *args, steam):
    env = dict(world["env"])
    if steam:
        env.update({
            "SteamAppId": "12345", "SteamGameId": "12345",
            "STEAM_COMPAT_DATA_PATH": str(world["steam_prefix"]),
            "STEAM_COMPAT_INSTALL_PATH": str(world["install"]),
            "STEAM_COMPAT_CLIENT_INSTALL_PATH": str(world["home"] / ".steam/steam"),
        })
    world["seen"].unlink(missing_ok=True)
    done = subprocess.run([sys.executable, str(LAUNCHER), *args], env=env, timeout=120,
                          capture_output=True, text=True)
    assert world["seen"].exists(), done.stdout[-1500:] + done.stderr[-1500:]
    lines = world["seen"].read_text().splitlines()
    seen = dict(l.split("=", 1) for l in lines if "=" in l and not l.startswith("ARGS"))
    args_line = next(l for l in lines if l.startswith("ARGS: "))
    return seen, args_line


def configs(world):
    return sorted((world["home"] / ".config/proton-autogen/games").glob("*.json"))


def test_steam_launch_uses_the_proton_autogen_prefix_not_the_steam_one(world):
    seen, args_line = launch(world, "run", "--steam", "--", str(world["exe"]), "-windowed",
                             steam=True)
    main = str(world["prefixes"] / "main")
    assert seen["STEAM_COMPAT_DATA_PATH"] == main
    assert seen["WINEPREFIX"].startswith(main)
    assert str(world["steam_prefix"]) not in "\n".join(seen.values())
    assert seen["SteamAppId"] == "12345"                      # l'AppID de Steam est conservé
    assert args_line.endswith(f"run {world['exe']} -windowed")  # arguments du jeu transmis


def test_first_steam_launch_registers_a_steam_game(world):
    launch(world, "run", "--steam", "--", str(world["exe"]), steam=True)
    [path] = configs(world)
    config = json.loads(path.read_text())
    assert config["source"] == "steam"
    assert config["name"] == "My Great Game" and config["app_id"] == "12345"
    assert config["steam"]["prefix"] == str(world["steam_prefix"])      # « Prefix Steam »
    assert config["prefix"]["name"] == "main"                           # « Prefix » Proton-Autogen
    assert config["prefix"]["path"] == str(world["prefixes"] / "main")


def test_same_prefix_whether_launched_from_steam_or_from_proton_autogen(world):
    from_steam, _ = launch(world, "run", "--steam", "--", str(world["exe"]), steam=True)
    from_pa, _ = launch(world, "run", str(world["exe"]), steam=False)
    assert from_steam["STEAM_COMPAT_DATA_PATH"] == from_pa["STEAM_COMPAT_DATA_PATH"]
    assert from_steam["WINEPREFIX"] == from_pa["WINEPREFIX"]


def test_changing_the_prefix_in_the_configuration_changes_what_steam_uses(world):
    launch(world, "run", "--steam", "--", str(world["exe"]), steam=True)
    [path] = configs(world)
    config = json.loads(path.read_text())
    other = world["prefixes"] / "other"
    other.mkdir(parents=True)
    config["prefix"] = {"name": "other", "path": str(other)}
    path.write_text(json.dumps(config))

    seen, _ = launch(world, "run", "--steam", "--", str(world["exe"]), steam=True)
    assert seen["STEAM_COMPAT_DATA_PATH"] == str(other)
    assert json.loads(path.read_text())["steam"]["prefix"] == str(world["steam_prefix"])


def test_existing_record_is_never_modified_by_a_steam_launch(world):
    launch(world, "run", str(world["exe"]), steam=False)               # créé hors Steam
    [path] = configs(world)
    before = path.read_text()
    launch(world, "run", "--steam", "--", str(world["exe"]), steam=True)
    after = json.loads(path.read_text())
    assert "source" not in after and "steam" not in after             # toujours pas de type Steam
    assert after["name"] == json.loads(before)["name"]
    assert len(configs(world)) == 1


def test_steam_helper_programs_are_not_registered_but_still_run(world):
    redist = world["install"] / "_CommonRedist" / "vcredist" / "vc_redist.x64.exe"
    redist.parent.mkdir(parents=True)
    redist.write_bytes(b"MZ")
    seen, _ = launch(world, "run", "--steam", "--", str(redist), "/q", steam=True)
    assert seen["STEAM_COMPAT_DATA_PATH"]                              # il s'est exécuté
    assert configs(world) == []                                        # mais pas enregistré
