"""get_exe_arch() lit l'en-tête PE sans dépendre de la commande `file`."""

import struct

import pytest

from proton_autogen.core import get_exe_arch


def fake_pe(magic):
    dos = b"MZ" + bytes(58) + struct.pack("<I", 64)
    return dos + b"PE\0\0" + bytes(20) + struct.pack("<H", magic)


@pytest.mark.parametrize("content, expected", [
    (fake_pe(0x10B), "32bit"),
    (fake_pe(0x20B), "64bit"),
    (fake_pe(0x107), "unknown"),
    (b"MZ", "unknown"),
    (b"@echo off\r\n", "unknown"),
])
def test_get_exe_arch(tmp_path, monkeypatch, content, expected):
    monkeypatch.setenv("PATH", "")  # aucun outil externe disponible
    exe = tmp_path / "pe32+.exe"    # le nom ne doit pas influencer le résultat
    exe.write_bytes(content)
    assert get_exe_arch(str(exe)) == expected


def test_get_exe_arch_missing_file(tmp_path):
    assert get_exe_arch(str(tmp_path / "absent.exe")) == "unknown"
