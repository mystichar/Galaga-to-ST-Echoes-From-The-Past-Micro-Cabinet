#!/usr/bin/env python3
"""Build a Genesis ROM of Echoes from the Past for the Raspberry Pi cabinet.

The RedKid flash image is not used here. The Pi replaces that hardware, so this
ROM keeps the original Genesis reset, pad reader, and SRAM path, and only
installs the cabinet pause screen.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

import build_port

ROOT = Path(__file__).resolve().parents[1]
PORT = Path(__file__).resolve().parent
OUT_ROM = PORT / "star_trek_pi.md"


def find_vasm() -> Path:
    candidates = [
        ROOT / "tools" / "vasm" / "vasmm68k_mot",
        ROOT / "tools" / "vasm" / "vasmm68k_mot.exe",
    ]
    which = shutil.which("vasmm68k_mot")
    if which:
        candidates.append(Path(which))
    for path in candidates:
        if path.is_file():
            return path
    raise SystemExit("vasmm68k_mot was not found. Build it or place it in tools/vasm.")


def genesis_checksum(rom: bytes) -> int:
    total = 0
    for offset in range(0x200, len(rom), 2):
        total = (total + int.from_bytes(rom[offset : offset + 2], "big")) & 0xFFFF
    return total


def main() -> None:
    build_port.VASM = find_vasm()
    source = build_port.SRC_ROM
    if not source.exists():
        raise SystemExit(f"missing {source}")
    original = source.read_bytes()
    if len(original) != 0x200000:
        raise SystemExit("Star Trek working copy is not 2 MB")
    if original[4:8] != bytes.fromhex("00002B66"):
        raise SystemExit("original reset vector is not 0x00002B66")

    rom = bytearray(original)
    symbols = build_port.patch_pause_screen(rom)
    checksum = genesis_checksum(rom)
    rom[0x18E:0x190] = checksum.to_bytes(2, "big")
    if rom[4:8] != bytes.fromhex("00002B66"):
        raise SystemExit("Pi ROM reset vector changed")
    if source.read_bytes() != original:
        raise SystemExit("working copy changed during the build")

    OUT_ROM.write_bytes(rom)
    print(f"pause tiles {symbols['load_pause_tiles']:06X}")
    print(f"checksum {checksum:04X}")
    print(f"rom {OUT_ROM.name} sha1 {hashlib.sha1(rom).hexdigest()}")


if __name__ == "__main__":
    main()
