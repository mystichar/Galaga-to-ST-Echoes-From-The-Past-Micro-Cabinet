# Firecore MAME sources

The play emulator is a local build of upstream MAME, not official MAME 0.289. Official 0.289 can run the `mygalag` machine, but it draws the Galaga/Galaxian menu as scrambled tiles because it has no Firecore extended VDP.

This directory keeps the source files from the revision that was built for play:

| Item | Value |
|---|---|
| MAME commit | `fddb14821437e7db28144f90a59c0e7f3fd6acfa` |
| Commit date | 2026-12-20 |
| Driver | `src/mame/sega/megadriv_firecore.cpp` |
| Extended VDP | `src/mame/sega/megadriv_firecore_vdp.cpp`, `src/mame/sega/megadriv_firecore_vdp.h` |
| Mega Drive core used by that driver | `src/mame/sega/megadriv.cpp`, `src/mame/sega/megadriv.h` |
| Genesis VDP base class | `src/devices/video/315_5313.cpp`, `src/devices/video/315_5313.h` |

`SHA256SUMS` lists the expected hash of each file. Those files are BSD-3-Clause MAME sources. The license header is still at the top of each file.

## Why these files are not a drop-in patch for MAME 0.289

MAME 0.289 already has a Firecore driver, but its Genesis VDP keeps VRAM and CRAM private, fixes them at 64 KiB and 64 colors, and uses an older `screen().configure` call. The extended renderer needs 128 KiB of VRAM, 512 colors, and the newer Mega Drive core. Copying these files onto a 0.289 tree will not build.

## Install

1. Install [MSYS2](https://www.msys2.org/).
2. Open the **MSYS2 UCRT64** shell and install the build tools:

```text
pacman -S --needed git make mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-python
```

3. From the repository root, in PowerShell:

```text
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\build_firecore_mame.ps1
```

The script fetches the pinned MAME commit into `C:\mame-firecore`, checks the files above against `SHA256SUMS`, builds only the Firecore driver, and copies the result to `emulator\mame\mame.exe`. If the current play binary is official 0.289, it is kept as `emulator\mame\mame0289.exe`.

Use a short source path. A long path can break the Windows archive step. Pass `-SourceDir` to build somewhere other than `C:\mame-firecore`, and `-Jobs` to set the compile parallelism.

After the install, `Play-Galaga-Micro-Player.bat` and `Play-Star-Trek-Micro-Player.bat` use that binary.
