#!/usr/bin/env python3
"""Check whether candidate holes are covered by nearby asset pointers."""

from __future__ import annotations

import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()

HOLES = [
    (0x0C4EF4, 0x0C4FFE),
    (0x0D3172, 0x0D3294),
    (0x0E5D49, 0x0E5FAC),
    (0x0E7F48, 0x0E8050),
    (0x0F4946, 0x0F4BBE),
    (0x0F5E8A, 0x0F61C2),
]


def looks_like_rom_ptr(val: int) -> bool:
    return 0x000200 <= val <= 0x1FFFFF


def main() -> None:
    print("=== pointer-table scan: any long in hole, table neighbors are ROM ptrs ===")
    for lo, hi in HOLES:
        print(f"\n{lo:06X}-{hi:06X}")
        found = 0
        for off in range(0, len(ROM) - 12, 4):
            val = struct.unpack_from(">I", ROM, off)[0]
            if not (lo <= val < hi):
                continue
            prev = struct.unpack_from(">I", ROM, off - 4)[0] if off >= 4 else 0
            nxt = struct.unpack_from(">I", ROM, off + 4)[0]
            if looks_like_rom_ptr(prev) and looks_like_rom_ptr(nxt):
                print(f"  table {off:06X}: {prev:06X} {val:06X} {nxt:06X}")
                found += 1
        print("  table hits", found)

        # Nearby bases within 0x200 before the hole
        print("  nearby base pointers:")
        for base in range((lo - 0x200) & ~1, lo + 2, 2):
            needle = struct.pack(">I", base)
            idx = 0
            locs = []
            while True:
                i = ROM.find(needle, idx)
                if i < 0:
                    break
                if i % 2 == 0:
                    locs.append(i)
                idx = i + 1
            if locs:
                print(f"    {base:06X} at {[f'{x:06X}' for x in locs[:6]]} n={len(locs)}")


if __name__ == "__main__":
    main()
