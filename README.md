# Galaga-to-ST-Echoes-From-The-Past-Micro-Cabinet

A conversion of the My Arcade Galaga Cabinet to a ST-TNG Echoes From the Past emulator.

## Play the original firmware

The cabinet dumps run in MAME 0.289 as the RedKid machines `mygalag`, `mygalaga`, and `mygalagb`. Double-click:

- `Play-Galaga-Micro-Player.bat` — your DGUNL-4195 cabinet dump, including Galaga and Galaxian
- `Play-Galaga-Pocket-Player.bat` — Pocket Player Pro dump from `Source Flash/mygalag.zip`
- `Play-Galaga-Pixel-Pocket.bat` — Pixel Pocket Pro dump from `Source Flash/mygalag.zip`
- `Play-Galaga.bat` — menu for the machines above, plus an unrotated Genesis view

Play uses a local Firecore MAME build with the extended menu renderer, so the Galaga/Galaxian select screen is readable. Official 0.289 cannot draw that menu. The source files and hashes for that build are in [patches/mame](patches/mame/README.md). Build and install it with:

```text
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\build_firecore_mame.ps1
```

That script needs MSYS2 UCRT64. It writes `emulator\mame\mame.exe`. If an official 0.289 binary is already present, it is kept as `emulator\mame\mame0289.exe`. `tools\setup_emulator.ps1` packages the local dumps and does not replace the Firecore play binary.

The default window uses the panel scans in `Pannel-Assets/`: the Galaga bezel around the game screen, the controls matte underneath, and the credit panel below that. The red joystick follows the arrow keys, the yellow FIRE button sinks while Left Ctrl is held, and the small white HOME / 1P / 2P buttons press with Home or H, `1`, and `2`. You can also click or drag those controls. Pass `-Bare` to `tools\run_galaga_emulator.ps1` for a plain MAME window.

### Controls

| Cabinet control | Key | MAME name |
|---|---|---|
| Joystick | Arrow keys | P1 Up/Down/Left/Right |
| Action / Fire | Left Ctrl | Coin Button 1 |
| Add credit | Left Alt | Coin Button 2 |
| 1 Player | 1 | 1 Player Start |
| 2 Players | 2 | 2 Players Start |
| HOME | Home or H | Visual only |
| MAME menu | Tab | |
| Quit | Esc | |

This machine has no MAME coin slot, so the usual `5` key does nothing. Add credit with Left Alt, then start with `1` or `2`. A 2-player game needs two credits. The cabinet HOME button is not mapped in the current MAME driver, so it lights up on the panel without changing the firmware.

MAME marks this hardware as not working, so it shows a red warning at startup. The cabinet view dismisses that warning automatically; in a bare MAME window, press any key to continue.

### What works

The original firmware boots, shows the My Arcade splash, draws the Galaga/Galaxian menu, banks the selected game, and reaches gameplay. Confirm the highlighted game with FIRE. MAME still flags these machines `MACHINE_NOT_WORKING` because the RedKid LCD path, some extended registers, and audio clocks are incomplete. A short garbled transition can still appear while a game is banking in. Expect a 270° presentation rotation and unverified sound.

Firmware reverse-engineering notes are in [notes/galaga-micro-player-pro-re.md](notes/galaga-micro-player-pro-re.md).

## Play the Star Trek port

Double-click `Play-Star-Trek-Micro-Player.bat`. It uses the Echoes panel art in `Pannel-Assets/Emulator-Echoes-Panels/`, and it boots the same flash image that goes on the cabinet: `port/star_trek_mpp.bin` on the Firecore `mygalag` build in `emulator\mame\mame.exe`. That is the same emulator Galaga uses. The landscape game is letterboxed in the vertical cabinet screen.

| Cabinet control | Key | Star Trek |
|---|---|---|
| Joystick / D-pad | Arrow keys | D-pad |
| Fire | Left Ctrl | A |
| 1 Player | 1 | B |
| 2 Players | 2 | C |
| Credit | Left Alt | Start |
| HOME | Home or H | Unused |
| Quit | Esc | |

The first screen is the pad diagnostic. Press Fire, 1, 2, or Credit to continue into the game. Only the cabinet controls are active. Pass `-Bare` to `tools\run_star_trek_emulator.ps1` for a plain MAME window, or `-Rotate` to use the same 270° presentation as Galaga. Port notes are in [notes/star-trek-port.md](notes/star-trek-port.md).

## Raspberry Pi cabinet

The retrofitted cabinet uses a Raspberry Pi 4, the 320×480 SPI panel, and the original controls on GPIO. That build is in [pi/README.md](pi/README.md). It runs `port/star_trek_pi.md`, a Genesis ROM with the cabinet pause screen, because the Pi replaces the RedKid board. On the Pi:

```text
sh pi/install.sh
sh pi/run.sh
```
