#!/usr/bin/env python3
"""Count Star Trek pad-bit tests for Genesis A, B, and C."""

from __future__ import annotations

import struct
from pathlib import Path

from capstone import CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000, Cs

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()
MD = Cs(CS_ARCH_M68K, CS_MODE_BIG_ENDIAN | CS_MODE_M68K_000)

PAD = {
    0x00FF0F26: "held1",
    0x00FF0F28: "held2",
    0x00FF0F2E: "chg1",
    0x00FF0F30: "chg2",
}

# After invert, Star Trek mask: bit4 B, bit5 C, bit6 A, bit7 Start.
BIT = {4: "B", 5: "C", 6: "A", 7: "Start"}
MASK = {0x10: "B", 0x20: "C", 0x40: "A", 0x80: "Start"}


def main() -> None:
    counts = {name: {"A": 0, "B": 0, "C": 0, "Start": 0} for name in PAD.values()}
    sites = {name: {"A": [], "B": [], "C": [], "Start": []} for name in PAD.values()}

    # Find loads of pad bytes, then look ahead a few instructions for bit tests.
    for off in range(0x200, 0x120000 - 6, 2):
        op = struct.unpack_from(">H", ROM, off)[0]
        if op not in (0x1039, 0x1239, 0x1439, 0x1639, 0x1839, 0x1A39, 0x1C39, 0x1E39):
            continue
        addr = struct.unpack_from(">I", ROM, off + 2)[0]
        if addr not in PAD:
            continue
        window = list(MD.disasm(ROM[off : off + 24], off))
        for insn in window[1:6]:
            text = f"{insn.mnemonic} {insn.op_str}".lower()
            hit = None
            if insn.mnemonic == "btst":
                for bit, name in BIT.items():
                    if f"#{bit}" in insn.op_str or f"#${bit:x}" in text:
                        hit = name
                        break
            elif insn.mnemonic in ("andi", "and") and ".b" in insn.mnemonic or (
                insn.mnemonic.startswith("and") and "#" in insn.op_str
            ):
                for mask, name in MASK.items():
                    token = f"#${mask:x}"
                    token2 = f"#{mask}"
                    if token in text or token2 in text.replace(" ", ""):
                        hit = name
                        break
            if hit:
                counts[PAD[addr]][hit] += 1
                sites[PAD[addr]][hit].append(f"{insn.address:06X} {insn.mnemonic} {insn.op_str}")
                break

    print("=== pad loads followed by A/B/C/Start tests ===")
    totals = {"A": 0, "B": 0, "C": 0, "Start": 0}
    for pad_name, row in counts.items():
        print(pad_name, row)
        for k, v in row.items():
            totals[k] += v
    print("totals", totals)

    print("\n=== sample sites ===")
    for pad_name in ("held1", "chg1"):
        for btn in ("A", "B", "C"):
            print(f"{pad_name} {btn}:")
            for line in sites[pad_name][btn][:8]:
                print(" ", line)

    # Broader scan: btst #4/#5/#6 in the main code window, regardless of source.
    print("\n=== btst #4/#5/#6/#7 in 0x0200-0xA0000 ===")
    btst = {4: 0, 5: 0, 6: 0, 7: 0}
    for insn in MD.disasm(ROM[0x200:0xA0000], 0x200):
        if insn.mnemonic != "btst":
            continue
        for bit in btst:
            if insn.op_str.startswith(f"#{bit}") or insn.op_str.startswith(f"#${bit:x}"):
                btst[bit] += 1
    print(btst)


if __name__ == "__main__":
    main()
