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
PAUSE_S = PORT / "pause_load.s"
PAUSE_BIN = PORT / "pause_load.bin"
PAUSE_LST = PORT / "pause_load.lst"
PAUSE_DIR = ROOT / "Echoes-Pause"
PAUSE_BLOB = 0x1883F6
PAUSE_BLOB_END = 0x189755
PAUSE_TILE_LEA = 0x01054C
PAUSE_MAP_LEA = 0x0105CC
PAUSE_PAL_LEA = 0x010668
PAUSE_FONT_SCRATCH = 0x01058E
PAUSE_SAVE_TILES = 0x010496
PAUSE_SAVE_PALETTE = 0x0104F0
PAUSE_RESTORE_TILES = 0x01077E
PAUSE_RESTORE_FONT = 0x01079C
PAUSE_RESTORE_PALETTE = 0x01080A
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


def assemble(source: Path, binary: Path, listing: Path) -> tuple[bytes, dict[str, int]]:
    subprocess.run(
        [str(VASM), "-Fbin", "-o", str(binary), "-L", str(listing), str(source)],
        check=True,
        cwd=str(PORT),
    )
    blob = binary.read_bytes()
    symbols: dict[str, int] = {}
    for line in listing.read_text(errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].startswith("A:"):
            symbols[parts[0]] = int(parts[1][2:], 16)
    return blob, symbols


def lzss_compress(data: bytes, window: int = 4096, max_match: int = 18) -> bytes:
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        flags_pos = len(out)
        out.append(0)
        flags = 0
        for bit in range(8):
            if i >= n:
                break
            best_len = 0
            best_off = 0
            start = max(0, i - window)
            max_len = min(max_match, n - i)
            if max_len >= 3:
                for j in range(i - 1, start - 1, -1):
                    length = 0
                    span = i - j
                    while length < max_len and data[j + (length % span)] == data[i + length]:
                        length += 1
                    if length > best_len:
                        best_len = length
                        best_off = span
                        if best_len == max_len:
                            break
            if best_len >= 3:
                out.append(((best_off - 1) >> 4) & 0xFF)
                out.append((((best_off - 1) & 0x0F) << 4) | (best_len - 3))
                i += best_len
            else:
                flags |= 1 << bit
                out.append(data[i])
                i += 1
        out[flags_pos] = flags
    return bytes(out)


def prepare_pause_assets() -> None:
    tiles = (PAUSE_DIR / "tiles.4bpp").read_bytes()
    tilemap = (PAUSE_DIR / "map.u16be").read_bytes()
    palette = bytearray((PAUSE_DIR / "palette.cram").read_bytes())
    if len(tiles) != 10912 or len(tilemap) != 1620 or len(palette) != 32:
        raise SystemExit("Echoes-Pause assets are not the expected size")
    # Palette index 4 is unused by the art and becomes the opaque black underlay.
    palette[8:10] = b"\x00\x00"
    (PORT / "pause_tiles.lz").write_bytes(lzss_compress(tiles))
    (PORT / "pause_map.lz").write_bytes(lzss_compress(tilemap))
    (PORT / "pause_palette.bin").write_bytes(palette)


def patch_pause_screen(rom: bytearray) -> dict[str, int]:
    prepare_pause_assets()
    blob, symbols = assemble(PAUSE_S, PAUSE_BIN, PAUSE_LST)
    end = PAUSE_BLOB + len(blob)
    if end > PAUSE_BLOB_END:
        raise SystemExit(f"pause blob overflow: {len(blob)} bytes")
    rom[PAUSE_BLOB:end] = blob

    def patch_jsr(site: int, expected: bytes, target: int) -> None:
        expect(rom, site, expected)
        rom[site : site + 6] = b"\x4E\xB9" + struct.pack(">I", target)
        rom[site + 6 : site + len(expected)] = b"\x4E\x71" * ((len(expected) - 6) // 2)

    patch_jsr(PAUSE_TILE_LEA, bytes.fromhex("41F9001883F6"), symbols["load_pause_tiles"])
    # The original tile upload runs through the jsr at 0x01057C. Leave the
    # font upload at 0x010582 intact by only replacing the tile lea itself
    # after the new loader performs the upload and returns.
    rom[PAUSE_TILE_LEA + 6 : 0x010582] = b"\x4E\x71" * ((0x010582 - (PAUSE_TILE_LEA + 6)) // 2)

    patch_jsr(PAUSE_MAP_LEA, bytes.fromhex("41F9001894B0"), symbols["load_pause_map"])
    rom[PAUSE_MAP_LEA + 6 : 0x010614] = b"\x4E\x71" * ((0x010614 - (PAUSE_MAP_LEA + 6)) // 2)

    patch_jsr(PAUSE_PAL_LEA, bytes.fromhex("41F9000338A0"), symbols["load_pause_palette"])
    rom[PAUSE_PAL_LEA + 6 : 0x010678] = b"\x4E\x71" * ((0x010678 - (PAUSE_PAL_LEA + 6)) // 2)

    # Save and restore VRAM $7000-$9ABF, and move the pause scratch window
    # to $FF1370+$3A00 so the larger tile upload can be undone.
    expect(rom, PAUSE_SAVE_TILES, bytes.fromhex("3E3C0F4F"))
    rom[PAUSE_SAVE_TILES : PAUSE_SAVE_TILES + 4] = bytes.fromhex("3E3C155F")
    expect(rom, PAUSE_SAVE_PALETTE, bytes.fromhex("D2FC2D60"))
    rom[PAUSE_SAVE_PALETTE : PAUSE_SAVE_PALETTE + 4] = bytes.fromhex("D2FC3980")
    expect(rom, PAUSE_FONT_SCRATCH, bytes.fromhex("D2FC2DE0"))
    rom[PAUSE_FONT_SCRATCH : PAUSE_FONT_SCRATCH + 4] = bytes.fromhex("D2FC3A00")
    expect(rom, PAUSE_RESTORE_TILES, bytes.fromhex("303C0F50"))
    rom[PAUSE_RESTORE_TILES : PAUSE_RESTORE_TILES + 4] = bytes.fromhex("303C1560")
    expect(rom, PAUSE_RESTORE_FONT, bytes.fromhex("D0FC25A0"))
    rom[PAUSE_RESTORE_FONT : PAUSE_RESTORE_FONT + 4] = bytes.fromhex("D0FC31C0")
    expect(rom, PAUSE_RESTORE_PALETTE, bytes.fromhex("D0FC2D60"))
    rom[PAUSE_RESTORE_PALETTE : PAUSE_RESTORE_PALETTE + 4] = bytes.fromhex("D0FC3980")
    return symbols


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
    flash_save = "--flash-save" in __import__("sys").argv
    if not SRC_ROM.exists():
        raise SystemExit(f"missing {SRC_ROM}")
    original = SRC_ROM.read_bytes()
    if len(original) != 0x200000:
        raise SystemExit("Star Trek working copy is not 2 MB")
    if ORIG_ROM.exists() and ORIG_ROM.read_bytes() != original:
        raise SystemExit("working copy no longer matches the original Star Trek ROM")

    blob, symbols = assemble(SHIM_S, SHIM_BIN, SHIM_LST)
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
    pause_symbols = patch_pause_screen(rom)

    if SRC_ROM.read_bytes() != original:
        raise SystemExit("working copy changed during the build")

    OUT_68K.write_bytes(rom)
    OUT_FLASH.write_bytes(word_swap(bytes(rom)))

    if flash_save:
        from flash_save_build import build_flash_image

        flash_rom, info = build_flash_image(bytes(rom))
        flash_68k = PORT / "star_trek_mpp_flashsave.68k.bin"
        flash_bin = PORT / "star_trek_mpp_flashsave.bin"
        flash_68k.write_bytes(flash_rom)
        flash_bin.write_bytes(word_swap(flash_rom))
        print(
            "flash-save "
            f"persistent {info['persistent']} saved {info['saved']} "
            f"code {info['code_dest']:06X} driver {info['flash_base']:06X}"
        )
        print(f"68k  {flash_68k.name} sha1 {sha1(flash_rom)}")
        print(f"flash {flash_bin.name} sha1 {sha1(flash_bin.read_bytes())}")

    print(f"boot hole {SHIM_BASE:06X} len {len(first)}")
    print(f"pad hole  {PAD_BASE:06X} len {len(second)} pad_read {pad_read:06X}")
    print(
        "pause art "
        f"{PAUSE_BLOB:06X} tiles {pause_symbols['load_pause_tiles']:06X} "
        f"map {pause_symbols['load_pause_map']:06X} "
        f"palette {pause_symbols['load_pause_palette']:06X}"
    )
    print(f"68k  {OUT_68K.name} sha1 {sha1(bytes(rom))}")
    print(f"flash {OUT_FLASH.name} sha1 {sha1(OUT_FLASH.read_bytes())}")
    print(f"source sha1 {sha1(original)}")


if __name__ == "__main__":
    main()
