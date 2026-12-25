#!/bin/sh
set -eu
cd "$(dirname "$0")"
rom=../port/star_trek_pi.md
test -s "$rom" || { echo "Missing $rom" >&2; exit 1; }
test -f ../../bezel_test/install-mouse.sh
id louis
sudo apt-get -o DPkg::Lock::Timeout=180 install -y --no-install-recommends retroarch libretro-genesisplusgx
test -r /usr/lib/aarch64-linux-gnu/libretro/genesis_plus_gx_libretro.so
dest=/opt/echoes
sudo install -d -m755 "$dest/pi" "$dest/port"
sudo install -m755 run.sh "$dest/pi/run.sh"
sudo install -m644 retroarch.cfg "$dest/pi/retroarch.cfg"
sudo install -m640 -g louis "$rom" "$dest/port/"
sudo install -D -m644 echoes.desktop /usr/local/share/applications/echoes.desktop
sudo -u louis mkdir -p /home/louis/Desktop
sudo install -m755 -o louis -g louis echoes.desktop /home/louis/Desktop/Echoes.desktop
sh ../../bezel_test/install-mouse.sh
sudo -u louis test -r "$dest/port/star_trek_pi.md"
sudo -u louis test -r /run/joystick-mouse/game
grep -F 'GPIO Cabinet Keys' /proc/bus/input/devices
echo "Ready. Open Star Trek Echoes from Louis's desktop."
