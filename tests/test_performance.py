"""Fenêtre « Performances » (style htop) : calcul et rendu sans écran."""

from types import SimpleNamespace as NS

import pytest

from proton_autogen import performance as perf

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("size, expected", [
    (0, "0B"), (512, "512B"), (2048, "2K"), (650 * 1024**2, "650M"),
    (int(3.12 * 1024**3), "3.12G"), (-5, "0B"),
])
def test_human_size(size, expected):
    assert perf.human_size(size) == expected


@pytest.mark.parametrize("seconds, expected", [
    (0, "00:00:00"), (59, "00:00:59"), (3661, "01:01:01"), (90000, "1d 01:00:00"),
])
def test_format_uptime(seconds, expected):
    assert perf.format_uptime(seconds) == expected


def test_bar_fills_in_proportion_and_keeps_its_width():
    empty, half, full = (perf.bar("CPU", p, f"{p}%") for p in (0, 50, 100))
    assert len(empty) == len(half) == len(full) == len("CPU[]") + perf.BAR_WIDTH
    assert empty.count("|") == 0
    assert full.count("|") == perf.BAR_WIDTH - len("100%")
    assert 0 < half.count("|") < full.count("|")


def test_bar_clamps_out_of_range_values():
    assert perf.bar("CPU", 250, "x").count("|") == perf.BAR_WIDTH - 1
    assert perf.bar("CPU", -10, "x").count("|") == 0


def fake_psutil(procs):
    GiB = 1024**3
    return NS(
        STATUS_RUNNING="running",
        virtual_memory=lambda: NS(total=16 * GiB, available=12 * GiB),
        swap_memory=lambda: NS(total=0, used=0),
        cpu_percent=lambda interval=None: 27.3,
        boot_time=lambda: 0.0,
        process_iter=lambda attrs: [NS(info=info) for info in procs],
    )


PROCS = [
    {"pid": 10, "name": "idle", "username": "root", "cpu_percent": 0.0, "memory_percent": 0.1,
     "memory_info": NS(rss=10 * 1024**2), "status": "sleeping"},
    {"pid": 20, "name": "wine-preloader", "username": "serge", "cpu_percent": 35.2,
     "memory_percent": 4.1, "memory_info": NS(rss=650 * 1024**2), "status": "running"},
    {"pid": 30, "name": "denied", "username": None, "cpu_percent": None,
     "memory_percent": None, "memory_info": None, "status": None},   # accès refusé
]


def test_snapshot_sorts_by_cpu_and_counts_tasks():
    snap = perf.take_snapshot(fake_psutil(PROCS), limit=2)
    assert [p["pid"] for p in snap["processes"]] == [20, 10]
    assert (snap["tasks"], snap["running"]) == (3, 1)
    assert snap["mem_used"] == 4 * 1024**3 and snap["cpu"] == 27.3


def test_snapshot_tolerates_missing_process_info():
    snap = perf.take_snapshot(fake_psutil(PROCS))
    denied = next(p for p in snap["processes"] if p["pid"] == 30)
    assert denied == {"pid": 30, "user": "?", "cpu": 0.0, "mem": 0.0, "res": 0, "name": "denied"}


def test_render_text_has_bars_summary_and_process_table():
    text = perf.render_text(perf.take_snapshot(fake_psutil(PROCS)))
    lines = text.splitlines()
    assert lines[0].lstrip().startswith("CPU[") and "27.3%" in lines[0]
    assert "4.00G/16.00G" in lines[1]
    assert lines[2].lstrip().startswith("Swp[") and "0B/0B" in lines[2]
    assert "Tasks: 3, 1 running" in text and "Uptime:" in text
    assert "wine-preloader" in text and "650M" in text
    assert text.index("wine-preloader") < text.index("idle")      # tri par CPU


def test_real_snapshot_smoke():
    pytest.importorskip("psutil")
    snap = perf.take_snapshot(limit=5)
    assert snap["tasks"] > 0 and len(snap["processes"]) <= 5
    assert perf.render_text(snap).count("\n") >= 7


def test_every_locale_has_the_dialog_title():
    import json
    from pathlib import Path
    import proton_autogen
    for path in (Path(proton_autogen.__file__).parent / "locales").glob("*.json"):
        if "_" not in path.name:
            assert json.loads(path.read_text(encoding="utf-8")).get("dialog_title_performance"), path.name
