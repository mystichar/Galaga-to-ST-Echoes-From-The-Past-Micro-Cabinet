"""Build the 320x480 cabinet frame used on the SPI panel."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
BEZEL = ROOT / "Pannel-Assets" / "Emulator-Echoes-Panels" / "bezel.png"
# Measured from the 960x912 bezel scan.
SCREEN_HOLE = (246, 144, 468, 624)


def build_overlay(width: int = 320, height: int = 480) -> tuple[Image.Image, tuple[int, int, int, int]]:
    canvas = Image.new("RGB", (width, height), (0, 0, 0))
    game_w, game_h = 256, 224

    if BEZEL.is_file():
        bezel = Image.open(BEZEL).convert("RGB")
        # Scale until the bezel hole is as wide as the panel, then crop to the panel.
        scale = width / SCREEN_HOLE[2]
        fitted = bezel.resize(
            (int(round(bezel.size[0] * scale)), int(round(bezel.size[1] * scale))),
            Image.Resampling.LANCZOS,
        )
        hole_x = int(round(SCREEN_HOLE[0] * scale))
        hole_y = int(round(SCREEN_HOLE[1] * scale))
        hole_w = int(round(SCREEN_HOLE[2] * scale))
        hole_h = int(round(SCREEN_HOLE[3] * scale))
        crop_x = max(0, hole_x + (hole_w - width) // 2)
        crop_y = max(0, hole_y + (hole_h - height) // 2)
        crop = fitted.crop((crop_x, crop_y, crop_x + width, crop_y + height))
        canvas.paste(crop, (0, 0))
        hole_x = hole_x - crop_x
        hole_y = hole_y - crop_y
    else:
        hole_x, hole_y, hole_w, hole_h = 0, 0, width, height

    game_x = hole_x + max(0, (hole_w - game_w) // 2)
    game_y = hole_y + max(0, (hole_h - game_h) // 2)
    if game_x + game_w > width:
        game_x = max(0, (width - game_w) // 2)
    if game_y + game_h > height:
        game_y = max(0, (height - game_h) // 2)
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((game_x, game_y, game_x + game_w - 1, game_y + game_h - 1), fill=(0, 0, 0))
    return canvas, (game_x, game_y, game_w, game_h)


def draw_status(frame: Image.Image, text: str) -> Image.Image:
    image = frame.copy()
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, image.size[1] - 18, image.size[0], image.size[1]), fill=(0, 0, 0))
    draw.text((6, image.size[1] - 16), text, fill=(255, 196, 64))
    return image
