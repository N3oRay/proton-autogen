#!/usr/bin/env python3

# steam_games.py
"""
Jeux lancés depuis Steam (outil de compatibilité « Proton-Autogen »).

Quand Steam lance un jeu, il fournit son contexte par variables d'environnement
(`SteamAppId`, `STEAM_COMPAT_DATA_PATH`, `STEAM_COMPAT_INSTALL_PATH`...). Ce
module en tire :
  - de quoi enregistrer le jeu dans la bibliothèque (une seule fois) avec le
    type « Steam » : nom officiel, AppID, préfixe Steam ;
  - un filtre pour ne PAS enregistrer les programmes auxiliaires que Steam
    lance aussi par le même chemin (redistribuables VC++, DirectX, .NET...).

Logique pure, sans GTK ni accès à la configuration :
  - steam_launch_from_env()      -> SteamLaunch | None
  - should_register(exe, launch) -> bool
  - build_record_extra(exe, launch) -> clés à ajouter à la configuration du jeu
  - is_steam_game(config), steam_prefix(config)  -> lecture d'une configuration

Format ajouté à la configuration d'un jeu Steam :

    "source": "steam",
    "app_id": "12345",                      # seulement pour un vrai jeu Steam
    "steam": {
        "appid": "12345",
        "prefix": "<bibliothèque>/steamapps/compatdata/12345",   # « Prefix Steam »
        "install_path": "<bibliothèque>/steamapps/common/<jeu>"
    }
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional

SOURCE_STEAM = "steam"

# Dossiers qui ne contiennent que des installeurs / redistribuables.
_HELPER_DIRS = frozenset({
    "_commonredist", "commonredist", "_redist", "redist", "redistributable",
    "redistributables", "vcredist", "directx", "dotnetfx", "__installer",
    "installscript", "prereqs", "prerequisites",
})

# Noms de fichiers typiques des programmes auxiliaires lancés par Steam.
_HELPER_NAME = re.compile(
    r"redist|vcredist|vc_redist|dxsetup|dxwebsetup|dotnetfx|ndp\d|oalinst|"
    r"physx|xnafx|directx|installscript|^dotnet[-_ ]|^windowsdesktop-runtime",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SteamLaunch:
    """Contexte fourni par Steam pour un lancement."""
    appid: Optional[str]          # SteamAppId (None pour un raccourci « jeu non-Steam »)
    game_id: Optional[str]        # SteamGameId
    prefix: Optional[str]         # STEAM_COMPAT_DATA_PATH (« Prefix Steam »)
    install_path: Optional[str]   # STEAM_COMPAT_INSTALL_PATH


def _clean(value) -> Optional[str]:
    value = (value or "").strip()
    return value or None


def steam_launch_from_env(env: Optional[Mapping[str, str]] = None) -> Optional[SteamLaunch]:
    """Contexte Steam du lancement en cours, ou None s'il n'y en a pas."""
    env = os.environ if env is None else env

    appid = _clean(env.get("SteamAppId")) or _clean(env.get("STEAM_COMPAT_APP_ID"))
    if appid == "0":
        appid = None
    game_id = _clean(env.get("SteamGameId"))
    prefix = _clean(env.get("STEAM_COMPAT_DATA_PATH"))
    install = _clean(env.get("STEAM_COMPAT_INSTALL_PATH"))

    if not any((appid, game_id, prefix)):
        return None
    return SteamLaunch(appid=appid, game_id=game_id, prefix=prefix, install_path=install)


# --------------------------------------------------------------------------- #
# Nom officiel du jeu (appmanifest_<appid>.acf)
# --------------------------------------------------------------------------- #

_ACF_NAME = re.compile(r'^\s*"name"\s+"((?:[^"\\]|\\.)*)"\s*$', re.MULTILINE)


def _steamapps_dirs(launch: SteamLaunch) -> list:
    """Dossiers `steamapps` plausibles de la bibliothèque qui contient le jeu."""
    found = []
    if launch.install_path:
        for parent in Path(launch.install_path).parents:
            if parent.name == "common":
                found.append(parent.parent)
                break
    if launch.prefix:
        parent = Path(launch.prefix).parent
        if parent.name == "compatdata":
            found.append(parent.parent)
    return found


def steam_game_name(launch: SteamLaunch) -> Optional[str]:
    """Nom du jeu d'après le manifeste Steam, sinon le nom du dossier d'installation."""
    if launch.appid:
        for steamapps in _steamapps_dirs(launch):
            manifest = steamapps / f"appmanifest_{launch.appid}.acf"
            try:
                text = manifest.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            match = _ACF_NAME.search(text)
            if match:
                name = match.group(1).replace('\\"', '"').replace("\\\\", "\\").strip()
                if name:
                    return name

    if launch.install_path and "common" in Path(launch.install_path).parts:
        return Path(launch.install_path).name or None
    return None


# --------------------------------------------------------------------------- #
# Filtre : jeu ou programme auxiliaire ?
# --------------------------------------------------------------------------- #

def is_helper_executable(exe_path: str, launch: Optional[SteamLaunch] = None) -> bool:
    """True pour un programme qui n'est pas le jeu : redistribuable, installeur,
    ou programme situé hors du dossier d'installation d'un vrai jeu Steam."""
    path = Path(os.path.abspath(exe_path))

    if any(part.lower() in _HELPER_DIRS for part in path.parts):
        return True
    if _HELPER_NAME.search(path.stem):
        return True

    # Un vrai jeu Steam (installé sous steamapps/common) s'exécute depuis son
    # propre dossier. Les redistribuables communs vivent ailleurs
    # (« Steamworks Shared/_CommonRedist »). Un raccourci non-Steam est libre.
    if launch is not None and launch.install_path:
        install = Path(os.path.abspath(launch.install_path))
        if "common" in install.parts:
            try:
                path.relative_to(install)
            except ValueError:
                return True
    return False


def should_register(exe_path: str, launch: Optional[SteamLaunch]) -> bool:
    """Faut-il créer un enregistrement « Steam » pour ce lancement ?"""
    return launch is not None and not is_helper_executable(exe_path, launch)


# --------------------------------------------------------------------------- #
# Enregistrement
# --------------------------------------------------------------------------- #

def build_record_extra(exe_path: str, launch: SteamLaunch) -> dict:
    """Clés à ajouter à la configuration d'un jeu enregistré depuis Steam."""
    steam = {}
    if launch.appid:
        steam["appid"] = launch.appid
    if launch.prefix:
        steam["prefix"] = launch.prefix
    if launch.install_path:
        steam["install_path"] = launch.install_path

    extra = {"source": SOURCE_STEAM, "steam": steam}

    name = steam_game_name(launch)
    if name:
        extra["name"] = name
    if launch.appid and launch.appid.isdigit():
        extra["app_id"] = launch.appid   # champ « Steam AppID » (ProtonDB)
    return extra


# --------------------------------------------------------------------------- #
# Lecture d'une configuration
# --------------------------------------------------------------------------- #

def is_steam_game(config: Optional[Mapping]) -> bool:
    return bool(config) and config.get("source") == SOURCE_STEAM


def steam_prefix(config: Optional[Mapping]) -> Optional[str]:
    """« Prefix Steam » d'un jeu (chemin fourni par Steam), None si inconnu."""
    steam = (config or {}).get("steam")
    if isinstance(steam, Mapping):
        return _clean(steam.get("prefix"))
    return None
