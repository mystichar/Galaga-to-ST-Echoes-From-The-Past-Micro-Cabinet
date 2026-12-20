#!/usr/bin/env python3
"""Cross-check Galaga Micro Player Pro 68000 firmware analysis."""

from __future__ import annotations

import collections
import hashlib
import pathlib
import struct

from capstone import CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000, Cs

ROOT = pathlib.Path(__file__).resolve().parents[1]
ROM_PATH = ROOT / "firmware" / "galaga_standup.68k.bin"
OUT = ROOT / "notes" / "py-export"
OUT.mkdir(parents=True, exist_ok=True)

rom = ROM_PATH.read_bytes()
assert len(rom) == 0x200000

md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000 | CS_MODE_BIG_ENDIAN)
md.detail = False


def u16(off: int) -> int:
    return struct.unpack_from(">H", rom, off)[0]


def u32(off: int) -> int:
    return struct.unpack_from(">I", rom, off)[0]


def disasm_range(start: int, end: int) -> list[str]:
    lines = []
    for insn in md.disasm(rom[start:end], start):
        lines.append(f"{insn.address:06X}  {insn.mnemonic} {insn.op_str}".rstrip())
    return lines


def dump(name: str, lines: list[str]) -> None:
    (OUT / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


# Header / vectors
lines = [
    f"sha1={hashlib.sha1(rom).hexdigest()}",
    f"ssp={u32(0):08X} pc={u32(4):08X}",
    f"hint={u32(0x70):08X} vint={u32(0x78):08X}",
    "header=" + rom[0x100:0x200].decode("ascii", "replace"),
]
dump("header.txt", lines)

dump("boot.txt", disasm_range(0x200, 0x2A2) + [""] + disasm_range(0x30E, 0x3C6))
dump("main.txt", disasm_range(0x4A8, 0x6C8))
dump("input_4084.txt", disasm_range(0x4084, 0x41C2))
dump("video_4698.txt", disasm_range(0x4698, 0x48F0))
dump("video_4240.txt", disasm_range(0x4240, 0x4472))
dump("bank_10aa.txt", disasm_range(0x10AA, 0x139E))
dump("func_0bf0.txt", disasm_range(0x0BF0, 0x0C26))
dump("func_351c.txt", disasm_range(0x351C, 0x3528))
dump("func_3650.txt", disasm_range(0x3650, 0x369E))
dump("func_3aca.txt", disasm_range(0x3ACA, 0x3C46))
dump("func_3c46.txt", disasm_range(0x3C46, 0x3C98))
dump("func_4472.txt", disasm_range(0x4472, 0x464A))
dump("func_4c8e.txt", disasm_range(0x4C8E, 0x5216))
dump("ramstub_12ff08.txt", disasm_range(0x12FF08, 0x130000))
dump("func_17d2ce.txt", disasm_range(0x17D2CE, 0x17D310))

# Recursive descent over ROM for MMIO immediates in real instructions
mmio_hits: dict[int, list[str]] = collections.defaultdict(list)
visited = set()
queue = [0x200, 0x398, 0x39A, 0x3B0, 0x4A8]
# Seed Ghidra function entries from the earlier export
func_file = ROOT / "notes" / "ghidra-export" / "functions.txt"
if func_file.exists():
    for line in func_file.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if parts and len(parts[0]) == 8:
            try:
                queue.append(int(parts[0], 16))
            except ValueError:
                pass

interesting_ranges = (
    (0x000000, 0x000001),
    (0xA00000, 0xA0FFFF),
    (0xA10000, 0xA141FF),
    (0xB00000, 0xB010FF),
    (0xC00000, 0xC0001F),
)

def is_mmio(val: int) -> bool:
    return any(lo <= val <= hi for lo, hi in interesting_ranges)

while queue:
    pc = queue.pop()
    if pc in visited or pc < 0 or pc >= 0x200000 or pc & 1:
        continue
    # Disassemble a linear window, follow branches/calls.
    addr = pc
    steps = 0
    while addr < 0x200000 and steps < 4000:
        if addr in visited and addr != pc:
            break
        insns = list(md.disasm(rom[addr:addr + 16], addr, count=1))
        if not insns:
            break
        insn = insns[0]
        visited.add(addr)
        text = f"{insn.address:06X}  {insn.mnemonic} {insn.op_str}".rstrip()
        # Collect absolute addresses appearing as immediates in the operand text.
        op = insn.op_str.replace("$", "0x")
        for token in op.replace(",", " ").replace("(", " ").replace(")", " ").split():
            if token.startswith("0x"):
                try:
                    val = int(token, 16)
                except ValueError:
                    continue
                if is_mmio(val):
                    mmio_hits[val].append(text)
        mnem = insn.mnemonic
        # Follow direct control flow.
        if mnem in {"bra", "bsr", "jmp", "jsr"} or mnem.startswith("b"):
            if "0x" in op or op.startswith("$"):
                # Capstone m68k typically prints $xxxxxx
                pass
            target = None
            raw = insn.op_str
            if raw.startswith("$"):
                try:
                    target = int(raw[1:].split(".")[0], 16)
                except ValueError:
                    target = None
            elif raw.startswith("0x"):
                try:
                    target = int(raw.split(".")[0], 16)
                except ValueError:
                    target = None
            if target is not None and 0x200 <= target < 0x200000:
                queue.append(target)
        if mnem in {"rts", "rte", "rtr", "jmp"} and not insn.op_str.startswith("$"):
            # indirect jmp ends this path
            if mnem != "jmp" or not insn.op_str.startswith("$"):
                if mnem in {"rts", "rte", "rtr"}:
                    break
                if mnem == "jmp":
                    break
        if mnem == "jmp" and insn.op_str.startswith("$"):
            break
        if mnem == "bra":
            break
        addr += insn.size
        steps += 1

mmio_lines = []
for addr in sorted(mmio_hits):
    uniq = []
    seen = set()
    for item in mmio_hits[addr]:
        if item not in seen:
            seen.add(item)
            uniq.append(item)
    mmio_lines.append(f"\n== {addr:06X} ({len(uniq)}) ==")
    mmio_lines.extend("  " + x for x in uniq)
dump("mmio-from-code.txt", mmio_lines)

# Padding / fill scan
def runs(fill: int, min_len: int = 4096):
    out = []
    start = None
    for i, b in enumerate(rom):
        if b == fill:
            if start is None:
                start = i
        elif start is not None:
            if i - start >= min_len:
                out.append((start, i, i - start, fill))
            start = None
    if start is not None and len(rom) - start >= min_len:
        out.append((start, len(rom), len(rom) - start, fill))
    return out

pad_lines = ["fill runs >= 4KiB"]
for start, end, length, fill in runs(0x00) + runs(0xFF) + runs(0xAA) + runs(0x55):
    pad_lines.append(f"  {start:06X}-{end:06X} fill={fill:02X} {length} bytes ({length/1024:.1f} KiB)")

# Search for 32-bit pointers into padding from code-looking regions: scan all aligned longs in first 128KiB and tables
regions = [
    (0x01A7D8, 0x0233DA),
    (0x130000, 0x15E000),
    (0x16E48E, 0x176000),
    (0x18B18C, 0x200000),
]
pad_lines.append("\npointer hits from 68000 code window 0x000200-0x012000 and 0x164000-0x18B18C")
scan_windows = [(0x200, 0x12000), (0x164000, 0x18B18C), (0x12F000, 0x130000)]
for lo, hi in regions:
    pad_lines.append(f"\nregion {lo:06X}-{hi:06X}")
    hits = []
    for wlo, whi in scan_windows:
        for off in range(wlo, whi - 3, 2):
            val = u32(off)
            if lo <= val < hi:
                hits.append((off, val))
    pad_lines.append(f"  aligned pointer hits: {len(hits)}")
    for off, val in hits[:40]:
        pad_lines.append(f"    {off:06X} -> {val:06X}")
dump("padding.txt", pad_lines)

# Z80 blob copied at boot: 0x3C6 length 0xE2
blob = rom[0x3C6:0x4A8]
(ROOT / "firmware" / "z80_boot.bin").write_bytes(blob)
dump("z80-boot-hex.txt", [
    f"size={len(blob)} sha1={hashlib.sha1(blob).hexdigest()}",
    blob.hex(),
])

# Star Trek header comparison
st = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()
st_lines = [
    f"size={len(st)} sha1={hashlib.sha1(st).hexdigest()}",
    f"ssp={struct.unpack_from('>I', st, 0)[0]:08X} pc={struct.unpack_from('>I', st, 4)[0]:08X}",
    "header=" + st[0x100:0x200].decode("ascii", "replace"),
    f"rom={struct.unpack_from('>I', st, 0x1A0)[0]:08X}-{struct.unpack_from('>I', st, 0x1A4)[0]:08X}",
    f"ram={struct.unpack_from('>I', st, 0x1A8)[0]:08X}-{struct.unpack_from('>I', st, 0x1AC)[0]:08X}",
    f"sram_field={st[0x1B0:0x1BC].hex()}",
    f"region={st[0x1F0:0x1F3]!r}",
]
dump("star-trek-header.txt", st_lines)

print(f"wrote exports to {OUT}")
print(f"code bytes visited: {len(visited)}")
print(f"mmio addresses: {len(mmio_hits)}")
