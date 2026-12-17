#core.py proton-autogen

import os
import sys
import subprocess
import hashlib
import json
import threading
import time
from collections import defaultdict
from proton_autogen.i18n import tr
from typing import Optional
from pathlib import Path
from proton_autogen import process_manager
from proton_autogen.config import VERSION, CONFIG_FILE, CONFIG_DIR, PREFIX_DIR, PREFIX_DIR_PATH, load_proton_paths, load_prefix_dir
from proton_autogen.utils.flatpak import wrap_host_command, prepare_host_env
from proton_autogen.utils.inhibit import wrap_command_with_inhibit
from proton_autogen.utils.logger import StructuredLogger
from proton_autogen.utils.steam_appid import detect_steam_appid
from proton_autogen.utils.gamescope import build_gamescope_command, init_gamescope_env, clear_gamescope_env, apply_gamescope, LOG_FILTERS
from proton_autogen.utils.gamescope import GAMESCOPE_HDR_GAME_ENV, resolve_scaler, resolve_upscaler
from proton_autogen.utils.gamescope import as_bool as _as_bool  # nom conservé (tests, appels existants)
from proton_autogen.progress import Progress
from proton_autogen.pa_log import log_profile_env, log_profile_summary, log_mangohud_env, log_executable_info

from proton_autogen.notify import notifications
from proton_autogen.profiles.def_env import ENV_VARS

from proton_autogen.profiles.legacy import env_legacy_app, env_oldgame, env_ut3, env_quake
from proton_autogen.profiles.dx8 import env_dx8dg
from proton_autogen.profiles.dx9 import env_dx9, env_dx9dg, env_dx9opengl
from proton_autogen.profiles.dx11 import env_dx11, env_dx11BNet
from proton_autogen.profiles.modern import env_dx12
from proton_autogen.profiles.engines import env_goldsrc_full, env_goldsrc, env_ut99
from proton_autogen.profiles.desktop import env_desktop, env_win95, env_win95Beta, env_DDraw
from proton_autogen.profiles.launcher import env_launcher, env_install_clean
from proton_autogen.profiles.type_profile import env_gtav_compat, env_gtav_x11, env_gtav_safe
from proton_autogen.profiles.dotnet_csharp import env_dotnet_csharp
from proton_autogen.profiles.dotnet import env_dotnet
from proton_autogen.profiles.visualstudio import env_visualstudio

from proton_autogen.detection.analyser import has_proton_call, has_wine, has_mangohud, has_gamemode, has_gamescope, has_xrandr
from proton_autogen.detection.proton import DEFAULT_PROTON_PATHS
from proton_autogen.detection.mangohud import configure_mangohud_env
from proton_autogen.dxvk_debug import apply_dxvk_debug
from proton_autogen.utils.detector import resolve_game_features, gpu_env

from proton_autogen.util_path import proton_path, proton_name
from proton_autogen.utils.about import afficher_abouts, afficher_abouts_label
from proton_autogen.utils.about_proton import afficher_about_protons, afficher_about_protons_label


DEBUG = "--debug" in sys.argv
VERBOSE = "--verbose" in sys.argv
#-------------------------- Profile PRO -------------------
USER_PROFILE = None
USER_PROFILE_DATA = None
#-------------------------- Init Log -------------------
logger = StructuredLogger("proton-autogen.core")

#-----------------------------------------------------------------------------------------------
def print_help_env(lang: Optional[str] = None):
    groups = defaultdict(list)

    for var in ENV_VARS:
        groups[var.get("type", "unknown")].append(var)

    for group, vars_ in sorted(groups.items()):
        print(f"\n[{group.upper()}]\n")

        for var in vars_:
            print(f"- {var['name']}: {tr(var['i18n'])}")
#-----------------------------------------------------------------------------------------------

def apply_user_profile(env, profile):
    if not profile:
        return env

    logger.info(f"[proton-autogen] FORCE PROFILE USER: {profile.get('name', 'unknown')}")

    # safe override
    for k, v in profile.get("env", {}).items():
        env[k] = str(v)

    # safe removals only (whitelist possible plus tard)
    for k in profile.get("remove", []):
        env.pop(k, None)

    return env

def load_user_profile(name):
    path = os.path.expanduser(
        f"~/.config/proton-autogen/profiles/{name}.json"
    )

    if not os.path.exists(path):
        return {}

    with open(path, "r") as f:
        return json.load(f)

#---------------------------------------------------------------------
# set des variables autorisées
ALLOWED_ENV_VARS = {var["name"] for var in ENV_VARS}


def filter_env(env: dict) -> dict:
    """
    Ne garde que les variables déclarées dans ENV_VARS.
    """
    return {k: v for k, v in env.items() if k in ALLOWED_ENV_VARS}


def _parse_gamescope_resolution(value):
    """
    Convertit une résolution d'UX telle que "1280x800" en paire d'entiers.

    "auto", une valeur vide ou une valeur invalide renvoie (None, None).
    """
    if value is None:
        return None, None

    if isinstance(value, str):
        value = value.strip().lower()

        if value in ("", "auto"):
            return None, None

        parts = value.split("x", maxsplit=1)

        if len(parts) != 2:
            logger.warning(
                "Invalid Gamescope resolution: %r; using auto", value
            )
            return None, None

        try:
            width, height = (int(part) for part in parts)
        except (TypeError, ValueError):
            logger.warning(
                "Invalid Gamescope resolution: %r; using auto", value
            )
            return None, None

        if width <= 0 or height <= 0:
            logger.warning(
                "Invalid Gamescope resolution: %r; using auto", value
            )
            return None, None

        return width, height

    logger.warning(
        "Unsupported Gamescope resolution value: %r; using auto", value
    )
    return None, None


def _parse_gamescope_fps_limit(value):
    """
    Limite de FPS Gamescope (-r) : entier de 1 à 1000.

    Retourne None si la limite est désactivée (0, vide) ou invalide.
    """
    try:
        fps = int(value)
    except (TypeError, ValueError):
        return None

    if fps <= 0:
        return None

    return min(fps, 1000)


def _apply_gamescope_features(env: dict, enabled: bool, features=None) -> dict:
    """
    Configure Gamescope à partir des préférences enregistrées pour le jeu.

    Clés attendues dans features :
      - gamescope_internal_resolution: "auto" ou "LARGEURxHAUTEUR"
      - gamescope_output_resolution:   "auto" ou "LARGEURxHAUTEUR"
      - gamescope_fsr:                 True pour l'upscaling FSR (-F fsr)
      - gamescope_upscaler:            "none", "fsr" ou "nis" (-F)
      - gamescope_scaler:              "auto", "integer" ou "stretch" (-S)
        (anciennes clés toujours lues si les nouvelles sont absentes :
         gamescope_fsr / gamescope_nis, FSR prioritaire ;
         gamescope_integer_scaling / gamescope_stretch, integer prioritaire)
      - gamescope_hdr:                 True pour --hdr-enabled ; pose aussi
                                       les variables de GAMESCOPE_HDR_GAME_ENV
      - gamescope_adaptive_sync:       True pour --adaptive-sync (VRR)
      - gamescope_mangoapp:            True pour --mangoapp ; la couche
                                       MangoHud du jeu est alors retirée
      - gamescope_borderless:          True pour -b (fenêtre sans bordure) ;
                                       remplace alors --fullscreen
      - gamescope_fps_limit:           limite de FPS (-r), 0 = désactivée
      - gamescope_force_grab_cursor:   capture forcée du curseur ; True par
                                       défaut (comportement historique)

    La résolution de sortie reste automatique si l'utilisateur choisit
    "Automatique". Une résolution interne automatique n'ajoute pas -w/-h.
    """
    features = features if isinstance(features, dict) else {}

    internal_width, internal_height = _parse_gamescope_resolution(
        features.get("gamescope_internal_resolution", "auto")
    )

    output_width, output_height = _parse_gamescope_resolution(
        features.get("gamescope_output_resolution", "auto")
    )

    mode = (
        "custom"
        if any(value is not None for value in (
            internal_width,
            internal_height,
            output_width,
            output_height,
        ))
        else "output"
    )

    upscaler = resolve_upscaler(features)
    refresh = _parse_gamescope_fps_limit(features.get("gamescope_fps_limit"))
    cursor = _as_bool(features.get("gamescope_force_grab_cursor"), True)
    hdr = _as_bool(features.get("gamescope_hdr"), False)
    adaptive_sync = _as_bool(features.get("gamescope_adaptive_sync"), False)
    mangoapp = _as_bool(features.get("gamescope_mangoapp"), False)
    borderless = _as_bool(features.get("gamescope_borderless"), False)

    # -F et -S n'acceptent qu'une valeur : menus, avec repli sur les
    # anciens interrupteurs (voir resolve_upscaler / resolve_scaler).
    scaler = resolve_scaler(features)

    env = apply_gamescope(
        env,
        enabled=enabled,
        internal_width=internal_width,
        internal_height=internal_height,
        output_width=output_width,
        output_height=output_height,
        mode=mode,
        refresh=refresh,
        cursor=cursor,
        fsr=(upscaler == "fsr"),
        nis=(upscaler == "nis"),
        scaler=scaler,
        hdr=hdr,
        adaptive_sync=adaptive_sync,
        mangoapp=mangoapp,
        # Le plein écran l'emporte sur -b : fenêtre sans bordure = sans -f.
        fullscreen=not borderless,
        borderless=borderless,
    )

    # Option HDR : poser les variables nécessaires au jeu (voir
    # GAMESCOPE_HDR_GAME_ENV). Les variables personnalisées du jeu, appliquées
    # plus tard, restent prioritaires.
    if env.get("GAMESCOPE_HDR") == "1":
        env.update(GAMESCOPE_HDR_GAME_ENV)

    # --mangoapp remplace la couche MangoHud du jeu : on la retire pour
    # éviter un double overlay.
    if env.get("GAMESCOPE_MANGOAPP") == "1":
        env.pop("MANGOHUD", None)

    # En résolution interne automatique, ne pas transmettre -w/-h.
    if internal_width is None or internal_height is None:
        env.pop("GAMESCOPE_INTERNAL_WIDTH", None)
        env.pop("GAMESCOPE_INTERNAL_HEIGHT", None)
        env.pop("GAMESCOPE_WIDTH", None)
        env.pop("GAMESCOPE_HEIGHT", None)

    return env

#------------------------------------------------------------------------------
# new version for extract variables only ALLOWED_ENV_VARS in ENV_VARS
def export_default_profiles():
    base_dir = os.path.expanduser("~/.config/proton-autogen/profiles")
    os.makedirs(base_dir, exist_ok=True)

    profiles = {
        "legacy": env_legacy_app(),
        "launcher": env_launcher(),
        "dx11": env_dx11(),
        "dx11Bnet": env_dx11BNet(),
        "dx12": env_dx12(),
        "oldgame": env_oldgame(),
        "dx8dg": env_dx8dg(),
        "dx9dg": env_dx9dg(),
        "dx9": env_dx9(),
        "dx9opengl": env_dx9opengl(),
        "gtav_compat": env_gtav_compat(),
        "gtav_x11": env_gtav_x11(),
        "gtav_safe": env_gtav_safe(),
        "dotnet_csharp": env_dotnet_csharp(),
        "install": env_install_clean(),
        "ut99": env_ut99(),
        "quake": env_quake(),
        "win95": env_win95(),
        "directdraw": env_DDraw(),
        "ut3": env_ut3(),
        "valve": env_goldsrc(),
        "desktop": env_desktop(),
        "dotnet": env_dotnet(),
        "VisualStudio": env_visualstudio(),
    }

    for name, env in profiles.items():

        # ✅ filtrage strict ici
        filtered_env = filter_env(env)

        data = {
            "name": name,
            "env": filtered_env,
            "remove": [],
            "base": name
        }

        path = os.path.join(base_dir, f"{name}.json")

        with open(path, "w") as f:
            json.dump(data, f, indent=2)

        print(f"[export] {name}.json generated ({len(filtered_env)} vars)")
#------------------------------------------------------------------------------
def load_profile_from_cli(sys_argv):
    idx = sys_argv.index("--profile")

    if idx + 1 >= len(sys_argv):
        logger.error("ERROR: --profile requires a name")
        sys.exit(1)

    name = sys_argv[idx + 1]
    profile = load_user_profile(name)

    if not profile:
        logger.error(f"ERROR: profile not found: {name}")
        sys.exit(1)

    return name, profile
#-----------------------------------------------------------------------------
def print_proton_paths():
    print("Proton search paths")
    print("───────────────────")

    seen = set()
    proton_count = 0
    steam_runtime_count = 0

    for path in load_proton_paths():
        expanded = os.path.expanduser(path)
        real = os.path.realpath(expanded)

        # Dedup Steam symlinks
        if real in seen:
            continue
        seen.add(real)

        if not os.path.isdir(expanded):
            print(f"✗ {expanded}")
            continue

        try:
            entries = [
                e for e in os.listdir(expanded)
                if os.path.isdir(os.path.join(expanded, e))
            ]
        except (PermissionError, FileNotFoundError):
            print(f"✗ {expanded} (unreadable)")
            continue

        count = len(entries)

        # Classification
        if "compatibilitytools.d" in expanded:
            label = "Compatibility Tools"
            proton_count += count
        elif "steamapps/common" in expanded:
            label = "Steam Runtimes"
            steam_runtime_count += count
        else:
            label = "System"
            proton_count += count

        if count == 0:
            print(f"⚠ {expanded} (empty)")
        else:
            print(f"✓ {expanded} ({count} entries)")

        print(f"   [{label}]")

        for e in sorted(entries):
            print(f"   • {e}")

    print("")
    print(f"Total compatibility tools: {proton_count}")
    print(f"Steam runtimes: {steam_runtime_count}")
    print("")
    print("Note:")
    print("  Compatibility tools = real Proton builds")
    print("  Steam runtimes = execution dependencies (not Proton)")

#-----------------------------------------------------------
# PROFILE HUD
#-----------------------------------------------------------

def apply_dxvk_hud(env, exe_type, enable_mangohud, debug_mode=False):
    """
    Apply DXVK HUD settings compatible with proton-autogen.
    """

    # MangoHud override
    if enable_mangohud:
        env.pop("DXVK_HUD", None)
        return env

    SAFE_PROFILES = ["dotnet_csharp", "dotnet", "dx9opengl", "valve"]

    # Debug mode
    if debug_mode and exe_type not in SAFE_PROFILES:
        env["DXVK_HUD"] = "devinfo,fps,version"
        return env

    if debug_mode and exe_type in SAFE_PROFILES:
        env["DXVK_HUD"] = "0"
        return env

    # Default clean state
    env.pop("DXVK_HUD", None)
    return env



# MAKE PREFIX -----------------------------------------------------
def make_output_path(exe_path: str, root: str) -> tuple[str, str]:
    """Construit un chemin de sortie unique à partir du chemin d'un exécutable.

    Si l'exécutable est déjà situé dans un préfixe Proton (.../<prefix>/pfx/...),
    le nom du préfixe existant est réutilisé.
    """

    logger.info(f"make_output_path EXE PATH: {exe_path}")

    path = Path(exe_path)

    # Recherche d'un dossier "pfx"
    parts = path.parts
    if "pfx" in parts:
        pfx_index = parts.index("pfx")
        if pfx_index > 0:
            prefix_name = parts[pfx_index - 1]
            prefix_path = os.path.join(root, prefix_name)

            logger.info(
                f"Préfixe Proton détecté : {prefix_name}"
            )
            return prefix_path, prefix_name

    # Comportement actuel
    name = path.stem

    safe_name = (
        name.replace(" ", "_")
            .replace("/", "_")
            .replace("\\", "_")
    )

    short_hash = hashlib.md5(exe_path.encode("utf-8")).hexdigest()[:8]

    prefix_name = f"{safe_name}-{short_hash}"
    prefix_path = os.path.join(root, prefix_name)

    logger.info(
        f"Préfixe généré : {prefix_path} ({prefix_name})"
    )

    return prefix_path, prefix_name


# Return the Wine/Proton prefix path for the selected prefix mode.
def get_prefix_path(prefix_mode: str, exe_path: str) -> str:

    root = load_prefix_dir()

    if prefix_mode != "auto":
        # déjà résolu → on le traite comme prefix direct
        return os.path.join(root, prefix_mode)

    if prefix_mode == "auto":
        output, short_hash = make_output_path(exe_path, root)

        return output

# -------------------------------------------------------------------------------------------------------------------------------------
# Two independent threads handle the simultaneous reading of standard and error outputs to ensure smooth display and prevent deadlocks.
# -------------------------------------------------------------------------------------------------------------------------------------


# Fréquence maximale à laquelle une ligne de sortie du process (stdout/
# stderr) est remontée vers l'UI via progress.update(). Un jeu verbeux
# (logs FPS, debug wine, télémétrie...) peut émettre des centaines de
# lignes par seconde PENDANT TOUTE LA PARTIE, pas seulement au
# lancement : sans ce plafond, chaque ligne déclenche un aller-retour
# GTK complet (callback -> GLib.idle_add -> StatusLabel.set_text())
# pour toute la durée de vie du process, ce qui suffit à expliquer une
# consommation CPU continue en GUI, absente en CLI (où progress=None
# par défaut, donc aucun callback à invoquer). Le logger, lui, reçoit
# toujours CHAQUE ligne sans exception : seule la remontée UI est
# limitée en fréquence, jamais le diagnostic/logging.
MIN_PROGRESS_UPDATE_INTERVAL = 1.0  # secondes


def run_process(
    cmd,
    env=None,
    cwd=None,
    logger=None,
    progress=None,
    filters=None,
    merge_stderr=False,
    debug=False,
    game_id=None,        # process_manager
    prefix_path=None,
    proton_dir=None,
    exe_path=None,
):
    if filters is None:
        filters = []

    if debug and logger:
        logger.debug("=== PROCESS DEBUG ===")
        logger.debug(f"CWD: {cwd}")
        logger.debug(f"CMD: {' '.join(cmd)}")

        if env:
            for key, value in sorted(env.items()):
                logger.debug(f"ENV {key}={value}")

        logger.debug("=====================")

    stderr_pipe = subprocess.STDOUT if merge_stderr else subprocess.PIPE

    if debug and logger:
        logger.info("=== REAL POPEN ENV ===")
        logger.info(f"HOME={env.get('HOME')}")
        logger.info(f"WINEPREFIX={env.get('WINEPREFIX')}")
        logger.info(f"STEAM_COMPAT_DATA_PATH={env.get('STEAM_COMPAT_DATA_PATH')}")
        logger.info(f"STEAM_COMPAT_TOOL_PATHS={env.get('STEAM_COMPAT_TOOL_PATHS')}")
        logger.info(f"STEAM_COMPAT_CLIENT_INSTALL_PATH={env.get('STEAM_COMPAT_CLIENT_INSTALL_PATH')}")
        logger.info(f"STEAM_COMPAT_APP_ID={env.get('STEAM_COMPAT_APP_ID')}")
        logger.info(f"SteamGameId={env.get('SteamGameId')}")
        logger.info(f"DISPLAY={env.get('DISPLAY')}")
        logger.info(f"XAUTHORITY={env.get('XAUTHORITY')}")
        logger.info(f"DBUS_SESSION_BUS_ADDRESS={env.get('DBUS_SESSION_BUS_ADDRESS')}")
        logger.info("=== END REAL POPEN ENV ===")

    if debug and logger:
        logger.info(f"FINAL HOST CMD: {' '.join(cmd)}")


    process = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=stderr_pipe,
        text=True,
        bufsize=1,
        start_new_session=True,   # <-- crée un nouveau pgid, indispensable pour tuer tout l'arbre
    )
    if game_id:
        process_manager.register( game_id, process, prefix_path=prefix_path, proton_dir=proton_dir, env=env, exe_path=exe_path,)

    try:

        if logger:
            logger.info(f"Spawned PID: {process.pid}")

        percent = 85

        if progress is not None:
            progress.stop_spinner()
            progress.update(85, "Launching Proton")

        # Initialisé à 0.0 pour que la toute première ligne passe
        # immédiatement le throttle (pas d'attente artificielle avant le
        # premier retour visible côté UI).
        last_progress_update = 0.0

        def handle_line(line, stream="stdout"):
            nonlocal percent, last_progress_update

            line = line.rstrip()
            # Ignore les lignes vides
            if not line:
                return

            # Filtrage uniquement en mode normal
            if not debug:
                if any(f in line for f in filters):
                    return

            # Le logger reçoit TOUJOURS la ligne, quelle que soit la
            # fréquence — c'est le throttle ci-dessous (remontée UI
            # uniquement) qui absorbe le volume, jamais le logging.
            if logger:
                if debug:
                    logger.debug(f"{stream}: {line}")
                else:
                    logger.info(line)

            if progress is not None:
                now = time.monotonic()
                if now - last_progress_update >= MIN_PROGRESS_UPDATE_INTERVAL:
                    progress.update(percent, f"{stream}: {line}")
                    percent = min(percent + 1, 99)
                    last_progress_update = now

        if merge_stderr:

            for line in process.stdout:
                handle_line(line)

        else:

            def read_stdout():
                for line in process.stdout:
                    handle_line(line, "stdout")

            def read_stderr():
                for line in process.stderr:
                    handle_line(line, "stderr")

            t_out = threading.Thread(
                target=read_stdout,
                daemon=True
            )

            t_err = threading.Thread(
                target=read_stderr,
                daemon=True
            )

            t_out.start()
            t_err.start()

            t_out.join()
            t_err.join()

        returncode = process.wait()

        if debug and logger:
            logger.debug(
                f"Process finished with code: {returncode}"
            )

        if progress is not None:
            progress.update(
                100,
                "Game launched"
            )

        if logger:
            logger.info(f"Process exit code: {returncode}")

        return returncode

    finally:
        # Garantit le nettoyage même en cas de crash/kill pendant la lecture
        if game_id:
            process_manager.unregister(game_id, process)

# -------------------------------------------------------------------------------------------------------------------------------------

# Wine fallback execution.
# The executable is started from its parent directory to preserve
# relative paths required by some applications (DLLs, assets, etc.).
def run_standard(exe_path: str):
    logger.info("[proton-autogen] Proton unavailable → using Wine fallback")

    if not has_wine():
        logger.error(
            """
No compatible runtime found.

Missing:
  - Proton
  - Wine

Wine is required to run this Windows executable.

Install Wine using your distribution's package manager:

  Debian / Ubuntu:
    sudo apt install wine

  Arch Linux / Manjaro:
    sudo pacman -S wine

  Fedora:
    sudo dnf install wine

After installation, try again.
"""
        )
        sys.exit(1)

    if not Path(exe_path).is_file():
        logger.error(f"✗ File not found: {exe_path}")
        sys.exit(1)

    try:
        exe_path = Path(exe_path).resolve()

        result = subprocess.run(
            ["wine", str(exe_path)],
            cwd=str(exe_path.parent)
        )

        #sys.exit(result.returncode)
        return result.returncode

    except Exception as e:
        logger.error(f"✗ Error running {exe_path} with Wine: {e}")
        return 1



def base_env(enable_mangohud=False, enable_gamemode=False, enable_gamescope=False, exe_path="", exe_type="", prefix_path=None, proton_dir=None, gamescope_features=None,):
    logger.info("Initializing environment", exe_type=exe_type)

    """
    Build a clean Wine/Proton environment for game execution.

    Profiles:
        launcher -> Battle.net, EA App, Ubisoft Connect
        dx11     -> standard games (DX11/DX9 via DXVK)
        dx12     -> VKD3D-Proton games
        oldgame  -> DX8/DX9 WineD3D fallback
    """
    env_factories = {
        "launcher": env_launcher,
        "legacy": env_legacy_app,
        "desktop": env_desktop,
        "dx11": env_dx11,
        "dx11Bnet": env_dx11BNet,
        "dx12": env_dx12,
        "ut99": env_ut99,
        "quake": env_quake,
        "win95": env_win95,
        "directdraw": env_DDraw,
        "ut3": env_ut3,
        "oldgame": env_oldgame,
        "valve": env_goldsrc,
        "dx9": env_dx9,
        "dx8dg": env_dx8dg,
        "dx9dg": env_dx9dg,
        "dx9opengl": env_dx9opengl,
        "gtav_compat": env_gtav_compat,
        "gtav_x11": env_gtav_x11,
        "gtav_safe": env_gtav_safe,
        "dotnet_csharp": env_dotnet_csharp,
        "dotnet": env_dotnet,
        "VisualStudio": env_visualstudio,
    }

    factory = env_factories.get(exe_type, env_dx11)

    env = factory(
        prefix=prefix_path,
        proton_path=proton_dir,
        exe_path=exe_path
    )


    # FORCE CLEAN GRAPHICS PIPELINE FOR OLD GAMES
    if exe_type in ["dx9dg"]:
        env["DXVK_HUD"] = ""
        env.pop("DXVK_HUD", None)
        env.pop("VKD3D_CONFIG", None)

        # IMPORTANT: kill DXVK behavior fully
        existing = env.get("WINEDLLOVERRIDES", "")
        addition = "dxgi=n;d3d11=n;d3d10=n"
        env["WINEDLLOVERRIDES"] = f"{existing};{addition}" if existing else addition

    # -----------------------------
    # MangoHud
    # -----------------------------
    if enable_mangohud:
        env["MANGOHUD"] = "1"
        #env["MANGOHUD_DLSYM"] = "1"
    else:
        env.pop("MANGOHUD", None)
        #env.pop("MANGOHUD_DLSYM", None)
    # -----------------------------
    # GameScope
    # -----------------------------
    env = _apply_gamescope_features(
        env,
        enabled=enable_gamescope,
        features=gamescope_features,
    )

    # -----------------------------
    # DEBUG HUD (safe only)
    # -----------------------------
    env = apply_dxvk_hud(
        env,
        exe_type,
        enable_mangohud,
        debug_mode=DEBUG
    )

    # -----------------------------
    # USER PRO
    # -----------------------------
    profile = USER_PROFILE_DATA if USER_PROFILE_DATA else None
    env = apply_user_profile(env, profile)

    if DEBUG:
        env["PROTON_LOG"] = "1"
        env["WINEDEBUG"] = "-all"
    elif VERBOSE:
        env["PROTON_LOG"] = "1"
        #env["WINEDEBUG"] = "+seh,+loaddll,+tid"
        env["WINEDEBUG"] = "+loaddll,+module,+seh,+tid,+relay"
    else:
        env["PROTON_LOG"] = "0"
        env.pop("WINEDEBUG", None)
    return env

def get_exe_arch(path):
    """Architecture d'un exécutable Windows, lue dans son en-tête PE.

    Sans dépendance externe (la commande `file` n'est pas installée partout).
    Retourne "32bit", "64bit" ou "unknown" (fichier illisible ou non PE).
    """
    try:
        with open(path, "rb") as exe:
            dos_header = exe.read(64)
            if len(dos_header) < 64 or dos_header[:2] != b"MZ":
                return "unknown"
            exe.seek(int.from_bytes(dos_header[60:64], "little"))
            # Signature "PE\\0\\0" (4) + en-tête COFF (20) + magic (2)
            pe_header = exe.read(26)
    except OSError:
        return "unknown"

    if len(pe_header) < 26 or pe_header[:4] != b"PE\0\0":
        return "unknown"

    magic = int.from_bytes(pe_header[24:26], "little")
    return {0x10B: "32bit", 0x20B: "64bit"}.get(magic, "unknown")


def run_game_proton(exe_path, exe_type, proton,
                    system, features, gamescope_features=None,
                    enable_mangohud=False, enable_gamemode=False, enable_gamescope=False,
                    fps_limit=60, custom_env=None,
                    prefix_mode="main", progress=None, game_id=None,
                    dxvk_debug=False, game_name=None,
                    game_args=None, from_steam=False):

    if progress is None:
        progress = Progress()
    try:
        progress.start_spinner(81, "Launching ...")

        gamescope_available = enable_gamescope and has_gamescope()
        gamemode_available = enable_gamemode and has_gamemode()
        mangohud_available = enable_mangohud and has_mangohud()


        arch = get_exe_arch(exe_path)
        if progress is not None:
            progress.update( 85, f"EXE architecture: {arch}" )
        notifications.notify("info", "INFO", f"EXE architecture: {arch}")

        game_id = game_id or hashlib.md5(exe_path.encode()).hexdigest()   # <-- recalculer si game_id None

        # -------------------------
        # Proton Path & Prefix Path
        # -------------------------
        prefix_path = get_prefix_path(prefix_mode, exe_path)
        proton_dir = proton_path(proton)

        if not os.path.isdir(proton_dir):
            logger.error(
                f"Invalid Proton path: {proton_dir}"
            )
            return -1

        # =========================
        # PROTON MODE
        # =========================
        env = base_env(
            enable_mangohud=mangohud_available,
            enable_gamemode=gamemode_available,
            enable_gamescope=gamescope_available,
            exe_path=exe_path,
            exe_type=exe_type,
            prefix_path=prefix_path,
            proton_dir=proton_dir,
            gamescope_features=gamescope_features,
            )


        #Notification UX:
        notifications.notify("info", "Prefix mode", f"Prefix mode : {prefix_mode}")
        notifications.notify("info", "Prefix path", f"Prefix path : {prefix_path}")

        env["STEAM_COMPAT_DATA_PATH"] = prefix_path
        env["WINEPREFIX"] = prefix_path
        os.makedirs(prefix_path, exist_ok=True)

        # Lancé par Steam : garder la racine Steam réelle (Flatpak, bibliothèque
        # personnalisée...) plutôt que la valeur par défaut.
        steam_client = os.environ.get("STEAM_COMPAT_CLIENT_INSTALL_PATH") if from_steam else None
        env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = steam_client or os.path.expanduser("~/.steam/steam")
        env["STEAM_COMPAT_TOOL_PATHS"] = proton_dir
        # -------------------------
        # GPU layer (UX + system merge)
        # -------------------------
        env.update(gpu_env(system, features))

        # -------------------------
        # Custom per-game environment variables (user-defined in the editor)
        # Priorité haute : appliquées après tout le reste, l'utilisateur
        # peut donc volontairement surcharger une valeur calculée plus haut.
        # -------------------------
        if custom_env:
            logger.info(f"Applying {len(custom_env)} custom environment variable(s)")
            env.update(custom_env)

        cmd = []

        if gamescope_available:
            cmd += build_gamescope_command(env)

        if gamemode_available:
            cmd.append("gamemoderun")

        cmd += [
            os.path.join(proton_path(proton), "proton"),
            "run",
            exe_path,
            *(game_args or []),
        ]

        # Verrou anti-veille (empêche l'écran de s'éteindre / la mise en
        # veille pendant que le jeu tourne). Doit être enrobé AVANT
        # wrap_host_command : sous Flatpak, systemd-inhibit doit parler
        # au logind de l'hôte, pas tourner dans le sandbox.
        cmd = wrap_command_with_inhibit(
            cmd, features, game_name=os.path.basename(exe_path)
        )

        # =========================
        # COMMON OPTIONS
        # =========================
        # --mangoapp remplace la couche MangoHud du jeu (pas de double
        # overlay). GAMESCOPE_MANGOAPP est effacée juste après : on la mémorise.
        mangoapp_active = (
            gamescope_available and env.get("GAMESCOPE_MANGOAPP") == "1"
        )

        if gamescope_available:
            # clean env var !
            clear_gamescope_env(env)

        # =========================
        # MANGOHUD OPTIONS
        # =========================
        env = configure_mangohud_env( env, exe_path, exe_type, mangohud_available, arch, fps_limit=fps_limit )

        if mangoapp_active:
            # configure_mangohud_env() réactive MANGOHUD : le retirer à nouveau.
            env.pop("MANGOHUD", None)

        # =========================
        # DEBUG DXVK (option par jeu)
        # =========================
        # Après configure_mangohud_env() (qui force DXVK_HUD=0 avec MangoHud)
        # et après les variables personnalisées : le HUD DXVK n'est posé que
        # si aucun overlay MangoHud / mangoapp n'est actif.
        if dxvk_debug:
            env = apply_dxvk_debug(
                env,
                proton_dir=proton_dir,
                exe_path=exe_path,
                game_name=game_name,
                exe_type=exe_type,
                overlay_active=(mangohud_available or mangoapp_active),
                custom_env=custom_env,
            )

        if gamemode_available:
            env["GAMEMODE"] = "1"

        # Set Default env:

        appid = detect_steam_appid(exe_path, fallback=True)

        env["STEAM_COMPAT_APP_ID"] = appid
        env["SteamAppId"] = appid
        env["SteamGameId"] = appid
        env["SteamOverlayGameId"] = appid

        if VERBOSE or DEBUG:
            # Affichage des log debug CLI
            log_profile_env(logger, env)
        else:
            # Affichage des log summary CLI
            log_profile_summary(logger, env, exe_type)

        # --------------------------------------------------
        # Flatpak / host execution
        # --------------------------------------------------

        if VERBOSE or DEBUG:
            logger.info("=== BEFORE FLATPAK WRAP ===")
            logger.info(f"CMD: {' '.join(cmd)}")
            logger.info(
                f"STEAM_COMPAT_DATA_PATH={env.get('STEAM_COMPAT_DATA_PATH')}"
            )
            logger.info(f"WINEPREFIX={env.get('WINEPREFIX')}")
            logger.info(
                f"STEAM_COMPAT_TOOL_PATHS={env.get('STEAM_COMPAT_TOOL_PATHS')}"
            )
            logger.info(
                f"STEAM_COMPAT_CLIENT_INSTALL_PATH="
                f"{env.get('STEAM_COMPAT_CLIENT_INSTALL_PATH')}"
            )
            logger.info(f"STEAM_COMPAT_APP_ID={env.get('STEAM_COMPAT_APP_ID')}")
            logger.info("=== END BEFORE FLATPAK WRAP ===")

        env = prepare_host_env(env)

        if VERBOSE or DEBUG:
            logger.info("=== AFTER PREPARE HOST ENV ===")
            logger.info(
                f"STEAM_COMPAT_DATA_PATH={env.get('STEAM_COMPAT_DATA_PATH')}"
            )
            logger.info(f"WINEPREFIX={env.get('WINEPREFIX')}")
            logger.info(
                f"STEAM_COMPAT_TOOL_PATHS={env.get('STEAM_COMPAT_TOOL_PATHS')}"
            )
            logger.info(f"STEAM_COMPAT_APP_ID={env.get('STEAM_COMPAT_APP_ID')}")
            logger.info("=== END AFTER PREPARE HOST ENV ===")

        cmd = wrap_host_command(cmd, env, logger)

        if VERBOSE or DEBUG:
            logger.info("=== AFTER WRAP HOST COMMAND ===")
            logger.info(f"CMD: {' '.join(cmd)}")
            logger.info("=== END AFTER WRAP HOST COMMAND ===")


        if progress is not None:
            progress.update( 83, f"Launch mode: Proton " )
        logger.info(f"Launch mode: Proton ")


        if mangohud_available:
            # DEBUG ENVIRONMENT
            log_mangohud_env(logger, env)

            filters = LOG_FILTERS
            result_code = -1
            # Code KO

            cmd_cwd = os.path.dirname(exe_path)

            if not os.path.isdir(cmd_cwd):
                logger.warning(
                    f"Invalid cwd {cmd_cwd}, using home"
                )
                cmd_cwd = os.path.expanduser("~")

            returncode = run_process(
                cmd,
                cwd=cmd_cwd,
                env=env,
                logger=logger,
                progress=progress,
                filters=filters,
                merge_stderr=False,
                debug=False,
                game_id=game_id,      # <-- process_manager
                prefix_path=prefix_path,
                proton_dir=proton_dir,
                exe_path=exe_path,
            )

            return returncode
        else:
            # Code OK
            result_code = -1
            cmd_cwd = os.path.dirname(exe_path)
            #logger
            log_executable_info(logger, exe_path, cmd_cwd)
            if progress is not None:
                progress.update( 84, f"EXE PATH   : {exe_path}" )

            returncode = 0
            if VERBOSE or DEBUG:
                logger.info(f"FINAL CMD: {' '.join(cmd)}")
                returncode = run_process(
                    cmd,
                    cwd=cmd_cwd,
                    env=env,
                    logger=logger,
                    progress=progress,
                    merge_stderr=True,
                    debug=True,
                    game_id=game_id,      # <-- process_manager
                    prefix_path=prefix_path,
                    proton_dir=proton_dir,
                    exe_path=exe_path,
                )
            else:
                filters = LOG_FILTERS
                returncode = run_process(
                    cmd,
                    cwd=cmd_cwd,
                    env=env,
                    logger=logger,
                    progress=progress,
                    filters=filters,
                    merge_stderr=True,
                    debug=False,
                    game_id=game_id,      # <-- process_manager
                    prefix_path=prefix_path,
                    proton_dir=proton_dir,
                    exe_path=exe_path,
                )

                logger.info(f"CompletedProcess: {returncode!r}")

            home = Path.home()
            for log in sorted(home.glob("steam-*.log")):
                logger.info(f"Proton log available: {log}")

            return returncode
    finally:
        progress.stop_spinner()

#from proton_autogen.about import afficher_abouts, afficher_abouts_label
def print_about():
    afficher_abouts()


def get_about_text():
    return f"""{afficher_abouts_label()}"""


def print_about_proton():
    afficher_about_protons()


def get_about_proton_text():
    return f"""{afficher_about_protons_label()}"""
