#!/usr/bin/env python3
"""Find safer Star Trek holes and unused work-RAM runs."""

from __future__ import annotations

import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()


def zero_runs(min_len: int) -> list[tuple[int, int]]:
    runs = []
    start = None
    for i, b in enumerate(ROM):
        if b == 0:
            if start is None:
                start = i
        elif start is not None:
            if i - start >= min_len:
                runs.append((start, i))
            start = None
    if start is not None and len(ROM) - start >= min_len:
        runs.append((start, len(ROM)))
    return runs


def rom_pointers() -> list[tuple[int, int]]:
    ptrs = []
    for off in range(0, len(ROM) - 4, 2):
        val = struct.unpack_from(">I", ROM, off)[0]
        if 0x000200 <= val <= 0x1FFFFF:
            # keep only if previous opcode looks like an address load or the value sits in a pointer-looking table
            ptrs.append((off, val))
    return ptrs


def ram_used_pages() -> set[int]:
    used = set()
    for off in range(0, len(ROM) - 6, 2):
        op = struct.unpack_from(">H", ROM, off)[0]
        vals = []
        if (op & 0x3F) == 0x39:
            vals.append(struct.unpack_from(">I", ROM, off + 2)[0])
            if off + 8 <= len(ROM):
                vals.append(struct.unpack_from(">I", ROM, off + 4)[0])
        if (op & 0xFF) == 0xF9 or (op & 0xF1FF) in (0x41F9, 0x207C, 0x203C) or op in (
            0x4879,
            0x23FC,
            0x13FC,
            0x33FC,
        ):
            delta = 6 if op == 0x23FC else 4 if op in (0x13FC, 0x33FC) else 2
            if off + delta + 4 <= len(ROM):
                vals.append(struct.unpack_from(">I", ROM, off + delta)[0])
        for val in vals:
            if 0x00FF0000 <= val <= 0x00FFFFFF:
                used.add((val & 0xFFFF) >> 8)
    # also mark pages mentioned by any even-aligned RAM pointer
    for off in range(0, len(ROM) - 4, 2):
        val = struct.unpack_from(">I", ROM, off)[0]
        if 0x00FF0000 <= val <= 0x00FFFFFF:
            prev = struct.unpack_from(">H", ROM, off - 2)[0] if off >= 2 else 0
            if (prev & 0xF1FF) in (0x41F9, 0x207C, 0x203C) or prev in (0x4879,):
                used.add((val & 0xFFFF) >> 8)
    return used


def main() -> None:
    print("=== zero runs >= 200 with pointer coverage ===")
    ptrs = rom_pointers()
    for lo, hi in zero_runs(200):
        inside = [(o, v) for o, v in ptrs if lo <= v < hi]
        nearby = [(o, v) for o, v in ptrs if lo - 0x80 <= v < lo]
        # filter nearby to opcode-looking sites
        nearby_code = []
        for o, v in nearby:
            if o >= 2:
                op = struct.unpack_from(">H", ROM, o - 2)[0]
                if (op & 0xF1FF) in (0x41F9, 0x207C) or (op & 0xFF) == 0xF9:
                    nearby_code.append((o, v, op))
        inside_code = []
        for o, v in inside:
            if o >= 2:
                op = struct.unpack_from(">H", ROM, o - 2)[0]
                if (op & 0xF1FF) in (0x41F9, 0x207C) or (op & 0xFF) == 0xF9 or (op & 0x3F) == 0x39:
                    inside_code.append((o, v, op))
        print(
            f"{lo:06X}-{hi:06X} {hi-lo:4d} inside_ptr={len(inside)} inside_code={len(inside_code)} nearby_code={len(nearby_code)}"
        )
        for item in inside_code[:4]:
            print(f"    inside {item[0]:06X} -> {item[1]:06X} op={item[2]:04X}")
        for item in nearby_code[:4]:
            print(f"    nearby {item[0]:06X} -> {item[1]:06X} op={item[2]:04X}")

    print("\n=== unused RAM page runs ===")
    used = ram_used_pages()
    run_start = None
    for page in range(256):
        free = page not in used
        if free and run_start is None:
            run_start = page
        elif not free and run_start is not None:
            print(f"  FF{run_start:02X}00-FF{page-1:02X}FF  {(page-run_start)*256} bytes")
            run_start = None
    if run_start is not None:
        print(f"  FF{run_start:02X}00-FFFFFF  {(256-run_start)*256} bytes")

    print("\n=== asset 0x0F5DC2 extent ===")
    start = 0x0F5DC2
    # print nonzero islands until 0x0F6300
    i = start
    while i < 0x0F6300:
        if ROM[i] != 0:
            j = i
            while j < 0x0F6300 and ROM[j] != 0:
                j += 1
            print(f"  nonzero {i:06X}-{j:06X} ({j-i})")
            i = j
        else:
            i += 1


if __name__ == "__main__":
    main()
