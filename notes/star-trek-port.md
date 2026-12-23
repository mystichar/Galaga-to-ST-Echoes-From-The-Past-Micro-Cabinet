# Star Trek port for the 2 MB Galaga chip

First flashable image for the original S29AL016. The cabinet still needs a hardware test. This image can boot the RedKid shim and then enter Echoes from the Past. It cannot yet prove that the vertical LCD will show a usable landscape frame.

## Images

| File | Role | SHA-1 |
|---|---|---|
| `firmware/star_trek_echoes.md` | Unpatched Star Trek v1.1 working copy, 68000 byte order | `fe72aff307182dc6970048e88eaa5f03348781f5` |
| `port/star_trek_mpp.68k.bin` | Pause-screen image, 68000 byte order | `62b9964a61a632805a7bb8dbab8209f53d4ffd71` |
| `port/star_trek_mpp.bin` | Same pause image, word-swapped like the S29AL016 dump | `153e17059078e14c1c01a481f276f1befab8fbeb` |
| `port/backups/star_trek_mpp_pause_v1.68k.bin` | Backup of the pause image before flash-save work | `62b9964a61a632805a7bb8dbab8209f53d4ffd71` |
| `port/backups/star_trek_mpp_pause_v1.bin` | Word-swapped pause backup | `153e17059078e14c1c01a481f276f1befab8fbeb` |
| `port/star_trek_mpp_flashsave.68k.bin` | Flash-save variant, 68000 byte order | `14f3b9ac55db4b361b61994ca9d069a21f84a7b9` |
| `port/star_trek_mpp_flashsave.bin` | Flash-save variant, word-swapped for the programmer | `757c6036c07a7f5cddbaecdb22b2beda822c973f` |

Rebuild the pause image with:

```text
python port/build_port.py
```

Rebuild the flash-save variant with:

```text
python port/build_port.py --flash-save
```

The default build still writes `port/star_trek_mpp.bin`. Burn the word-swapped `.bin` file, not the `.68k.bin` file.

The original ROM under `ROM/` and the dumps under `My Dump/` are left unchanged. Burn `port/star_trek_mpp.bin`, not the `.68k.bin` file. The dump programmer byte order matches `My Dump/Flash_S29AL016D70TFI02@TSOP48.BIN`.

## Hole confirmation

The plan candidate `0x0F5E8A-0x0F61C2` is 824 zero bytes, and no 68000 absolute reference lands inside it. It is still not free. Asset table entry `0x0AE98A` points at `0x0F5DC2`, and `0x0F5DC2 + 0x400 = 0x0F61C2`. The zero run is the tail of that 1024-byte asset, so the shim does not touch it.

The next large zero runs were checked the same way. `0x0F4946-0x0F4BBE` and `0x0F56D4-0x0F5946` have no code references and no interior asset pointers. The long values that first looked like pointers into those ranges are instruction or graphics false positives. `0x0F4BBE` is the start of the following asset, so the boot hole stops there.

| Hole | Use | Size used |
|---|---|---|
| `0x0F4946-0x0F4BBE` | RedKid boot, LCD/audio bring-up, pad diagnostic | 582 / 632 |
| `0x0F56D4-0x0F5946` | Raw pad capture, replacement pad reader, hex font | 454 / 626 |

## Patch list

Reset vector at `0x000004` now points at the shim entry `0x0F4946`. H-int and V-int are unchanged.

The shim:

1. Sets supervisor mode and SP `$00FF0180`.
2. Writes the RedKid latch `$55`, `$AA`, `$0E`.
3. Writes `$B01008 = $FF07` and sets `$B00010` bit 6.
4. Writes TMSS `SEGA` when the version register asks for it.
5. Programs FM/PSG clocks `$B01054 = $2620` and `$B00018 = $77`.
6. Applies the Galaga game-launch LCD values from `0x004472` / `0x004240`, including `$B01000`, `$B01036 = 1`, and later the diagnostic VDP uses H40 `$8C81`. The diagnostic enables mode 5 before writing VDP autoincrement 2. Registers above 10 are ignored until mode 5 is on, and reset leaves autoincrement at 0, so the hex font upload would otherwise overwrite one address. Hex digits are written to plane A at `$C000`.
7. Leaves bank registers `$B01028` / `$B0102A` at the default 2 MB window.
8. Shows the pad diagnostic, then jumps to the original Star Trek reset `0x002B66`.

Star Trek pad reads of `0x01001E` are redirected to `pad_read` at `0x0F5740`. The patched `jsr` sites are `0x00027C`, `0x00366A`, `0x00369E`, `0x008312`, `0x010342`, `0x01034A`, `0x0103FA`, `0x08EA26`, `0x091E6A`, `0x092F48`, and `0x0932DE`. The original reader entry at `0x01001E` is a `jmp` to the same shim, because `bsr.w` callers at `0x00CFAE` and `0x010DBA` cannot reach the shim hole.

Star Trek SRAM is even-byte storage at `$200001-$203FFF`. The save/load routines only anchor at `$200003` and `$202001`, and they mirror the same bytes into both banks. Those `lea` sites now point at work RAM `$FF9C40`. The even-byte skips were removed so the buffer is packed. Both banks share that one buffer. `$FF9C40-$FFA79F` had no code-window references; `$FF9C20` and the table at `$FFA918` stay outside it. The game clears work RAM on boot, so the first load sees an empty save. Saves work until power-off.

## Pad diagnostic

After RedKid bring-up the screen shows four hex bytes, left to right:

1. `$A10003` with TH high
2. `$A10003` with TH low
3. `$A10005` with TH high
4. `$A10005` with TH low

The bytes are active-low raw port values. Press Fire, Credit, 1 Player, or 2 Players to continue into the game.

The cabinet emulator and the original Galaga firmware see the same pad-1 bits:

| Cabinet control | Idle to pressed | Pad bit |
|---|---|---|
| Joystick | `7F 33` directions | Pad 1 d-pad |
| Fire | TH=1 `7F` to `6F` | Pad 1 B |
| Credit | TH=1 `7F` to `5F` | Pad 1 C |
| 1 Player | TH=0 `33` to `13` | Pad 1 Start |
| 2 Players | TH=0 `33` to `23` | Pad 1 A |
| HOME | No change on `$A10003` / `$A10005` | Not mapped |
| Pad 2 | Idle `7F 33` | Unused |

## Button map

The flash image remaps those cabinet bits to the Star Trek pad:

| Cabinet control | Star Trek function | Source bit |
|---|---|---|
| Joystick | D-pad | Pad 1 directions |
| Fire | A | Pad 1 B |
| 1 Player | B | Pad 1 Start |
| 2 Players | C | Pad 1 A |
| Credit | Start | Pad 1 C |
| HOME | Unused | Not mapped |

The emulator runs this same flash image on `mygalag`, with the cabinet keys only. Play uses the Firecore MAME build in `emulator\mame\mame.exe`, the same binary as the Galaga launcher. Genesis keyboard defaults are not present on that machine. If the real cabinet diagnostic bytes differ from the table above, edit the Fire / 1 Player / 2 Players / Credit tests in `port/shim.s` and rebuild before burning.

## First hardware-test checklist

1. Keep the original Galaga dump safe. Burn `port/star_trek_mpp.bin` to a spare S29AL016 if possible.
2. Power on. A successful shim shows four hex bytes, not an immediate black screen.
3. Move the stick and press each cabinet button. Record the four bytes for every control.
4. Press Fire, 1 Player, 2 Players, or Credit and confirm Star Trek's own boot starts.
5. Check whether the landscape Genesis frame is readable on the vertical 2.75 inch panel.
6. In the game, confirm D-pad, Fire as A, 1 Player as B, 2 Players as C, and Credit as Start. If those bytes differ from the table above, update the map from the diagnostic and rebuild.
7. Listen for FM/PSG pitch. If audio is sharp or flat, revisit `$B01054` / `$B00018`.
8. Start a game, power off, and power on. The save should be gone. That is expected on this image.
9. If the diagnostic never appears, check the latch, `$B01008`, and `$B00010` writes before changing Star Trek itself.

## Flash-save variant

The flash-save image keeps the pause screen and adds a Mission Log journal in the two 8 KiB boot sectors. The default pause image is unchanged.

| Sector | Range | Role |
|---|---|---|
| SA0 | `0x000000-0x003FFF` | Reset vectors and boot path |
| SA1 | `0x004000-0x005FFF` | Save bank A, blank in the programmed image |
| SA2 | `0x006000-0x007FFF` | Save bank B, blank in the programmed image |
| SA3 | `0x008000-0x00FFFF` | Left intact |

The code that used to occupy `0x4000-0x7FFF` now lives at `0x11FB02`. Bank 1 recompression freed 16,940 bytes, which covers that 16 KiB move. Flagged streams are decoded by the dispatcher at `0x14FEA2` / `0x14FEC8`. The flash driver is at `0x15000E`.

| Hook | Address | Role |
|---|---|---|
| Shim game jump | `0x0F4A52` | Enters `flash_boot` at `0x15000E` |
| Boot restore | `0x002C60` | `flash_early` restores the newest valid record after boot RAM init |
| Load | `0x093026` | `flash_load` restores the newest valid record into `$FF9C40` |
| Store | `0x092E0C` | `flash_store` writes the 2,901-byte buffer after the game checksum |
| C02A | `0x00C02A` | Flagged graphics streams |
| C3F4 | `0x00C3F4` | Flagged nametable streams |

The RAM driver is copied to `$FFF640` before each probe, load, or store. The record header is built at `$FF1630`, and the probe context is at `$FF1600`. The nametable interleaver uses `$FFF600` as a bit map, so the flash state is kept out of that window. Command cycles use `$000AAA`, `$000554`, and reset `$0000AA`. Address zero is not used for commands. A failed CFI, ID, or protection check leaves saves in RAM only.

The flash-save image stores the Genesis header checksum at `$18E`. This build's sum of the words from `$200` through `$1FFFFF` is `$3D6F`.

A flash record is loaded only when its CRC and the game checksum both match. If the newest bank fails, the older valid bank is used. Equal generations load bank A and stop further flash writes. After a reported write error the driver rescans both banks, so a commit that actually landed is kept. A first save will not erase nonblank unknown data unless Fire + 1 Player + 2 Players are held. A failed flash write leaves the RAM save in place and shows the result code. If a program or erase misses its deadline, the driver marks result 6, writes the flash reset command, and keeps polling from RAM until DQ6 stops and the saved words at `$000004` and `$008000` read back. Reset cannot stop a sector erase that is still running, so a chip that never returns those words stays in that RAM fault path. The game is not resumed while the array is unverified.

Hold Fire + 1 Player + 2 Players after the pad diagnostic to show QRY, device ID, both protection bytes, active bank, generation, and the last result.

Emulator checks:

- `python tools/flash_journal_model.py` prints `7310 operation boundaries passed` and `45544e4700010b5500000001079b2025`.
- With `emulator/probe/flash_model.lua`, three stores alternate banks A, B, A and a cold load restores generation 3.
- A wrong device ID, or a boot with no flash model, leaves the backend unqualified.
- A corrupt newest bank falls back to the previous valid generation.
- Pause, unpause, bridge, and communications screens match the pause image.

## Hardware checks before flashing the save variant

Do these with batteries and USB removed, after the rail has discharged. Do not burn the save variant until they pass.

1. Identify U2 pin 1. Confirm VSS pads 27 and 46 against battery negative.
2. Measure WE# pin 11 to VCC pin 37 and to VSS, both directions. A hard tie to VCC means the chip cannot be written in circuit.
3. Confirm BYTE# pin 47 is high for x16. CE# is pin 26, OE# is pin 28, RESET# is pin 12.
4. Confirm data-lane order from a known ROM word. Do not infer lane order from the programmer file alone.
5. Address zero is the RedKid latch. The driver never issues a flash command there.
6. After the first cabinet boot, the diagnostic should show QRY, ID `$2249`, and protection `00` / `00`. Then record a mission, remove power, and confirm Review Mission Log still has that save.

## Known risks

- The LCD path is copied from Galaga launch code. A readable picture is not guaranteed.
- Extra cabinet buttons may not sit on the guessed pad bits. The diagnostic exists to measure that.
- `$200000` SRAM is redirected, not preserved. There is still no evidence this board decodes cartridge SRAM.
- The two shim holes sit between assets. They were unused by code and pointer checks, but a later asset audit should stay clear of `0x0F5DC2`.
