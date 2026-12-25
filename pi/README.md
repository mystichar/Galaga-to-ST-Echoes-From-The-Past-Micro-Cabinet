# Raspberry Pi cabinet

This is the Star Trek cabinet build for the retrofitted Galaga Micro Player Pro:

- Raspberry Pi 4 Model B, Raspberry Pi OS Full 64-bit
- 3.5 inch SPI panel, 480×320 native, portrait 320×480, `/dev/fb1`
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

## Install

On the Pi, from the repository root:

```text
sh pi/install.sh
```

`install.sh` builds `port/star_trek_pi.md` when `firmware/star_trek_echoes.md` and `vasmm68k_mot` are present. The ROM is not stored in git.

Log out and back in after the install so the user can open GPIO and `/dev/uinput`.

## Run

```text
sh pi/run.sh
```

The launcher draws the Echoes bezel on `/dev/fb1`, then starts RetroArch with Genesis Plus GX. The game viewport is the landscape Genesis frame centered in the bezel hole. Audio goes to the default ALSA device, which should be the Pi analog output feeding the external amplifier. Do not connect the cabinet speaker directly to GPIO.

Hold Home to quit.

## Panel preview

On any machine with Python and Pillow:

```text
python3 pi/cabinet.py --preview pi/preview.png
```

## Display notes

The current overlay is `waveshare35a` with `fb_ili9486` on SPI0. At 16 MHz the panel cannot take a full 320×480 RGB565 frame at 60 Hz. The launcher keeps the game in a 320×224 viewport so less of the panel has to change, but SPI bandwidth is still the frame-rate limit until the clock or partial-update path is raised.

Confirm the eight-wire display hookup still gets a valid 3.3 V supply from the panel before leaving the original 26-pin connection behind.
