# Raspberry Pi cabinet

This is the Star Trek cabinet build for the retrofitted Galaga Micro Player Pro:

- Raspberry Pi 4 Model B, Raspberry Pi OS Full 64-bit
- 3.5 inch SPI panel, 480×320 native, portrait 320×480, `/dev/fb0`
- Original stick and buttons on the GPIO map in `config.json`

The Pi replaces the original RedKid board, so this build does **not** run the flash image `port/star_trek_mpp.bin`. That image boots a RedKid shim. The Pi ROM is `port/star_trek_pi.md`: the Genesis game plus the cabinet pause screen, with the original reset, pad, and SRAM paths.

## Controls

| Cabinet | BCM GPIO | Star Trek |
|---|---:|---|
| Up / Down / Left / Right | 5 / 6 / 12 / 13 | D-pad |
| A | 19 | A |
| B | 16 | B |
| C | 26 | C |
| Coin/Start | 20 | Start |
| Home | 21 | Hold about 1 second to quit |

Buttons are active-low with the Pi internal pull-ups. Common returns go to ground.

## Install on this Pi

Run `sh pi/install.sh` from the repository root as the existing administrator.
This setup expects the adjacent `../bezel_test` folder, the installed Labwc SPI
desktop, the local louis account and the prebuilt `port/star_trek_pi.md` ROM.
The installer installs RetroArch and Genesis Plus GX, copies the game to
`/opt/echoes`, creates a desktop and Games menu entry, and updates the
joystick-mouse service. Rerun it after changing the ROM, launcher or controls.

## Play

Open **Star Trek Echoes** on Louis's desktop or run
`/opt/echoes/pi/run.sh` in a terminal in that Wayland session.
Release the buttons after launching. Hold Home for 1.2 seconds to quit.
The joystick service switches from pointer to keyboard while RetroArch holds
the game lock. Exiting releases the lock automatically. On the desktop A is
left click, Start is right click and C is middle click.

The live controls are defined in `../bezel_test/joystick-mouse.c` relative
to the repository root. The service alone opens GPIO and uinput.
RetroArch uses the desktop audio output. Echoes runs fullscreen on Wayland with the stock
Genesis Plus GX core. The desktop capture service scales it into the
calibrated LCD viewport. For Galaga, the cabinet adapter intercepts RGB565 frames from Genesis Plus GX and sends them
directly to the ILI9486 framebuffer. A worker writes only changed rows
inside the calibrated 305×403 area at (15, 9). If a transfer runs long,
the newest available frame replaces any pending one. The desktop capture
process waits until the game releases the framebuffer lock.

To reinstall after changing the renderer, run `./install-renderer.sh`
from the adjacent `bezel_test` directory and sign out and back in to
restart desktop capture. Use `SPI_STATS=1 /opt/galaga/pi/run.sh` in a
desktop terminal for source frame rates and completed framebuffer writes.
Use `SPI_DESKTOP_ONLY=1 /opt/galaga/pi/run.sh` to bypass the Galaga adapter. The optional `python3 pi/cabinet.py --preview /tmp/panel.png`
shows only the original artwork layout.

## Save and restore a mission

On the bridge, open Computer with A and select Mission Log. Choose
Record Mission Log and confirm with A. Wait for SAVING to finish.
To restore after restarting, return to Computer → Mission Log, choose
Review Mission Log and confirm with A.

RetroArch checks for changed cartridge SRAM every five seconds and saves
on clean exit. This does not create automatic checkpoints. Hold Home to
exit before shutting down. Louis's save is at
`/home/louis/.config/retroarch/saves/Genesis Plus GX/star_trek_pi.srm`.
Back it up with the emulator closed.

## Galaga

After the Echoes installation, run `sh pi/install-galaga.sh` from the
repository root to install Galaga from the local Micro Player cabinet dump.
The launcher skips the cabinet selection menu. Wait for the arcade startup
test (colored characters and a grid) to finish. Press Coin/Start for each credit.
Press B for one player or C for two players after adding two credits.
Move left and right and fire with A. Tap Home for Start (1P), or hold
Home for 1.2 seconds to quit. The launcher needs the current joystick
service from the adjacent bezel_test directory.
