# Galaga-to-ST-Echoes-From-The-Past-Micro-Cabinet

A conversion of the My Arcade Galaga Cabinet to a ST-TNG Echoes From the Past emulator.

## Play the original firmware

The cabinet dumps run in MAME 0.289 as the RedKid machines `mygalag`, `mygalaga`, and `mygalagb`. Double-click:

- `Play-Galaga-Micro-Player.bat` — your DGUNL-4195 cabinet dump, including Galaga and Galaxian
- `Play-Galaga-Pocket-Player.bat` — Pocket Player Pro dump from `Source Flash/mygalag.zip`
- `Play-Galaga-Pixel-Pocket.bat` — Pixel Pocket Pro dump from `Source Flash/mygalag.zip`
- `Play-Galaga.bat` — menu for the machines above, plus an unrotated Genesis view

If `emulator\mame\mame.exe` is missing, the launcher downloads the official MAME 0.289 Windows build, checks its SHA-256, and packages the local dumps.

### Controls

| Cabinet control | Key | MAME name |
|---|---|---|
| Joystick | Arrow keys | P1 Up/Down/Left/Right |
| Action / Fire | Left Ctrl | Coin Button 1 |
| Add credit | Left Alt | Coin Button 2 |
| 1 Player | 1 | 1 Player Start |
| 2 Players | 2 | 2 Players Start |
| MAME menu | Tab | |
| Quit | Esc | |

This machine has no MAME coin slot, so the usual `5` key does nothing. Add credit with Left Alt, then start with `1` or `2`. A 2-player game needs two credits. The cabinet HOME button is not mapped in the current MAME driver.

MAME marks this hardware as not working, so it shows a red warning at startup. Press any key to continue.

### What works

The original firmware boots, shows the My Arcade splash, banks the embedded Galaga ROM, and reaches gameplay. MAME still flags these machines `MACHINE_NOT_WORKING` because the RedKid LCD path, some extended registers, and audio clocks are incomplete. Expect occasional garbled frames, a 270° presentation rotation, and unverified sound.

Firmware reverse-engineering notes are in [notes/galaga-micro-player-pro-re.md](notes/galaga-micro-player-pro-re.md).
