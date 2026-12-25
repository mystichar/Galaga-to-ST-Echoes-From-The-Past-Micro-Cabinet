#!/usr/bin/env python3
"""Star Trek cabinet runtime for the Raspberry Pi 4 and SPI panel."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image

from overlay import build_overlay, draw_status

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "config.json"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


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
    return subprocess.call(["sh", str(HERE / "run.sh")])


if __name__ == "__main__":
    sys.exit(main())
