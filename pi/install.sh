#!/bin/sh
# Install the Star Trek cabinet runtime on Raspberry Pi OS 64-bit.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT"

sudo apt-get update
sudo apt-get install -y \
  python3-pil \
  python3-lgpio \
  retroarch \
  libretro-genesis-plus-gx \
  alsa-utils

if ! command -v vasmm68k_mot >/dev/null 2>&1 && [ ! -x "$ROOT/tools/vasm/vasmm68k_mot" ]; then
  echo "vasmm68k_mot is required to rebuild the Pi ROM."
  echo "Install vasm, or copy a previously built port/star_trek_pi.md onto this Pi."
fi

python3 "$ROOT/port/build_pi_rom.py"

sudo usermod -aG input,gpio "$(id -un)" || true
echo "Log out and back in so GPIO and /dev/uinput permissions apply."
echo "Then run: $ROOT/pi/run.sh"
