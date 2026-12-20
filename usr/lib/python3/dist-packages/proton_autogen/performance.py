#!/usr/bin/env python3

# performance.py
"""
Instantané système « façon htop », version légère (sans GTK, testable sans écran).

    snapshot = take_snapshot()      # dict simple : CPU, mémoire, swap, tâches, processus
    text = render_text(snapshot)    # texte monospace prêt à afficher

Aucun thread, aucun processus externe : un appel psutil, à la demande de la
fenêtre « Performances » (et seulement tant qu'elle est ouverte).
"""

import os
import time

try:
    import psutil
except ImportError:  # psutil est une dépendance du projet, mais on reste tolérant
    psutil = None

TOP_PROCESSES = 15
BAR_WIDTH = 44
_ATTRS = ["pid", "name", "username", "cpu_percent", "memory_percent", "memory_info", "status"]


def human_size(size):
    """Taille compacte façon htop : 12K, 650M, 3.12G."""
    size = float(max(0, size))
    for unit in ("B", "K", "M", "G", "T"):
        if size < 1024 or unit == "T":
            if unit in ("B", "K", "M"):
                return f"{size:.0f}{unit}"
            return f"{size:.2f}{unit}"
        size /= 1024


def format_uptime(seconds):
    seconds = int(max(0, seconds))
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    clock = f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{days}d {clock}" if days else clock


def bar(label_left, percent, label_right, width=BAR_WIDTH):
    """« CPU[|||||     27.3%] » : la barre se remplit, le texte reste à droite."""
    percent = min(100.0, max(0.0, percent))
    inner = width - len(label_right)
    filled = round(percent / 100 * inner)
    return f"{label_left}[{'|' * filled}{' ' * (inner - filled)}{label_right}]"


def take_snapshot(ps=None, limit=TOP_PROCESSES):
    """Instantané courant. `ps` : module psutil (substituable en test)."""
    ps = ps or psutil
    memory = ps.virtual_memory()
    swap = ps.swap_memory()

    processes, running = [], 0
    for proc in ps.process_iter(_ATTRS):
        info = proc.info
        if info.get("status") == ps.STATUS_RUNNING:
            running += 1
        rss = getattr(info.get("memory_info"), "rss", 0) or 0
        processes.append({
            "pid": info.get("pid") or 0,
            "user": info.get("username") or "?",
            "cpu": info.get("cpu_percent") or 0.0,
            "mem": info.get("memory_percent") or 0.0,
            "res": rss,
            "name": info.get("name") or "?",
        })
    total = len(processes)
    processes.sort(key=lambda p: (-p["cpu"], -p["mem"], p["pid"]))

    try:
        load = os.getloadavg()
    except (OSError, AttributeError):
        load = (0.0, 0.0, 0.0)

    return {
        "cpu": ps.cpu_percent(interval=None),
        "mem_used": memory.total - memory.available,
        "mem_total": memory.total,
        "swap_used": swap.used,
        "swap_total": swap.total,
        "tasks": total,
        "running": running,
        "load": load,
        "uptime": time.time() - ps.boot_time(),
        "processes": processes[:limit],
    }


def render_text(snap):
    """Texte monospace : trois barres, une ligne de synthèse, puis les processus."""
    mem_pct = snap["mem_used"] / snap["mem_total"] * 100 if snap["mem_total"] else 0.0
    swap_pct = snap["swap_used"] / snap["swap_total"] * 100 if snap["swap_total"] else 0.0
    load = " ".join(f"{value:.2f}" for value in snap["load"])

    lines = [
        "  " + bar("CPU", snap["cpu"], f"{snap['cpu']:.1f}%"),
        "  " + bar("Mem", mem_pct, f"{human_size(snap['mem_used'])}/{human_size(snap['mem_total'])}"),
        "  " + bar("Swp", swap_pct, f"{human_size(snap['swap_used'])}/{human_size(snap['swap_total'])}"),
        "",
        f"  Tasks: {snap['tasks']}, {snap['running']} running   "
        f"Load average: {load}   Uptime: {format_uptime(snap['uptime'])}",
        "",
        f"  {'PID':>7} {'USER':<10} {'CPU%':>6} {'MEM%':>6} {'RES':>7}  COMMAND",
    ]
    for proc in snap["processes"]:
        lines.append(
            f"  {proc['pid']:>7} {proc['user'][:10]:<10} {proc['cpu']:>6.1f} "
            f"{proc['mem']:>6.1f} {human_size(proc['res']):>7}  {proc['name'][:32]}"
        )
    return "\n".join(lines)
