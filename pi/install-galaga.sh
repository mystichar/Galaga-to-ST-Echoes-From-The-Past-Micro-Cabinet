#!/bin/sh
set -eu
cd "$(dirname "$0")"
test -x /usr/bin/retroarch
test -r /usr/lib/aarch64-linux-gnu/libretro/genesis_plus_gx_libretro.so
sudo -u louis test -r /run/joystick-mouse/game
rom=$(mktemp)
trap 'rm -f "$rom"' EXIT
python3 extract-galaga.py "$rom"
sudo install -D -m640 -g louis "$rom" /opt/galaga/port/galaga.md
sudo install -D -m755 run-galaga.sh /opt/galaga/pi/run.sh
sudo install -m644 galaga.cfg /opt/galaga/pi/
sudo install -D -m644 galaga.desktop /usr/local/share/applications/galaga.desktop
sudo -u louis mkdir -p /home/louis/Desktop
sudo -u louis install -m755 galaga.desktop /home/louis/Desktop/Galaga.desktop
