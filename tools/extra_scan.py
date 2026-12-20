#!/usr/bin/env python3
from pathlib import Path
import hashlib
import struct
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000, CS_MODE_BIG_ENDIAN

ROOT = Path(__file__).resolve().parents[1]
rom = (ROOT / "firmware" / "galaga_standup.68k.bin").read_bytes()
out = ROOT / "notes" / "py-export"
md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000 | CS_MODE_BIG_ENDIAN)

lines = []
lines.append("vdp regs " + rom[0x2BC:0x2BC + 24].hex())
lines.append("init table " + rom[0x2A2:0x30E].hex())
lines.append("byte 11174 = %02X" % rom[0x11174])
lines.append("header rom %08X-%08X" % struct.unpack_from(">II", rom, 0x1A0))
lines.append("header ram %08X-%08X" % struct.unpack_from(">II", rom, 0x1A8))
lines.append("sram field " + rom[0x1B0:0x1BC].hex())

stub = rom[0x12FF08:0x12FF08 + 0xF8]
lines.append("ram stub sha1 " + hashlib.sha1(stub).hexdigest())
lines.append("--- RAM stub relocated to FF0000 ---")
for insn in md.disasm(stub, 0xFF0000):
    lines.append(f"{insn.address:06X}  {insn.mnemonic} {insn.op_str}")

lines.append("--- abs opcode refs into padding ---")
prefixes = [
    bytes.fromhex(x)
    for x in [
        "41F9", "43F9", "45F9", "47F9", "49F9", "4BF9", "4DF9", "4FF9",
        "2079", "2279", "2479", "2679", "2879", "2A79", "2C79", "2E79",
        "4EB9", "4EF9", "4879", "2039", "2239", "2439", "2639", "2839",
        "2A39", "2C39", "2E39", "1039", "3039", "1239", "3239",
        "13FC", "33FC", "23FC", "11FC", "31FC", "21FC",
    ]
]
regions = [(0x01A7D8, 0x0233DA), (0x130000, 0x15E000), (0x16E48E, 0x176000), (0x18B18C, 0x200000)]
for lo, hi in regions:
    hits = []
    i = 0
    while i < len(rom) - 6:
        if rom[i:i + 2] in prefixes:
            val = struct.unpack_from(">I", rom, i + 2)[0] & 0xFFFFFF
            if lo <= val < hi:
                hits.append((i, rom[i:i + 2].hex(), val))
            i += 2
        else:
            i += 2
    lines.append(f"{lo:06X}-{hi:06X} opcode hits {len(hits)}")
    for h in hits[:30]:
        lines.append(f"  {h[0]:06X} {h[1]} {h[2]:06X}")

lines.append("--- padding uniqueness ---")
for lo, hi, fill in [
    (0x01A7D8, 0x0233DA, 0),
    (0x130000, 0x15E000, 0),
    (0x16E48E, 0x176000, 0xFF),
    (0x18B18C, 0x200000, 0xFF),
]:
    chunk = rom[lo:hi]
    lines.append(f"{lo:06X}-{hi:06X} unique={sorted(set(chunk))} fill={fill:02X}")

# A11310 and 200000 immediates in first 128k of code plus 0x164000 region
lines.append("--- selected immediates ---")
for off in range(0, len(rom) - 3, 2):
    val = struct.unpack_from(">I", rom, off)[0]
    if val in (0x00A11310, 0x00200000, 0x00200001, 0x00A130F1, 0x00A130F0):
        # keep only likely instruction sites in analyzed code bands
        if off < 0x12000 or 0x164000 <= off < 0x18B18C or 0x12F000 <= off < 0x130000:
            lines.append(f"{off:06X} {val:08X}")

(out / "extra-scan.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("wrote", out / "extra-scan.txt")
