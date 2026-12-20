# Galaga Micro Player Pro firmware reverse engineering

First-pass notes for the My Arcade Galaga Micro Player Pro (`DGUNL-4195`, MAME `mygalag`). Analysis used the word-swapped 68000 image, Ghidra 11.4.2, and Capstone cross-checks.

## Images and hashes

| File | Role | Size | SHA-1 |
|---|---|---:|---|
| `Source Flash/mygalag.zip` | Original merged MAME set, left untouched | 1,013,978 | `e54ecdf45f6d415e0a96949e5d117cf147a2e106` |
| `firmware/galaga_standup_s29al016d70tfi02_00012249.bin` | Micro Player Pro dump, word-swapped storage | 2,097,152 | `8f6a54e5a8ee55e7a6cae3e72b8e70c4eee2c1ef` |
| `firmware/galaga_standup.68k.bin` | Same dump with 16-bit pairs swapped for 68000 analysis | 2,097,152 | `e1f7983161d831fb79cec314fbbe756b8e94075d` |
| `firmware/z80_boot.bin` | 226-byte Z80 program copied at boot from `0x0003C6` | 226 | see `notes/py-export/z80-boot-hex.txt` |
| `firmware/star_trek_echoes.md` | Comparison copy of Echoes from the Past v1.1 | 2,097,152 | `fe72aff307182dc6970048e88eaa5f03348781f5` |

MAME loads the dump with `ROM_LOAD16_WORD_SWAP`. Ghidra must import `firmware/galaga_standup.68k.bin`, not the raw dump.

Ghidra project: `ghidra/GalagaMPP`. Open it with JDK 21:

```text
JAVA_HOME = tools/jdk-21.0.13.1+2
Ghidra     = C:\Users\harpe\Documents\Inventor\Vidalens\TDP-T45\TDP-T45 Firmware\ghidra_11.4.2_PUBLIC_20250826\ghidra_11.4.2_PUBLIC
```

System Java 27 was left unchanged. Language: `68000:BE:32:default`, base `0x000000`.

## What this firmware actually is

The `0x000100` header is the DMC RedKid sample header (`DMC RedKid`, `(C)DMC  2007.MAY`, `SAMPLE PROGRAM`, `DMC-RK2-MST`). The running program is not a raw Genesis cartridge. It is a RedKid loader/menu that:

1. Unlocks RedKid registers through `$000000`.
2. Initializes a Genesis-compatible VDP in H40.
3. Brings up the Z80 sound stub.
4. Selects Galaga or Galaxian.
5. Programs LCD / scaler / banking registers.
6. Hands off to an embedded Genesis-style game image.

Embedded images found in the dump:

| Address | Contents |
|---|---|
| `0x15E000` | Galaga vector table, SSP `$01000000`, PC `$006A28` |
| `0x15E100` | `SEGA MEGA DRIVE (C)A1UP 2019.OCT` / `GALAGA` / `DG 23052209` |
| `0x17B400` | Galaxian vector table, SSP `$00000000`, PC `$000200` |
| `0x17B500` | `SEGA MEGA DRIVE (C)A1UP 2019.SEP` / `GALAXIAN` / `DG 23041909` |
| `0x18B18C` | End of used flash; remainder is `$FF` |

Loader code at `0x000940` loads `#0x15E000` as the Galaga image base. Factory/test strings at `0x0110BA` include `GALAGA_MINUS_50`, `GALAXIAN`, pad labels, `TEST JOYPADS`, and `May 31 2023`.

## Memory map

| Address | Function | Evidence |
|---|---|---|
| `0x000000-0x1FFFFF` | NOR flash, 68000 view after word swap | Header ROM range, 2 MiB dump |
| `0x000000` | RedKid register unlock latch | Boot writes `$55`, `$AA`, `$0E`; later `$0F`, `$07`, `$04` |
| `0xA00000-0xA01FFF` | Z80 RAM window | Boot copy, later mailbox writes at `$A00040+` |
| `0xA04000` | YM2612 | 68000 writes during sound bring-up |
| `0xA10003` / `$A10005` | Pad 1 / pad 2 data | 3-button and 6-button TH polling |
| `0xA10006` | I/O port C / extra inputs | Main and game-select code |
| `0xA10009` / `$A1000B` | Pad control | Set to `$40` for TH output |
| `0xA10104+` | RedKid GPIO | Banking / LCD related bit bangs |
| `0xA11100` / `$A11200` | Z80 bus request / reset | Boot and game launch |
| `0xA11310` | RedKid banking assist | Written `$8001` / `$8000` around `$B01028` / `$B0102A` |
| `0xA14000` | TMSS `SEGA` | Boot writes `'SEGA'` via `A1+$2F00` because `A1=$A11100` |
| `0xB00000-0xB000FF` | RedKid extended registers | Many runtime reads/writes |
| `0xB01000-0xB010FF` | RedKid system / LCD / bank registers | Video mode, offsets, banking, FM clock |
| `0xC00000` / `$C00004` / `$C00011` | VDP data / control / PSG | Boot table and later mode sets |
| `0xFF0000-0xFFFFFF` | Work RAM | Header and RAM clear |
| `0xFF0000-0xFF00F7` | RAM stub copied from `0x12FF08` | GPIO helper plus checksum routines |

No `$A130F1` SRAM mapper writes were found. The cabinet header SRAM field is not `RA`.

## Reset and boot

68000 reset loads SSP `$00000000` and PC `$00000200`. After interrupt mask, boot does:

```asm
000200  move.w  #$2700, SR
000204  move.w  #$0055, $000000.w
00020A  move.w  #$00AA, $000000.w
000210  move.w  #$000E, $000000.w
000216  move.w  #$FF07, $B01008.l
00021E  ori.w   #$0040, $B00010.l
000226  move.w  #$8134, $C00004.l
```

`$000000` is a command latch, not ordinary ROM. The same unlock pattern appears later (`$55/$AA/$04` before some flash/bank operations). On a real Mega Drive, reads from `$B00000+` hang; this firmware reads those registers freely, so the latch is part of the RedKid compatibility story.

The standard-looking Genesis init table at `0x0002A2` then:

- Sets `A0=$A00000`, `A1=$A11100`, `A2=$A11200`, `A3=$C00000`, `A4=$C00004`
- Writes `'SEGA'` to `$A14000`
- Programs all 24 VDP registers, including **`$8C81` (H40)** at boot, not only later
- Requests the Z80 bus, copies a 38-byte Z80 init stub, clears RAM through SP, releases the Z80

Second-stage boot at `0x00030E`:

- Sets SP to 0
- Clears work RAM and copies the 248-byte stub from `0x12FF08` to `$FF0000`
- Copies the 226-byte Z80 program from `0x0003C6` to `$A00000`
- Jumps to `Main` at `0x0004A8`

Vectors:

| Vector | Address | Current behavior |
|---|---|---|
| Reset | `0x000200` | RedKid + Genesis bring-up |
| Default exceptions | `0x000398` | `rte` |
| H-int IRQ4 | `0x00039A` | Calls stub `0x0006CA`, increments `$FF163C` |
| V-int IRQ6 | `0x0003B0` | Calls stub `0x0006C8`, increments `$FF1638` |

The earlier claim that TMSS is written is confirmed. The write is displacement-based, which is why a raw `$A14000` immediate scan missed it.

## Main entry and RedKid runtime

`Main` immediately writes latch `$0F`, then saves and rewrites `$B0001A`, `$B0001C`, and `$B00010`. `$B0001A` is treated as a display/mode selector; observed values include `2`, `3`, `4`, and `$502`. `$B00012` is written with `7`, `8`, and `$607`. `$B00010` bit 6 is set during boot; later code also sets bit 7 and writes `$2F7`.

This is far more than a 34-byte compatibility stub. The platform-specific work continues through game launch, LCD setup, audio clocks, and banking.

### `$000000` latch accesses

| Site | Access |
|---|---|
| `0x000204/20A/210` | Write `$55`, `$AA`, `$0E` |
| `0x0004B2` | Write `$0F` |
| `0x004E2C`, `0x0050B8` | Write `$55`, `$AA`, `$04` |
| `0x005888`, `0x005C48` | Write `$07` |
| `0x005BE2` | Write `$0F` |
| `0x0039BE` | Read word into `$FF16D2` |
| `0x0051A4` | Read long into SP |

### `$B00000` extended registers

| Register | Role inferred from this firmware | Notes |
|---|---|---|
| `$B00000` | Written `0` during game launch | Big Evil Corp reported this can lock a Firecore box; here it is a normal init write after unlock |
| `$B00010` | Extended config | Boot `ori #$40`; Main sets bit 7; launch path writes `$2F7` |
| `$B00012` | Mode/control companion to `$B0001A` | Values `7`, `8`, `$607` |
| `$B00014` | Written `4` beside flash-style latch sequences | Needs hardware confirmation |
| `$B00018` | PSG frequency | Written `$77` |
| `$B0001A` | Display / scaler mode | Heavily polled; Main, V-int path, and launch code all use it |
| `$B0001C` | Companion mode register | Saved/restored with `$B0001A` |
| `$B00030` | Status/control word | High bit tested at Main; low byte rewritten with bit 15 set |
| `$B00042/44/48/4A` | Timing or window values | `$19B`, `$1FDF`, `$A0/$A2`, `$40` |

### `$B01000` system / LCD registers

| Register | Role inferred from this firmware | Observed values |
|---|---|---|
| `$B01000` | LCD / output mode | `$400`, `$402`, `$406`, `$407`, `$425`, `$3A0` |
| `$B01002` | Output option | `2` or `0` |
| `$B01004` | Output option | `3` or `$80` |
| `$B01006` | Often cleared; sometimes bit 5 set | Matches older NTSC/PAL guesses only loosely |
| `$B01008` | Palette / output control | `$FF07` or `$FF0D` |
| `$B0100A` | Banking enable bit 1 | Set around bank changes |
| `$B0100C` | PAL override, bit 2 | Matches current MAME `redkid_sys_w` |
| `$B01014` | Timing constant | `$33`, later `$0E00` bits |
| `$B01018` | Y offset | `$1C`, `$35`, `$05` |
| `$B0101A` | X / color related | `$122`, `$12C`, `$EB` |
| `$B0101E` | Domestic/region flag, bit 2; other bits also toggled | Matches MAME in part |
| `$B01020` | Bit 6 pulse during launch | Unknown |
| `$B01022` | Cleared | Unknown |
| `$B01028` / `$B0102A` | ROM bank low / high | `$0000` and `$0040` |
| `$B01030` / `$B01032` | Window or mapper pair | `$A130/$3FFC` style values also appear as `$2002/$3F00` |
| `$B01036` | Written `1` at launch | MAME suspects alt display enable |
| `$B01038` | Tile width / output flag | Bit `$1000` toggled |
| `$B01054` | FM clock | `$2620` and `$3020` |
| `$B01068+` | Extra timing block | `$ED`, `$11C`, `$164`, `$B2` and related |

Big Evil Corporation's Firecore notes remain useful as a starting map, but this handheld firmware uses more of the register file than a TV clone menu.

## Video, LCD, and orientation

The VDP is real and Genesis-compatible:

- Boot VDP table sets H40 (`reg 12 = $81`, command `$8C81`)
- Later paths at `0x004736` and `0x004840` write `$8C81` again
- Those same paths set plane addresses, `$8160` display/VINT, 64-cell width, and DMA fill registers

The physical product is a 2.75" **vertical** panel. MAME marks `mygalag` `ROT270` and `MACHINE_NOT_WORKING` because RedKid extended video is incomplete. Firmware evidence says the 68000 still renders a 320-pixel Genesis frame, then RedKid registers reshape it for the LCD:

- `$B01000` selects among several output modes
- `$B01018` / `$B0101A` change offsets
- `$B01036 = 1` is written when launching a game
- `$FF1646` selects different LCD programs in `0x004240`

H40 support does **not** mean a landscape Genesis game will appear upright on this cabinet. A Star Trek conversion has to program the LCD path, and even then the panel is mounted vertically.

Physical LCD pixel dimensions are still unverified. MAME's 256x224 figure is the Genesis active area after rotation, not a measured panel resolution.

## Input

The firmware talks to standard Mega Drive pad ports.

`0x004084` is a 3-button read:

- Select pad 1 or pad 2
- TH=`$40`, read `CB RL DU`
- TH=`$00`, read `SA`
- Combine, invert, return 8-bit pressed mask

`0x0040C0` is a 6-button probe: extra TH cycles, idle checks against `$70` / `$37`, then XYZ/Mode bits. Factory strings include `S A B C` and `Y Z M`.

Main later tests a pad mask with `#$84`, consistent with a Start+Left style chord rather than a coin mech. MAME's current `mympac` mapping uses Coin/Start names and is incomplete relative to this firmware.

For Star Trek, Genesis pad reads are plausible **if** the cabinet stick and buttons are wired as a Mega Drive pad. Button count and Start availability still need a hardware check. Echoes from the Past expects a normal 3-button Genesis pad at minimum.

## Z80 sound blob

Boot copies 226 bytes from `0x0003C6-0x0004A7` to Z80 RAM. Ghidra Z80 listing: `notes/ghidra-export/z80-boot-listing.txt`.

The stub is a mailbox player, not a full music engine:

- Reset jumps to `$0046`
- `DI`, IM 1, SP=`$2000`
- Waits on mailbox `$0039`
- Copies a 6-byte command from `$003A` to `$0040`
- Writes YM2612 through Z80 addresses `$4000-$4003`
- Banks 68000 ROM bytes through the Z80 `$6000` window

The 68000 later writes the mailbox at `$A00040+`. Audio clocks are corrected in 68000 code: `$B00018=$77`, `$B01054=$2620` or `$3020`. A replacement game that expects stock Genesis FM/PSG pitch will sound wrong unless those RedKid clocks are programmed.

## Banking and flash layout

`$B01028` / `$B0102A` are used as MAME describes: bank low/high. This firmware also writes `$A11310` around those updates, which the current public MAME map does not highlight as a named handheld register.

Observed sequence in `0x0010AA` / `0x001232`:

1. Write `$A11310 = $8001`
2. Write bank registers
3. Set `$B0100A` bit 1
4. Write `$A11310 = $8000`
5. Checksum `$200000` bytes from address 0 through the RAM stub

`$B0102A = $40` selects a high bank, then the firmware checksums another 2 MiB window. That implies the mapper can present more than one 2 MiB view. The published Micro Player dump is still only 2 MiB, so wrap vs. larger physical flash is unverified.

Uniform fill regions:

| Range | Fill | Size | Pointer / opcode conclusion |
|---|---|---:|---|
| `0x01A7D8-0x0233DA` | `00` | 35.0 KiB | No aligned pointer to the region start |
| `0x064F16-0x066ECE` | `00` | 7.9 KiB | Extra zero run, not in the original short list |
| `0x06E3FC-0x0703B6` | `00` | 7.9 KiB | Extra zero run |
| `0x0778E4-0x07989E` | `00` | 7.9 KiB | Extra zero run |
| `0x130000-0x15E000` | `00` | 184.0 KiB | `0x130000` appears as data; treat as reserved until proven unused |
| `0x16E48E-0x176000` | `FF` | 30.9 KiB | Inside/near embedded game area; not free space |
| `0x18B18C-0x200000` | `FF` | 467.6 KiB | Tail padding after Galaxian |

The earlier 718 KiB total is real as fill, but it is not automatically reusable. The 184 KiB zero region sits immediately before the Galaga image, and the `FF` tails sit after the embedded games. A whole-chip Star Trek replacement would overwrite the loader and both games anyway.

Ghidra data xrefs into the fill ranges are mostly false positives from graphics bytes and instruction encodings.

## RAM stub

`0x12FF08-0x12FFFF` is copied to `$FF0000`. It is not a second game:

- Header-like pointers and the leftover string `SUB-TERRANIA`
- `$FF002C`: GPIO bit `$20` on `$A10104`
- `$FF0060`: word checksum
- `$FF008A`: blocked checksum used with the banked 2 MiB windows

Banked checksums and game launch both call into this RAM code, so the stub is part of the mapper path.

## Star Trek comparison

| Item | Galaga Micro Player firmware | Echoes from the Past v1.1 |
|---|---|---|
| Size | 2,097,152 | 2,097,152 |
| Boot | RedKid loader at `0x000200` | Genesis game, SSP `$00FF0180`, PC `$002B66` |
| Header | `DMC RedKid` / `SAMPLE PROGRAM` | `SEGA GENESIS` / `STAR TREK: THE NEXT GENERATION` |
| ROM range | `$000000-$1FFFFF` | `$000000-$1FFFFF` |
| RAM range | `$FF0000-$FFFFFF` | `$FF0000-$FFFFFF` |
| SRAM | Header field not `RA`; no `$A130F1` use found | `RA`, even bytes `$200001-$203FFF` |
| Video | H40 VDP plus RedKid LCD programming | Ordinary landscape Genesis VDP setup |
| Input | Genesis 3/6-button protocol in firmware | Standard Genesis pad |
| Sound | Z80 stub + RedKid FM/PSG clocks | Stock Genesis Z80/YM/PSG expectations |

## Conversion assessment

Confirmed or strongly supported:

- Native 68000
- Genesis-style VDP, including H40
- Z80 + YM2612 + PSG
- 2 MiB address window
- Firmware-level Genesis pad polling

Blockers for a mostly unmodified Star Trek ROM:

1. **Reset environment.** The cabinet boots a RedKid loader. A raw Star Trek image would start its own Sega boot and skip the `$000000` latch, `$B01008`, `$B00010`, LCD mode, and audio-clock writes.
2. **LCD path.** The panel is vertical and the firmware programs RedKid scaler/offset/mode registers after VDP setup. H40 only proves the VDP can draw 320-pixel lines.
3. **SRAM.** Star Trek expects cartridge SRAM. This firmware does not show a Genesis SRAM mapper, and the Galaga/Galaxian headers do not declare `RA`.
4. **Audio clocks.** RedKid FM/PSG divisors must be set or the soundtrack will be off-pitch.
5. **Mapper / `$A11310`.** Game launch and checksums use banking assists a stock Genesis ROM will never touch.
6. **Controls.** Firmware is encouraging, but cabinet wiring and Start/A/B/C availability are still hardware questions.
7. **No spare-flash strategy needed for a full-chip replace, but also no safe drop-in.** Both images are exactly 2 MiB. Padding inside the Galaga dump does not create room beside Star Trek; a conversion image would replace the loader.

A plausible conversion is therefore a small RedKid shim plus the Star Trek ROM, not a raw `.md` burn. The shim would need at least: latch unlock, VDP-safe RedKid init, LCD mode for a landscape game, audio clocks, pad setup, and a decision about SRAM. Whether the LCD path can present a landscape Genesis frame usably is still the largest open hardware question.

## Remaining unknowns

- Exact meaning of `$000000` latch values `$0E`, `$0F`, `$07`, `$04`
- Physical LCD resolution and whether RedKid can rotate or letterbox a landscape frame
- Whether `$B0102A=$40` wraps on the 2 MiB dump or selects un-dumped flash
- Function of `$A11310`
- Whether Star Trek SRAM cycles would decode anywhere on this board
- Measured cabinet button matrix versus the firmware's 6-button probe
- Pocket Player / Pixel Pocket dumps were not analyzed in this pass

## Working files

- Ghidra exports: `notes/ghidra-export/`
- Capstone / layout exports: `notes/py-export/`
- Helper scripts: `ghidra/scripts/`, `tools/analyze_firmware.py`, `tools/extra_scan.py`, `tools/dump_more.py`
