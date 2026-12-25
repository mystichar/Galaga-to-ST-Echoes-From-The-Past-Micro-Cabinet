#!/usr/bin/env python3
"""Star Trek cabinet runtime for the Raspberry Pi 4 and SPI panel."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

from framebuffer import Framebuffer
from gpio_pad import GpioPad
from overlay import build_overlay, draw_status
from uinput_keys import VirtualKeyboard

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "config.json"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def find_core() -> Path | None:
    names = [
        Path("/usr/lib/aarch64-linux-gnu/libretro/genesis_plus_gx_libretro.so"),
        Path("/usr/lib/libretro/genesis_plus_gx_libretro.so"),
        Path.home() / ".config/retroarch/cores/genesis_plus_gx_libretro.so",
    ]
    for path in names:
        if path.is_file():
            return path
    return None


def find_retroarch() -> str | None:
    return shutil.which("retroarch")


def write_runtime_config(cfg: dict, viewport: tuple[int, int, int, int], fb_width: int, fb_height: int) -> Path:
    game_x, game_y, game_w, game_h = viewport
    text = (HERE / "retroarch.cfg").read_text(encoding="utf-8")
    rotation = 0
    if fb_width == cfg["height"] and fb_height == cfg["width"]:
        rotation = 1
    text += (
        f'\nvideo_fbdev = "{cfg["framebuffer"]}"\n'
        f"video_rotation = \"{rotation}\"\n"
        f"custom_viewport_x = \"{game_x}\"\n"
        f"custom_viewport_y = \"{game_y}\"\n"
        f"custom_viewport_width = \"{game_w}\"\n"
        f"custom_viewport_height = \"{game_h}\"\n"
    )
    path = HERE / "retroarch.runtime.cfg"
    path.write_text(text, encoding="utf-8")
    return path


def preview(path: Path, cfg: dict) -> None:
    frame, viewport = build_overlay(cfg["width"], cfg["height"])
    title = ROOT / "emulator" / "mame-new" / "pi-rom" / "genesis" / "0002.png"
    if title.is_file():
        sample = Image.open(title).convert("RGB").resize((viewport[2], viewport[3]), Image.Resampling.NEAREST)
    else:
        sample = Image.new("RGB", (viewport[2], viewport[3]), (0, 0, 40))
    frame.paste(sample, (viewport[0], viewport[1]))
    frame = draw_status(frame, "ST-TNG-ECHO preview")
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.save(path)
    print(f"viewport {viewport}")
    print(f"wrote {path}")


def run(cfg: dict) -> int:
    rom = ROOT / cfg["rom"]
    if not rom.is_file():
        raise SystemExit(f"Pi ROM missing: {rom}. Build it with: python3 port/build_pi_rom.py")
    retroarch = find_retroarch()
    core = find_core()
    if not retroarch or core is None:
        raise SystemExit("RetroArch and the Genesis Plus GX core are required. Run pi/install.sh.")

    overlay, viewport = build_overlay(cfg["width"], cfg["height"])
    fb = Framebuffer(cfg["framebuffer"], cfg["width"], cfg["height"])
    try:
        splash = overlay
        if (fb.width, fb.height) != overlay.size:
            splash = overlay.rotate(90, expand=True)
        fb.blit(splash)
    finally:
        fb.close()

    runtime_cfg = write_runtime_config(cfg, viewport, fb.width, fb.height)
    pad = GpioPad(cfg["gpio"], cfg["debounce_ms"])
    keys = VirtualKeyboard()
    command = [
        retroarch,
        "-L",
        str(core),
        "-c",
        str(runtime_cfg),
        str(rom),
    ]
    print("Starting", " ".join(command))
    process = subprocess.Popen(command)
    home_since = None
    try:
        while process.poll() is None:
            pressed = pad.poll()
            for name, key in cfg["keys"].items():
                keys.set_key(key, pressed.get(name, False))
            if pressed.get("home"):
                if home_since is None:
                    home_since = time.monotonic()
                elif (time.monotonic() - home_since) * 1000 >= cfg["home_quit_ms"]:
                    process.send_signal(signal.SIGTERM)
                    break
            else:
                home_since = None
            time.sleep(0.004)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
        keys.close()
        pad.close()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Star Trek on the Raspberry Pi cabinet.")
    parser.add_argument("--preview", type=Path, help="Write a 320x480 panel preview and exit")
    args = parser.parse_args()
    cfg = load_config()
    if args.preview:
        preview(args.preview, cfg)
        return 0
    if os.name != "posix":
        raise SystemExit("The cabinet runtime runs on the Raspberry Pi. Use --preview on this computer.")
    return run(cfg)


if __name__ == "__main__":
    sys.exit(main())
