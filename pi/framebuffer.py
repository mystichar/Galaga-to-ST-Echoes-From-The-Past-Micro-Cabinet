"""RGB565 framebuffer output for the cabinet SPI panel."""

from __future__ import annotations

import mmap
import os
from pathlib import Path

from PIL import Image


def _sysfs_int(path: Path, default: int) -> int:
    try:
        return int(path.read_text().strip().split(",")[0])
    except (OSError, ValueError):
        return default


class Framebuffer:
    def __init__(self, device: str, width: int, height: int) -> None:
        self.device = device
        self.fd = os.open(device, os.O_RDWR)
        name = Path("/sys/class/graphics") / Path(device).name
        self.width = _sysfs_int(name / "virtual_size", width)
        # virtual_size is "width,height"
        try:
            text = (name / "virtual_size").read_text().strip()
            self.width, self.height = (int(part) for part in text.split(","))
        except (OSError, ValueError):
            self.width = width
            self.height = height
        self.bpp = _sysfs_int(name / "bits_per_pixel", 16)
        if self.bpp != 16:
            os.close(self.fd)
            raise RuntimeError(f"{device} is {self.bpp} bpp, expected RGB565")
        self.stride = self.width * 2
        self.map = mmap.mmap(self.fd, self.stride * self.height)

    def close(self) -> None:
        self.map.close()
        os.close(self.fd)

    def blit(self, image: Image.Image, x: int = 0, y: int = 0) -> None:
        rgb = image.convert("RGB")
        if rgb.size != (self.width, self.height) and (x, y) == (0, 0) and rgb.size != (self.width, self.height):
            pass
        pixels = rgb.load()
        for row in range(rgb.size[1]):
            dest_y = y + row
            if dest_y < 0 or dest_y >= self.height:
                continue
            offset = dest_y * self.stride + x * 2
            line = bytearray(rgb.size[0] * 2)
            for col in range(rgb.size[0]):
                red, green, blue = pixels[col, row]
                value = ((red & 0xF8) << 8) | ((green & 0xFC) << 3) | (blue >> 3)
                line[col * 2] = value & 0xFF
                line[col * 2 + 1] = value >> 8
            self.map[offset : offset + len(line)] = line


def rgb565_preview(image: Image.Image) -> Image.Image:
    """Return the image after the same RGB565 truncation the panel receives."""
    src = image.convert("RGB")
    out = Image.new("RGB", src.size)
    src_px = src.load()
    out_px = out.load()
    for y in range(src.size[1]):
        for x in range(src.size[0]):
            red, green, blue = src_px[x, y]
            out_px[x, y] = (red & 0xF8, green & 0xFC, blue & 0xF8)
    return out
