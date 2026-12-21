#!/usr/bin/env python3
"""Export Star Trek pause-screen controller art and the 12 label layouts."""

from __future__ import annotations

import csv
import struct
from pathlib import Path

from PIL import Image
from unicorn import UC_ARCH_M68K, UC_HOOK_CODE, UC_MODE_BIG_ENDIAN, Uc
from unicorn.m68k_const import (
    UC_CPU_M68K_M68000,
    UC_M68K_REG_A0,
    UC_M68K_REG_A1,
    UC_M68K_REG_A7,
    UC_M68K_REG_PC,
    UC_M68K_REG_SR,
)

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()
OUT_DIR = ROOT / "notes" / "star-trek-controller"

TILE_SRC = 0x1883F6
MAP_SRC = 0x1894B0
FONT_SRC = 0x103376
PAL_SRC = 0x0338A0
LABEL_PTRS = 0x075CBA
DECOMP_TILES = 0x00C02A
DECOMP_MAP = 0x00C3F4
RETURN_PC = 0x00FF9000

USED_LAYOUTS = [
    (0, "Bridge"),
    (1, "Communications"),
    (2, "Ready Room"),
    (3, "Sensors"),
    (4, "Computer"),
    (5, "Engineering"),
    (6, "Transporter"),
    (7, "Conn"),
    (9, "Tactical"),
    (10, "Away Team Beam Out"),
    (11, "Away Team"),
    (12, "Text Screens"),
]
SLOT_NAMES = [
    "D-pad Up",
    "Start",
    "D-pad Right",
    "C",
    "D-pad Left",
    "A",
    "D-pad Down",
    "B",
    "Mode / unused",
]
# Pause labels are drawn on a 32-tile-wide plane. Field N uses position-table
# entry 8-N. Offsets are relative to the nametable base in $FF136C.
FIELD_PLACEMENT = [
    (8, 0x0044, 2, 1, 13),
    (7, 0x0062, 17, 1, 13),
    (6, 0x00C4, 2, 3, 13),
    (5, 0x00E2, 17, 3, 13),
    (4, 0x04C4, 2, 19, 13),
    (3, 0x04E2, 17, 19, 13),
    (2, 0x0544, 2, 21, 13),
    (1, 0x0562, 17, 21, 13),
    (0, 0x05D4, 10, 23, 20),
]


def u16(off: int) -> int:
    return struct.unpack_from(">H", ROM, off)[0]


def u32(off: int) -> int:
    return struct.unpack_from(">I", ROM, off)[0]


def run_decompress(entry: int, src: int, dest: int, out_size: int) -> bytes:
    mu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    mu.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    mu.mem_map(0x000000, 0x200000)
    mu.mem_write(0x000000, ROM)
    mu.mem_map(0xFF0000, 0x10000)
    mu.mem_write(RETURN_PC, b"\x4E\x75")  # rts landing pad

    stack = 0xFF8000
    mu.reg_write(UC_M68K_REG_SR, 0x2700)
    mu.reg_write(UC_M68K_REG_A7, stack)
    mu.mem_write(stack, struct.pack(">I", RETURN_PC))
    mu.reg_write(UC_M68K_REG_A0, src)
    mu.reg_write(UC_M68K_REG_A1, dest)

    stop = {"hit": False}

    def on_code(_mu, address, _size, _user):
        if address == RETURN_PC:
            stop["hit"] = True
            _mu.emu_stop()

    mu.hook_add(UC_HOOK_CODE, on_code)
    mu.emu_start(entry, 0, timeout=5_000_000, count=20_000_000)
    if not stop["hit"]:
        raise RuntimeError(f"decompressor {entry:06X} did not return")
    return bytes(mu.mem_read(dest, out_size))


def genesis_rgb(word: int) -> tuple[int, int, int]:
    r = (word >> 1) & 7
    g = (word >> 5) & 7
    b = (word >> 9) & 7
    return (r * 36, g * 36, b * 36)


def load_palette() -> list[tuple[int, int, int]]:
    return [genesis_rgb(u16(PAL_SRC + i * 2)) for i in range(64)]


def decode_tile(tile: bytes) -> list[list[int]]:
    pixels = []
    for row in range(8):
        line = []
        for col in range(4):
            byte = tile[row * 4 + col]
            line.append(byte >> 4)
            line.append(byte & 0x0F)
        pixels.append(line)
    return pixels


def render_map(
    tiles: bytes,
    tilemap: bytes,
    palette: list[tuple[int, int, int]],
    base_tile: int,
    width: int = 30,
    height: int = 27,
) -> Image.Image:
    img = Image.new("RGB", (width * 8, height * 8))
    px = img.load()
    tile_count = len(tiles) // 32
    for row in range(height):
        for col in range(width):
            word = struct.unpack_from(">H", tilemap, (row * width + col) * 2)[0]
            index = word & 0x7FF
            hflip = bool(word & 0x0800)
            vflip = bool(word & 0x1000)
            pal = (word >> 13) & 3
            local = index - base_tile
            if 0 <= local < tile_count:
                tile_px = decode_tile(tiles[local * 32 : local * 32 + 32])
            else:
                tile_px = [[0] * 8 for _ in range(8)]
            for y in range(8):
                sy = 7 - y if vflip else y
                for x in range(8):
                    sx = 7 - x if hflip else x
                    px[col * 8 + x, row * 8 + y] = palette[pal * 16 + tile_px[sy][sx]]
    return img


def crop_controller(screen: Image.Image) -> Image.Image:
    # Pad body on the 30x27 pause map, with a small margin.
    return screen.crop((46, 30, 198, 140))


def cstring(off: int) -> str:
    end = ROM.find(b"\x00", off)
    return ROM[off:end].decode("ascii").replace("$", " ")


def layout_labels(index: int) -> list[str]:
    ptr = u32(LABEL_PTRS + index * 4)
    labels = []
    cur = ptr
    for _ in range(9):
        labels.append(cstring(cur))
        cur = ROM.find(b"\x00", cur) + 1
    return labels


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tile_size = u32(TILE_SRC)
    font_size = u32(FONT_SRC)
    map_size = u16(MAP_SRC)
    tiles = run_decompress(DECOMP_TILES, TILE_SRC, 0xFF2000, tile_size)
    font = run_decompress(DECOMP_TILES, FONT_SRC, 0xFF4000, font_size)
    tilemap = run_decompress(DECOMP_MAP, MAP_SRC, 0xFF6000, map_size)
    palette = load_palette()

    print(f"tiles {len(tiles)} bytes, {len(tiles)//32} tiles")
    print(f"font {len(font)} bytes, {len(font)//32} tiles")
    print(f"tilemap {len(tilemap)} bytes, {len(tilemap)//2} words")
    indices = [struct.unpack_from(">H", tilemap, i)[0] & 0x7FF for i in range(0, len(tilemap) - 1, 2)]
    print("tile index min/max", min(indices), max(indices))
    print("first map words", [f"{struct.unpack_from('>H', tilemap, i)[0]:04X}" for i in range(0, 20, 2)])

    # Main pause tiles are uploaded to VRAM $7000, so nametable index $380.
    screen = render_map(tiles, tilemap, palette, 0x380)
    screen_path = OUT_DIR / "pause_screen.png"
    screen.save(screen_path)
    controller = crop_controller(screen)
    controller_path = OUT_DIR / "controller.png"
    controller.save(controller_path)
    print(f"wrote {screen_path}")
    print(f"wrote {controller_path} {controller.size}")

    csv_path = OUT_DIR / "controller_layouts.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow([
            "layout_index",
            "screen",
            "field_id",
            "control",
            "text",
            "position_table_index",
            "vram_offset",
            "tile_x",
            "tile_y",
            "pixel_x",
            "pixel_y",
            "width_tiles",
        ])
        for index, name in USED_LAYOUTS:
            labels = layout_labels(index)
            for field_id, text in enumerate(labels):
                table_index, offset, tile_x, tile_y, width = FIELD_PLACEMENT[field_id]
                writer.writerow([
                    index,
                    name,
                    field_id,
                    SLOT_NAMES[field_id],
                    text,
                    table_index,
                    f"0x{offset:04X}",
                    tile_x,
                    tile_y,
                    tile_x * 8,
                    tile_y * 8,
                    width,
                ])
    print(f"wrote {csv_path}")


if __name__ == "__main__":
    main()
