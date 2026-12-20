#!/usr/bin/env python3
"""Find unused zero-filled holes in the Star Trek ROM."""

from __future__ import annotations

import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()
assert len(ROM) == 0x200000


def u16(off: int) -> int:
    return struct.unpack_from(">H", ROM, off)[0]


def u32(off: int) -> int:
    return struct.unpack_from(">I", ROM, off)[0]


def zero_runs(min_len: int = 256) -> list[tuple[int, int, int]]:
    runs = []
    start = None
    for i, b in enumerate(ROM):
        if b == 0:
            if start is None:
                start = i
        elif start is not None:
            if i - start >= min_len:
                runs.append((start, i, i - start))
            start = None
    if start is not None and len(ROM) - start >= min_len:
        runs.append((start, len(ROM), len(ROM) - start))
    return runs


def find_abs_refs(lo: int, hi: int) -> list[tuple[int, int]]:
    hits = []
    prefixes = [
        bytes.fromhex(x)
        for x in [
            "41F9", "43F9", "45F9", "47F9", "49F9", "4BF9", "4DF9", "4FF9",
            "2079", "2279", "2479", "2679", "2879", "2A79", "2C79", "2E79",
            "4EB9", "4EF9", "4879", "2039", "2239", "2439", "2639", "2839",
            "2A39", "2C39", "2E39", "1039", "3039", "1239", "3239",
            "13F9", "33F9", "23F9", "11F9", "31F9", "21F9",
            "13FC", "33FC", "23FC",
        ]
    ]
    i = 0
    while i < len(ROM) - 6:
        if ROM[i : i + 2] in prefixes:
            val = u32(i + 2) & 0xFFFFFF
            if lo <= val < hi:
                hits.append((i, val))
            i += 2
        else:
            i += 2
    return hits


def find_long_pointers(lo: int, hi: int) -> list[tuple[int, int]]:
    hits = []
    for off in range(0, len(ROM) - 3, 2):
        val = u32(off) & 0xFFFFFF
        if lo <= val < hi:
            hits.append((off, val))
    return hits


def pc_rel_hits(lo: int, hi: int) -> list[tuple[int, int, str]]:
    """Scan likely PC-relative encodings: Bcc/BRA/BSR, LEA d16(PC), and JMP/JSR d16(PC)."""
    hits = []
    for off in range(0, len(ROM) - 4, 2):
        op = u16(off)
        # BRA/BSR/Bcc with 16-bit displacement
        if (op & 0xF000) == 0x6000 and (op & 0x00FF) == 0x0000:
            disp = struct.unpack_from(">h", ROM, off + 2)[0]
            target = (off + 2 + disp) & 0xFFFFFF
            if lo <= target < hi:
                hits.append((off, target, "bcc16"))
        # LEA d16(PC),An  : 0100 xxx 111 111 010
        if (op & 0xF1FF) == 0x41FA:
            disp = struct.unpack_from(">h", ROM, off + 2)[0]
            target = (off + 2 + disp) & 0xFFFFFF
            if lo <= target < hi:
                hits.append((off, target, "lea_pc"))
        # JMP/JSR d16(PC): 4EF A / 4EB A
        if op in (0x4EFA, 0x4EBA):
            disp = struct.unpack_from(">h", ROM, off + 2)[0]
            target = (off + 2 + disp) & 0xFFFFFF
            if lo <= target < hi:
                hits.append((off, target, "jmpjsr_pc"))
    return hits


def main() -> None:
    runs = zero_runs(256)
    print(f"zero runs >= 256: {len(runs)}")
    for lo, hi, n in runs:
        abs_hits = find_abs_refs(lo, hi)
        ptr_hits = find_long_pointers(lo, hi)
        # Ignore pointers that sit inside the hole itself
        ptr_hits = [(o, v) for o, v in ptr_hits if not (lo <= o < hi)]
        pc_hits = pc_rel_hits(lo, hi)
        print(
            f"{lo:06X}-{hi:06X} {n:5d} abs={len(abs_hits)} ptr={len(ptr_hits)} pc={len(pc_hits)}"
        )
        for item in abs_hits[:8]:
            print(f"    abs {item[0]:06X} -> {item[1]:06X}")
        for item in ptr_hits[:8]:
            print(f"    ptr {item[0]:06X} -> {item[1]:06X}")
        for item in pc_hits[:8]:
            print(f"    pc  {item[0]:06X} -> {item[1]:06X} {item[2]}")


if __name__ == "__main__":
    main()
