# Galaga-to-ST-Echoes-From-The-Past-Micro-Cabinet

A conversion of the My Arcade Galaga Cabinet to a ST-TNG Echoes From the Past emulator.

## Play the original firmware

The cabinet dumps run in MAME 0.289 as the RedKid machines `mygalag`, `mygalaga`, and `mygalagb`. Double-click:

- `Play-Galaga-Micro-Player.bat` — your DGUNL-4195 cabinet dump, including Galaga and Galaxian
- `Play-Galaga-Pocket-Player.bat` — Pocket Player Pro dump from `Source Flash/mygalag.zip`
- `Play-Galaga-Pixel-Pocket.bat` — Pixel Pocket Pro dump from `Source Flash/mygalag.zip`
- `Play-Galaga.bat` — menu for the machines above, plus an unrotated Genesis view

If `emulator\mame\mame.exe` is missing, the launcher downloads the official MAME 0.289 Windows build, checks its SHA-256, and packages the local dumps.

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

The original firmware boots, shows the My Arcade splash, banks the embedded Galaga ROM, and reaches gameplay. MAME still flags these machines `MACHINE_NOT_WORKING` because the RedKid LCD path, some extended registers, and audio clocks are incomplete. Expect occasional garbled frames, a 270° presentation rotation, and unverified sound.

Firmware reverse-engineering notes are in [notes/galaga-micro-player-pro-re.md](notes/galaga-micro-player-pro-re.md).

## Play the Star Trek port

Double-click `Play-Star-Trek-Micro-Player.bat`. It uses the same Galaga panel scans and button UI as `Play-Galaga-Micro-Player.bat`, and it boots `port/star_trek_mpp.68k.bin` in MAME's Genesis driver. The landscape game is letterboxed in the vertical cabinet screen.

| Cabinet control | Key | Star Trek |
|---|---|---|
| Joystick | Arrow keys | D-pad |
| Fire | Left Ctrl | A |
| 1 Player | 1 | B |
| 2 Players | 2 | C |
| Credit | Left Alt | Start |
| HOME | Home or H | Unused |
| Quit | Esc | |

The first screen is the pad diagnostic. Press Credit or Fire to continue into the game. Pass `-Bare` to `tools\run_star_trek_emulator.ps1` for a plain MAME window. Port notes are in [notes/star-trek-port.md](notes/star-trek-port.md).
