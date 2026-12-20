#!/usr/bin/env python3
"""Find Star Trek SRAM and pad-format references."""

from __future__ import annotations

import struct
from pathlib import Path

from capstone import CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000, Cs

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()


def main() -> None:
    md = Cs(CS_ARCH_M68K, CS_MODE_BIG_ENDIAN | CS_MODE_M68K_000)
    print("=== linear sweep SRAM / mapper hits ===")
    hits = []
    off = 0
    while off < len(ROM) - 2:
        insns = list(md.disasm(ROM[off : off + 16], off, count=1))
        if not insns:
            off += 2
            continue
        insn = insns[0]
        text = insn.op_str.lower()
        if "$200" in text or "$a130" in text:
            # Keep only cartridge SRAM / mapper, not coincidental $2000 work immediates unless abs
            if any(token in text for token in ("$2000", "$2001", "$2002", "$2003", "$a130")):
                hits.append(insn)
        off += insn.size if insn.size else 2

    print("hits", len(hits))
    for insn in hits:
        print(f"{insn.address:06X}  {insn.mnemonic} {insn.op_str}")

    print("\n=== even abs.l opcodes whose address is in SRAM window ===")
    abs_l_ops_suffix = 0x39
    count = 0
    for addr in range(0, len(ROM) - 6, 2):
        op = struct.unpack_from(">H", ROM, addr)[0]
        # abs.l EA in low 6 bits, address immediately follows
        if (op & 0x3F) == 0x39:
            val = struct.unpack_from(">I", ROM, addr + 2)[0]
            if 0x00200000 <= val <= 0x00203FFF or val in (0x00A130F1, 0x00A130F0):
                print(f"{addr:06X} op={op:04X} -> {val:08X}")
                count += 1
        # immediate-then-abs.l forms: CMPI/ANDI/ORI/SUBI/ADDI/EORI/BTST
        if (op & 0x3F) == 0x39 and (op & 0xFF00) in (
            0x0000,
            0x0200,
            0x0400,
            0x0600,
            0x0A00,
            0x0C00,
            0x0800,
        ):
            pass
        # LEA/JMP/JSR/PEA/MOVEA already included via low 6 bits for some, handle F9
        if (op & 0xFF) == 0xF9 or op in (0x4EB9, 0x4EF9, 0x4879) or (op & 0xF1FF) == 0x41F9:
            val = struct.unpack_from(">I", ROM, addr + 2)[0]
            if 0x00200000 <= val <= 0x00203FFF:
                print(f"{addr:06X} longop={op:04X} -> {val:08X}")
                count += 1
        # MOVE.L #imm, abs.l : 23FC imm32 addr32
        if op == 0x23FC:
            dest = struct.unpack_from(">I", ROM, addr + 6)[0]
            if 0x00200000 <= dest <= 0x00203FFF:
                print(f"{addr:06X} move.l# -> {dest:08X}")
                count += 1
        if op in (0x13FC, 0x33FC):
            dest = struct.unpack_from(">I", ROM, addr + 4)[0]
            if 0x00200000 <= dest <= 0x00203FFF:
                print(f"{addr:06X} move# -> {dest:08X}")
                count += 1
    print("opcode hits", count)

    print("\n=== pad bit tests near known readers ===")
    for start in (0x0430, 0x3670, 0x10340, 0x10DF0, 0x169F0):
        print(f"\n-- {start:06X} --")
        for insn in md.disasm(ROM[start : start + 48], start):
            print(f"{insn.address:06X}  {insn.mnemonic} {insn.op_str}")


if __name__ == "__main__":
    main()
