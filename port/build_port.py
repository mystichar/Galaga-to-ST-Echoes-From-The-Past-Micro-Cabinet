#!/usr/bin/env python3
"""Build the 2 MB Star Trek Micro Player Pro flash image."""

from __future__ import annotations

import hashlib
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = Path(__file__).resolve().parent
SRC_ROM = ROOT / "firmware" / "star_trek_echoes.md"
ORIG_ROM = ROOT / "ROM" / "Star Trek - The Next Generation - Echoes from the Past (USA) (v1.1).md"
VASM = ROOT / "tools" / "vasm" / "vasmm68k_mot.exe"
SHIM_S = PORT / "shim.s"
SHIM_BIN = PORT / "shim.bin"
SHIM_LST = PORT / "shim.lst"
OUT_68K = PORT / "star_trek_mpp.68k.bin"
OUT_FLASH = PORT / "star_trek_mpp.bin"

SHIM_BASE = 0x0F4946
SHIM_HOLE_END = 0x0F4BBE
PAD_BASE = 0x0F56D4
PAD_HOLE_END = 0x0F5946
SRAM_RAM = 0x00FF9C40

PAD_JSR_SITES = [
    0x00027C,
    0x00366A,
    0x00369E,
    0x008312,
    0x010342,
    0x01034A,
    0x0103FA,
    0x08EA26,
    0x091E6A,
    0x092F48,
    0x0932DE,
]

# bsr.w callers cannot reach the shim, so the original reader entry jumps there.
PAD_READER_ENTRY = 0x01001E
PAD_READER_ENTRY_BYTES = bytes.fromhex("48E7E0BC123C")

# Even-byte SRAM bases used by the save/load routines.
SRAM_LEA_SITES = [
    0x092D5C,
    0x092D62,
    0x092DA6,
    0x092DAC,
    0x09302C,
    0x09307A,
    0x0930CC,
    0x093120,
]

# addq.l #1,An skips the unused odd/even companion byte. Packed RAM uses nop.
SRAM_SKIP_NOPS = [
    0x092D8C,  # addq.l #1,a5
    0x092D8E,  # addq.l #1,a6
    0x092D9A,
    0x092D9C,
    0x09304E,
    0x09309C,
    0x0930F0,
    0x093144,
]

# addq.l #2 becomes addq.l #1 once the companion byte is gone.
SRAM_STEP_ONE = [
    0x092DCE,  # addq.l #2,a5
    0x092DD0,  # addq.l #2,a6
]

# Checksum high byte sits one packed byte after the low byte, not two.
SRAM_CHECKSUM_DISP = [
    0x092DDC,  # move.b 2(a5),d2
    0x092DE0,  # move.b 2(a6),d3
    0x093058,
    0x0930A6,
    0x0930FA,
    0x09314E,
]


def sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def assemble() -> tuple[bytes, dict[str, int]]:
    subprocess.run(
        [str(VASM), "-Fbin", "-o", str(SHIM_BIN), "-L", str(SHIM_LST), str(SHIM_S)],
        check=True,
    )
    blob = SHIM_BIN.read_bytes()
    symbols: dict[str, int] = {}
    for line in SHIM_LST.read_text(errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].startswith("A:"):
            symbols[parts[0]] = int(parts[1][2:], 16)
    return blob, symbols


def expect(rom: bytearray, off: int, expected: bytes) -> None:
    got = bytes(rom[off : off + len(expected)])
    if got != expected:
        raise SystemExit(f"unexpected bytes at {off:06X}: {got.hex()} != {expected.hex()}")


def patch_sram(rom: bytearray) -> None:
    ram = struct.pack(">I", SRAM_RAM)
    for site in SRAM_LEA_SITES:
        op = bytes(rom[site : site + 2])
        if op not in (b"\x4B\xF9", b"\x4D\xF9"):
            raise SystemExit(f"SRAM lea opcode missing at {site:06X}")
        rom[site + 2 : site + 6] = ram

    for site in SRAM_SKIP_NOPS:
        expect(rom, site, b"\x52")  # addq.l #1
        rom[site : site + 2] = b"\x4E\x71"

    for site in SRAM_STEP_ONE:
        expect(rom, site, b"\x54")  # addq.l #2
        rom[site] = 0x52  # addq.l #1, same register

    for site in SRAM_CHECKSUM_DISP:
        expect(rom, site + 2, b"\x00\x02")
        rom[site + 3] = 0x01


def word_swap(data: bytes) -> bytes:
    out = bytearray(data)
    for i in range(0, len(out), 2):
        out[i], out[i + 1] = out[i + 1], out[i]
    return bytes(out)


def main() -> None:
    if not SRC_ROM.exists():
        raise SystemExit(f"missing {SRC_ROM}")
    original = SRC_ROM.read_bytes()
    if len(original) != 0x200000:
        raise SystemExit("Star Trek working copy is not 2 MB")
    if ORIG_ROM.exists() and ORIG_ROM.read_bytes() != original:
        raise SystemExit("working copy no longer matches the original Star Trek ROM")

    blob, symbols = assemble()
    boot_len = symbols["boot_end"] - SHIM_BASE
    first = blob[:boot_len]
    second_off = PAD_BASE - SHIM_BASE
    second = blob[second_off : symbols["shim_end"] - SHIM_BASE]
    if SHIM_BASE + len(first) > SHIM_HOLE_END:
        raise SystemExit(f"boot shim overflow: {len(first)} bytes")
    if PAD_BASE + len(second) > PAD_HOLE_END:
        raise SystemExit(f"pad shim overflow: {len(second)} bytes")

    rom = bytearray(original)
    if rom[SHIM_BASE:SHIM_HOLE_END] != b"\x00" * (SHIM_HOLE_END - SHIM_BASE):
        raise SystemExit("boot hole is no longer empty")
    if rom[PAD_BASE:PAD_HOLE_END] != b"\x00" * (PAD_HOLE_END - PAD_BASE):
        raise SystemExit("pad hole is no longer empty")

    rom[SHIM_BASE : SHIM_BASE + len(first)] = first
    rom[PAD_BASE : PAD_BASE + len(second)] = second

    expect(rom, 4, b"\x00\x00\x2B\x66")
    rom[4:8] = struct.pack(">I", SHIM_BASE)

    pad_read = symbols["pad_read"]
    for site in PAD_JSR_SITES:
        expect(rom, site, b"\x4E\xB9\x00\x01\x00\x1E")
        rom[site + 2 : site + 6] = struct.pack(">I", pad_read)

    expect(rom, PAD_READER_ENTRY, PAD_READER_ENTRY_BYTES)
    rom[PAD_READER_ENTRY : PAD_READER_ENTRY + 6] = b"\x4E\xF9" + struct.pack(">I", pad_read)

    patch_sram(rom)

    if SRC_ROM.read_bytes() != original:
        raise SystemExit("working copy changed during the build")

    OUT_68K.write_bytes(rom)
    OUT_FLASH.write_bytes(word_swap(bytes(rom)))

    print(f"boot hole {SHIM_BASE:06X} len {len(first)}")
    print(f"pad hole  {PAD_BASE:06X} len {len(second)} pad_read {pad_read:06X}")
    print(f"68k  {OUT_68K.name} sha1 {sha1(bytes(rom))}")
    print(f"flash {OUT_FLASH.name} sha1 {sha1(OUT_FLASH.read_bytes())}")
    print(f"source sha1 {sha1(original)}")


if __name__ == "__main__":
    main()
