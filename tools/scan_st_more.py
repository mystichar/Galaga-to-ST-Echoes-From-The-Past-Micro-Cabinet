#!/usr/bin/env python3
from __future__ import annotations

import struct
from pathlib import Path

from capstone import CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000, Cs

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()
MD = Cs(CS_ARCH_M68K, CS_MODE_BIG_ENDIAN | CS_MODE_M68K_000)


def hexdump(off: int, n: int = 64) -> None:
    for i in range(0, n, 16):
        row = ROM[off + i : off + i + 16]
        print(f"{off+i:06X}: {' '.join(f'{b:02X}' for b in row)}")


def disasm(start: int, size: int = 96) -> None:
    print(f"\n-- disasm {start:06X} --")
    for insn in MD.disasm(ROM[start : start + size], start):
        print(f"{insn.address:06X}  {insn.mnemonic} {insn.op_str}")


def main() -> None:
    print("=== bytes 092D20 ===")
    hexdump(0x092D20, 160)
    disasm(0x092D50, 180)
    disasm(0x092F40, 80)
    disasm(0x0930B0, 120)

    print("\n=== hole neighbor pointer bytes ===")
    hexdump(0x0AE980, 32)
    hexdump(0x0F5DB0, 48)
    hexdump(0x0F5E80, 32)

    print("\n=== FF RAM immediates ===")
    pages = {i: 0 for i in range(256)}
    hits = []
    for off in range(0, len(ROM) - 4, 2):
        val = struct.unpack_from(">I", ROM, off)[0]
        if 0xFFFF0000 <= val <= 0xFFFFFFFF or 0x00FF0000 <= val <= 0x00FFFFFF:
            ram = val & 0xFFFF
            # filter obvious false positives from 0xFFFFFFFF terminators only if isolated
            pages[ram >> 8] += 1
            if (ram >> 8) in range(0x80, 0x86) or (ram >> 8) in range(0xC0, 0xCB) or (ram >> 8) in range(0xD0, 0xD8):
                hits.append((off, val))
    print("candidate-gap hits:")
    for off, val in hits[:40]:
        print(f"  {off:06X} {val:08X} prev={ROM[off-2:off].hex()}")

    print("\n=== boot after reset, look for RAM clear ===")
    disasm(0x2B66, 220)

    print("\n=== jsr 1001E sites ===")
    needle = bytes.fromhex("4EB90001001E")
    idx = 0
    while True:
        i = ROM.find(needle, idx)
        if i < 0:
            break
        print(f"{i:06X}")
        idx = i + 1


if __name__ == "__main__":
    main()
