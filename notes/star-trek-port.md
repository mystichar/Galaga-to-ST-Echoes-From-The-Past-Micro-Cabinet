# Star Trek port for the 2 MB Galaga chip

First flashable image for the original S29AL016. The cabinet still needs a hardware test. This image can boot the RedKid shim and then enter Echoes from the Past. It cannot yet prove that the vertical LCD will show a usable landscape frame.

## Images

| File | Role | SHA-1 |
|---|---|---|
| `firmware/star_trek_echoes.md` | Unpatched Star Trek v1.1 working copy, 68000 byte order | `fe72aff307182dc6970048e88eaa5f03348781f5` |
| `port/star_trek_mpp.68k.bin` | Patched 2 MB image, 68000 byte order | `f33cabd1a83fd7cb99198909775f1373f37bba33` |
| `port/star_trek_mpp.bin` | Same image, word-swapped like the S29AL016 dump | `c88670c55f73be3d54b2c6183faca657749ac30b` |

Rebuild with:

```text
python port/build_port.py
```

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

## Known risks

- The LCD path is copied from Galaga launch code. A readable picture is not guaranteed.
- Extra cabinet buttons may not sit on the guessed pad bits. The diagnostic exists to measure that.
- `$200000` SRAM is redirected, not preserved. There is still no evidence this board decodes cartridge SRAM.
- The two shim holes sit between assets. They were unused by code and pointer checks, but a later asset audit should stay clear of `0x0F5DC2`.
