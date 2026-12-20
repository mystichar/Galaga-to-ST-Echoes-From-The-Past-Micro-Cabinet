#!/usr/bin/env python3
from pathlib import Path
import struct
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000, CS_MODE_BIG_ENDIAN

ROOT = Path(__file__).resolve().parents[1]
rom = (ROOT / "firmware" / "galaga_standup.68k.bin").read_bytes()
out = ROOT / "notes" / "py-export"
md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000 | CS_MODE_BIG_ENDIAN)

stub = rom[0x12FF08:0x12FF08 + 0xF8]
lines = ["stub hex:", stub.hex(), "", "disasm:"]
for insn in md.disasm(stub, 0xFF0000):
    lines.append(f"{insn.address:06X}  {insn.bytes.hex()}  {insn.mnemonic} {insn.op_str}")
(out / "ramstub.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

# pointer search
needles = {
    0x01A7D8: "pad_01A7D8",
    0x0233DA: "pad_end_0233DA",
    0x130000: "pad_130000",
    0x15E000: "pad_end_15E000",
    0x16E48E: "pad_16E48E",
    0x176000: "pad_end_176000",
    0x18B18C: "pad_18B18C",
    0x12FF08: "ramstub_src",
    0x15E100: "galaga_header",
    0x17B500: "galaxian_header",
}
plines = []
for val, name in needles.items():
    pat = struct.pack(">I", val)
    hits = []
    start = 0
    while True:
        i = rom.find(pat, start)
        if i < 0:
            break
        hits.append(i)
        start = i + 1
    plines.append(f"{name} {val:06X} hits={len(hits)} first={[hex(h) for h in hits[:12]]}")

# disassemble around 200001 refs
plines.append("\n--- 0x169260 ---")
for insn in md.disasm(rom[0x169260:0x169360], 0x169260):
    plines.append(f"{insn.address:06X}  {insn.mnemonic} {insn.op_str}")

plines.append("\n--- 0x15E100 header ---")
plines.append(rom[0x15E100:0x15E200].decode("ascii", "replace"))
plines.append("\n--- 0x17B500 header ---")
plines.append(rom[0x17B500:0x17B600].decode("ascii", "replace"))

# VDP init decode
regs = rom[0x2BC:0x2BC + 24]
plines.append("\nVDP init regs:")
for i, b in enumerate(regs):
    plines.append(f"  reg {i:02d} = {b:02X}  cmd={0x8000 | (i << 8) | b:04X}")

(out / "more.txt").write_text("\n".join(plines) + "\n", encoding="utf-8")
print("done")
print("\n".join(plines[:40]))
