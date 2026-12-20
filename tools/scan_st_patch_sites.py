#!/usr/bin/env python3
"""Inspect Star Trek SRAM sites, pad format, RAM use, and hole neighbors."""

from __future__ import annotations

import struct
from pathlib import Path

from capstone import CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000, Cs

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()
MD = Cs(CS_ARCH_M68K, CS_MODE_BIG_ENDIAN | CS_MODE_M68K_000)


def disasm(start: int, size: int = 64) -> None:
    print(f"\n-- {start:06X} --")
    for insn in MD.disasm(ROM[start : start + size], start):
        print(f"{insn.address:06X}  {insn.mnemonic} {insn.op_str}")


def find_all(needle: bytes) -> list[int]:
    locs = []
    idx = 0
    while True:
        i = ROM.find(needle, idx)
        if i < 0:
            return locs
        locs.append(i)
        idx = i + 1


def main() -> None:
    print("=== SRAM candidate byte searches ===")
    for label, needle in [
        ("200001", bytes.fromhex("00200001")),
        ("200003", bytes.fromhex("00200003")),
        ("200000", bytes.fromhex("00200000")),
        ("202001", bytes.fromhex("00202001")),
        ("203FFF", bytes.fromhex("00203FFF")),
        ("A130F1", bytes.fromhex("00A130F1")),
        ("A130F0", bytes.fromhex("00A130F0")),
        ("200020", bytes.fromhex("00200020")),
        ("20203E", bytes.fromhex("0020203E")),
    ]:
        locs = [i for i in find_all(needle) if i % 2 == 0]
        print(f"{label}: {len(locs)} even hits")
        for i in locs[:20]:
            prev = ROM[i - 2 : i].hex() if i >= 2 else ""
            print(f"  {i:06X} prev={prev} ctx={ROM[max(0, i - 4) : i + 6].hex()}")

    for site in (
        0x092D40,
        0x093010,
        0x0BC3A0,
        0x0BCD20,
        0x07C840,
        0x04DBB0,
        0x0AB490,
        0x0AE970,
        0x0AE900,
    ):
        disasm(site, 80)

    print("\n=== pointer table around 0x0AE98A ===")
    base = 0x0AE960
    for off in range(base, base + 0x50, 4):
        val = struct.unpack_from(">I", ROM, off)[0]
        print(f"{off:06X} {val:08X}")

    print("\n=== RAM address histogram from abs.l $FFxxxx ===")
    used = set()
    for off in range(0, len(ROM) - 6, 2):
        op = struct.unpack_from(">H", ROM, off)[0]
        if (op & 0x3F) == 0x39 or (op & 0xFF) == 0xF9 or (op & 0xF1FF) == 0x41F9:
            val = struct.unpack_from(">I", ROM, off + 2)[0] & 0xFFFFFF
            if 0xFF0000 <= val <= 0xFFFFFF:
                used.add(val & 0xFFFF)
        if op in (0x13FC, 0x33FC):
            val = struct.unpack_from(">I", ROM, off + 4)[0] & 0xFFFFFF
            if 0xFF0000 <= val <= 0xFFFFFF:
                used.add(val & 0xFFFF)
        if op == 0x23FC:
            val = struct.unpack_from(">I", ROM, off + 6)[0] & 0xFFFFFF
            if 0xFF0000 <= val <= 0xFFFFFF:
                used.add(val & 0xFFFF)

    pages = {}
    for addr in used:
        pages.setdefault(addr >> 8, 0)
        pages[addr >> 8] += 1
    print("distinct abs RAM refs", len(used))
    for page in range(0x00, 0x100):
        print(f"  FF{page:02X}xx refs={pages.get(page, 0)}")

    print("\n=== pad format sample 0x10DF0 ===")
    disasm(0x10DE8, 96)
    disasm(0x01000, 40)


if __name__ == "__main__":
    main()
