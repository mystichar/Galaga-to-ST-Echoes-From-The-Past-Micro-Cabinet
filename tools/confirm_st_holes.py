#!/usr/bin/env python3
"""Confirm whether Star Trek zero runs are unused code/data holes."""

from __future__ import annotations

import struct
from pathlib import Path

try:
    from capstone import CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000, Cs
except ImportError:
    Cs = None

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()
assert len(ROM) == 0x200000

HOLES = [
    (0x0B8830, 0x0B8976),
    (0x0C4D83, 0x0C4E9A),
    (0x0C4EF4, 0x0C4FFE),
    (0x0C5204, 0x0C5374),
    (0x0D28EA, 0x0D29EE),
    (0x0D3172, 0x0D3294),
    (0x0E5BAB, 0x0E5D12),
    (0x0E5D49, 0x0E5FAC),
    (0x0E7BDC, 0x0E7E1C),
    (0x0E7F48, 0x0E8050),
    (0x0E8C48, 0x0E8D4A),
    (0x0F4946, 0x0F4BBE),
    (0x0F56D4, 0x0F5946),
    (0x0F5E8A, 0x0F61C2),
]


def u16(off: int) -> int:
    return struct.unpack_from(">H", ROM, off)[0]


def u32(off: int) -> int:
    return struct.unpack_from(">I", ROM, off)[0]


def in_any_hole(addr: int) -> tuple[int, int] | None:
    addr &= 0xFFFFFF
    for lo, hi in HOLES:
        if lo <= addr < hi:
            return lo, hi
    return None


def scan_immediates_and_abs() -> dict[tuple[int, int], list[str]]:
    """Find 68000 encodings that embed a long address into a hole."""
    hits: dict[tuple[int, int], list[str]] = {h: [] for h in HOLES}

    # Absolute long EA modes
    abs_ops = {
        0x41F9: "lea.l",
        0x43F9: "lea.l",
        0x45F9: "lea.l",
        0x47F9: "lea.l",
        0x49F9: "lea.l",
        0x4BF9: "lea.l",
        0x4DF9: "lea.l",
        0x4FF9: "lea.l",
        0x4EB9: "jsr",
        0x4EF9: "jmp",
        0x4879: "pea",
    }
    for off in range(0, len(ROM) - 6, 2):
        op = u16(off)
        if op in abs_ops or (op & 0xF1FF) == 0x2079 or (op & 0xFFC0) in (
            0x1039,
            0x3039,
            0x2039,
            0x11F9,
            0x31F9,
            0x21F9,
            0x13C0,
            0x33C0,
            0x23C0,
        ):
            val = u32(off + 2) & 0xFFFFFF
            hole = in_any_hole(val)
            if hole:
                hits[hole].append(f"code {off:06X} {abs_ops.get(op, hex(op))} -> {val:06X}")

        # MOVEA.L #imm / MOVE.L #imm / LEA-like immediates: xxxx7C
        if (op & 0x01FF) == 0x003C or (op & 0xF1FF) == 0x207C:
            if off + 6 <= len(ROM):
                val = u32(off + 2) & 0xFFFFFF
                hole = in_any_hole(val)
                if hole:
                    hits[hole].append(f"imm  {off:06X} {op:04X} -> {val:06X}")

        # CMPI/ADDI/SUBI etc. with long immediate then EA - skip unless EA is abs
        if op in (0x0CB9, 0x0C79, 0x0C39):  # CMPI.L/W/B abs.l
            # imm then abs
            pass

    # Dedicated long-immediate opcodes: MOVE.L #imm,Dn = 2n3C, MOVEA.L #imm,An = 2n7C already covered
    for off in range(0, len(ROM) - 6, 2):
        op = u16(off)
        if (op & 0xF1FF) == 0x203C or (op & 0xF1FF) == 0x207C:
            val = u32(off + 2) & 0xFFFFFF
            hole = in_any_hole(val)
            if hole:
                hits[hole].append(f"movi {off:06X} {op:04X} -> {val:06X}")
        if op in (0x0C80, 0x0C81, 0x0C82, 0x0C83, 0x0C84, 0x0C85, 0x0C86, 0x0C87):
            val = u32(off + 2) & 0xFFFFFF
            hole = in_any_hole(val)
            if hole:
                hits[hole].append(f"cmpi {off:06X} -> {val:06X}")
    return hits


def scan_pointer_tables() -> dict[tuple[int, int], list[str]]:
    """Look for even-aligned long pointers whose neighbors also look like ROM pointers."""
    hits: dict[tuple[int, int], list[str]] = {h: [] for h in HOLES}
    for off in range(0, len(ROM) - 4, 2):
        val = u32(off) & 0xFFFFFF
        hole = in_any_hole(val)
        if not hole:
            continue
        # Require high byte 00 and that this looks like a table: neighbor also a ROM-ish pointer or small
        prev = u32(off - 4) & 0xFFFFFF if off >= 4 else 0
        nxt = u32(off + 4) & 0xFFFFFF if off + 8 <= len(ROM) else 0
        romish = lambda v: v < 0x200000 or 0xFF0000 <= v <= 0xFFFFFF
        if ROM[off] == 0 and (romish(prev) or romish(nxt)):
            # Filter instruction false positives: ANDI.W #$000F,Dn ; BRA.W
            window = ROM[max(0, off - 2) : off + 6]
            if window[0:2] in (b"\x02\x40", b"\x02\x41", b"\x02\x42", b"\x02\x43",
                               b"\x02\x44", b"\x02\x45", b"\x02\x46", b"\x02\x47") and window[2:4] == b"\x00\x0F":
                continue
            hits[hole].append(
                f"ptr  {off:06X} -> {val:06X} prev={prev:06X} next={nxt:06X}"
            )
    return hits


def capstone_refs() -> dict[tuple[int, int], list[str]]:
    hits: dict[tuple[int, int], list[str]] = {h: [] for h in HOLES}
    if Cs is None:
        return hits
    md = Cs(CS_ARCH_M68K, CS_MODE_BIG_ENDIAN | CS_MODE_M68K_000)
    md.detail = False
    # Linear sweep is noisy in data, but immediate operands are still useful.
    for insn in md.disasm(ROM, 0):
        text = insn.op_str.lower()
        if "$" not in text and "0x" not in text:
            continue
        for token in text.replace("#", " ").replace(",", " ").replace("(", " ").replace(")", " ").split():
            token = token.strip("$")
            try:
                val = int(token, 16) if any(c in "abcdef" for c in token) or token.startswith("0") else int(token, 16)
            except ValueError:
                continue
            hole = in_any_hole(val)
            if hole and val >= 0x1000:
                hits[hole].append(f"cs   {insn.address:06X} {insn.mnemonic} {insn.op_str}")
    return hits


def neighbor_context(lo: int, hi: int) -> str:
    before = ROM[max(0, lo - 16) : lo]
    after = ROM[hi : min(len(ROM), hi + 16)]
    return f"before={before.hex()} after={after.hex()}"


def main() -> None:
    imm = scan_immediates_and_abs()
    ptr = scan_pointer_tables()
    print("=== hole confirmation ===")
    for lo, hi in HOLES:
        print(f"\n{lo:06X}-{hi:06X} {hi-lo} bytes  {neighbor_context(lo, hi)}")
        print(f"  imm/abs hits: {len(imm[(lo, hi)])}")
        for line in imm[(lo, hi)][:12]:
            print("   ", line)
        print(f"  table-like ptr hits: {len(ptr[(lo, hi)])}")
        for line in ptr[(lo, hi)][:12]:
            print("   ", line)

    print("\n=== exact longword search for hole starts ===")
    for lo, hi in HOLES:
        needle = struct.pack(">I", lo)
        found = []
        start = 0
        while True:
            i = ROM.find(needle, start)
            if i < 0:
                break
            found.append(i)
            start = i + 1
        print(f"  {lo:06X}: {len(found)} occurrences at {[f'{x:06X}' for x in found[:8]]}")


if __name__ == "__main__":
    main()
