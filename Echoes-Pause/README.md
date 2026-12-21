# Echoes from the Past | Cabinet pause screen

Use **pause_screen.png** as the blank 240 × 216 indexed background. The action strings are still drawn by the game. The central illustration shows the inactive Home button, B and C in the top row, the stick at left, A at right, and Start below. The gold pause symbol identifies Start. The bottom row represents pressing A, B and C together.

## Text placement

**No ROM text offsets change.** Leave the 68000 position table at 0x076132, string table at 0x075CBA, label routine at 0x0106C2 and font source at 0x103376 intact. The addresses are from the supplied analysis. Keep the 32-tile stride and reverse position order (8 minus field ID). Do not apply a second crop to the artwork.

The reference image begins at (8,8) in the supplied plane coordinates. This was inferred from the actual black rectangles, including field 8. For an emulator overlay subtract 8 from both plane coordinates, once. To place the image directly in the game plane instead, use tile origin (1,1). The 256 × 224 PNG illustrates the latter, with black padding. Preserve the original outer cells if they are used. Position data are also in placement.csv.

| ID | Marker | Table entry | VRAM offset | Plane pixel | PNG pixel | Width |
|---|---|---|---|---|---|---|
|0|Up|8|0x0044|16,8|8,0|104|
|1|Start|7|0x0062|136,8|128,0|104|
|2|Right|6|0x00C4|16,24|8,16|104|
|3|C|5|0x00E2|136,24|128,16|104|
|4|Left|4|0x04C4|16,152|8,144|104|
|5|A|3|0x04E2|136,152|128,144|104|
|6|Down|2|0x0544|16,168|8,160|104|
|7|B|1|0x0562|136,168|128,160|104|
|8|A+B+C|0|0x05D4|80,184|72,176|160|

All rows are 8 pixels high, left aligned. The offsets above are relative to the nametable base in $FF136C. Retain the $E793 blank word, the existing $ blank encoding, and palette line 3 for text. Field 8 remains in its original slot. The manual confirms A+B+C for Beam Out (page 13). The Tactical TOGGLE LOCK combination is inferred from the shared diagram. Verify it and simultaneous button input in the emulator. Do not assign it to Home.

## Art integration

- The PNG and pause_screen.idx use 16 palette slots. The latter stores one byte per pixel in raster order. Index 0 is transparent in the VDP. Set a black backdrop or opaque black underlay. Preserve line 3 for text and select a free art palette line after inspecting the pause state.
- palette.cram holds 16 big-endian Genesis color words (0BBB0GGG0RRR0). RGB previews approximate the hardware output.
- tiles.4bpp contains 341 unique tiles, 10,912 bytes. Each 8 × 8 tile uses 32 bytes, row major, high nibble first. map.u16be has 30 × 27 zero-based tile IDs, big-endian, no flip or attributes. These are intermediate assets, not a ROM patch.
- For tile (x,y) of the 30 × 27 map, write to base + 2 × ((y+1) × 32 + (x+1)). Combine (tileBase + ID) with the selected palette line shifted left 13 bits. Retain the original plane priorities as appropriate. Upload graphics before the label draw. Do not overwrite the font beginning at VRAM 0xF1E0 or active tables. Check the game's actual art budget and compression format before inserting. No ROM or hardware test was performed.
- previews/ contains illustrative renders using a substitute bitmap font, named by decimal layout ID. The 12 supplied layouts cover 108 fields. Layout 08 was absent from the source CSV. Actual font and text colors follow the game.
- From this folder, run node draw.js to regenerate and check field bounds and node verify.js to reconstruct the tile map and check every index against the pixel buffer. No dependencies are required beyond Node.js.

[Genesis instruction manual, printed page 13](https://www.retrogames.cz/manualy/Genesis/Star_Trek_TNG_Echoes_-_Genesis_-_Manual.pdf#page=8)
