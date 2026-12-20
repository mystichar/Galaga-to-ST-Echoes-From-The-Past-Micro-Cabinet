#!/usr/bin/env python3
from __future__ import annotations

import struct
from pathlib import Path

from capstone import CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000, Cs

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()
MD = Cs(CS_ARCH_M68K, CS_MODE_BIG_ENDIAN | CS_MODE_M68K_000)


def main() -> None:
    print("=== SRAM descriptor table at 0x092BFE ===")
    off = 0x092BFE
    total = 0
    while True:
        ptr = struct.unpack_from(">I", ROM, off)[0]
        if ptr == 0xFFFFFFFF:
            print(f"{off:06X} terminator")
            break
        size = struct.unpack_from(">H", ROM, off + 4)[0]
        print(f"{off:06X} ptr={ptr:08X} size={size}")
        total += size
        off += 6
        if off > 0x092D40:
            print("table overrun")
            break
    print("total payload bytes", total)
    print("even/odd span needed", total * 2)

    print("\n=== all abs refs to 0020xxxx ===")
    for addr in range(0, len(ROM) - 6, 2):
        op = struct.unpack_from(">H", ROM, addr)[0]
        if (op & 0xF1FF) == 0x41F9 or (op & 0xFF) == 0xF9 or op in (0x4EB9, 0x4EF9):
            val = struct.unpack_from(">I", ROM, addr + 2)[0]
            if 0x00200000 <= val <= 0x00203FFF:
                print(f"{addr:06X} op={op:04X} -> {val:08X}")
        if (op & 0x3F) == 0x39:
            # address may be at +2 or +4 depending on immediate
            for delta in (2, 4):
                if addr + delta + 4 <= len(ROM):
                    val = struct.unpack_from(">I", ROM, addr + delta)[0]
                    if 0x00200000 <= val <= 0x00203FFF:
                        print(f"{addr:06X} ea39 delta{delta} op={op:04X} -> {val:08X}")

    print("\n=== asset table longs around 0x0AE970 ===")
    for off in range(0x0AE970, 0x0AE9C0, 2):
        print(f"{off:06X} {struct.unpack_from('>H', ROM, off)[0]:04X}")

    print("\n=== bytes from 0x0F5DC2 ===")
    start = 0x0F5DC2
    chunk = ROM[start : start + 64]
    print(chunk.hex())
    # find next non-zero after start
    i = start
    while i < 0x0F6200 and ROM[i] == 0:
        i += 1
    print(f"first nonzero after/at start: {i:06X} = {ROM[i]:02X}")

    print("\n=== RAM pointer coverage, 256-byte pages ===")
    covered = [False] * 256
    for off in range(0, len(ROM) - 4, 2):
        val = struct.unpack_from(">I", ROM, off)[0]
        if 0x00FF0000 <= val <= 0x00FFFFFF:
            # require previous word looks like lea/movea/pea/move.l #
            if off >= 2:
                op = struct.unpack_from(">H", ROM, off - 2)[0]
                if (op & 0xF1FF) in (0x41F9, 0x207C, 0x203C) or op in (0x4879, 0x23FC, 0x21FC, 0x227C, 0x247C, 0x267C, 0x287C, 0x2A7C, 0x2C7C, 0x2E7C):
                    covered[(val & 0xFFFF) >> 8] = True
                    print(f"ptr {off-2:06X} op={op:04X} -> {val:08X}")
    print("covered pages:")
    for i, flag in enumerate(covered):
        if flag:
            print(f"  FF{i:02X}")


if __name__ == "__main__":
    main()
