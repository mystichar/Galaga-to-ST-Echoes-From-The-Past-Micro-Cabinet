#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT/pi"
if [ "${1:-}" = --preview ]; then
    exec python3 cabinet.py "$@"
fi
: "${WAYLAND_DISPLAY:?Launch from the Raspberry Pi desktop}"
core=/usr/lib/aarch64-linux-gnu/libretro/genesis_plus_gx_libretro.so
rom="$ROOT/port/star_trek_pi.md"
for f in "$core" "$rom" /run/joystick-mouse/game; do
    if [ ! -r "$f" ]; then echo "Missing $f. Run the cabinet installer." >&2; exit 1; fi
done
# The desktop capture service owns the SPI framebuffer. RetroArch only
# produces a fullscreen Wayland surface and takes the cabinet input lock.
export SDL_VIDEODRIVER=wayland
exec flock -n -F /run/joystick-mouse/game /usr/bin/retroarch -f \
    -L "$core" -c "$ROOT/pi/retroarch.cfg" "$rom"
