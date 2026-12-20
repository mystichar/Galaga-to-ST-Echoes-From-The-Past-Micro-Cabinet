# RedKid comparison probe

Headless MAME instrumentation for the Galaga Micro Player Pro (`mygalag`).

From `emulator\mame`:

```powershell
.\mame.exe mygalag `
  -rompath roms `
  -video none `
  -sound none `
  -nothrottle `
  -skip_gameinfo `
  -seconds_to_run 36 `
  -autoboot_script ..\..\tools\redkid-probe\redkid.lua `
  -autoboot_delay 0 `
  -snapshot_directory snap-stock
```

The probe presses Start, Coin Button 1, and Coin Button 2 for 15 frames at frames 100, 200, and 300, repeating every 360 frames. It snapshots every 120 frames.

On the stock dump, frame 585 banks the embedded Galaga image at `0x15E000`, and frame 600 shows SSP `$01000000` with reset vector `$00006A28`.
