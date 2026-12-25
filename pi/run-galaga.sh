#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT/pi"
: "${WAYLAND_DISPLAY:?Launch from the Raspberry Pi desktop}"
core=/usr/lib/aarch64-linux-gnu/libretro/genesis_plus_gx_libretro.so
rom="$ROOT/port/galaga.md"
for f in "$core" "$rom" /run/joystick-mouse/game; do
    if [ ! -r "$f" ]; then echo "Missing $f. Run the cabinet installer." >&2; exit 1; fi
done
export SDL_VIDEODRIVER=wayland
adapter=/usr/local/lib/bezel-lcd/spi-game.py
if [ -x "$adapter" ]; then
    set -- "$adapter" 1 "$core"
else
    set -- /usr/bin/retroarch -L "$core"
fi
# The service detects this lock. Even a crash releases it.
exec flock -n -F /run/joystick-mouse/galaga flock -n -F /run/joystick-mouse/game "$@" -f \
    -c "$ROOT/pi/galaga.cfg" "$rom"
