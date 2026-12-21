# Pause-screen controller text placement

The Star Trek pause screen draws one Genesis controller and nine text fields. The label drawer is at `0x0106C2`. The same nine positions are used for every pause layout. Only the strings change.

## When the text is drawn

Start enters the pause screen through `0x0104D6`. That routine turns the display off, forces plane size `0x9000` (32×32 tiles), loads the controller art, then calls `0x0106C2` to place the labels. The gameplay plane size stored in `$FF137C` is restored later by `0x0107C0`, after the pause screen is already drawn.

Each station chooses a layout by writing `$FF136A`:

| `$FF136A` | Screen |
|---|---|
| 0 | Bridge |
| 1 | Communications |
| 2 | Ready Room |
| 3 | Sensors |
| 4 | Computer |
| 5 | Engineering |
| 6 | Transporter |
| 7 | Conn |
| 9 | Tactical |
| 10 | Away Team, Beam Out available |
| 11 | Away Team, Beam Out unavailable |
| 12 | Text screens |

The pointer table at `0x075CBA` selects the nine strings for that index. Layout 8 exists in the table and is unused.

## Field positions

The position table is at `0x076132`. The drawer counts `d7` from 8 down to 0, and reads the next string from the selected layout on each pass. Field 0 is therefore placed with position-table entry 8.

`$FF136C` is the nametable base for that screen, either `0x0000` or `0xC000`. The VRAM address of a field is `$FF136C` plus the offset below. Pause mode uses a 32-tile-wide plane, so:

```text
tile_x = (vram_offset / 2) % 32
tile_y = (vram_offset / 2) / 32
pixel_x = tile_x * 8
pixel_y = tile_y * 8
```

| Field | Control | Position table | VRAM offset | Tile X | Tile Y | Pixel X | Pixel Y | Width |
|---|---|---|---|---|---|---|---|---|
| 0 | D-pad Up | 8 | `0x0044` | 2 | 1 | 16 | 8 | 13 |
| 1 | Start | 7 | `0x0062` | 17 | 1 | 136 | 8 | 13 |
| 2 | D-pad Right | 6 | `0x00C4` | 2 | 3 | 16 | 24 | 13 |
| 3 | C | 5 | `0x00E2` | 17 | 3 | 136 | 24 | 13 |
| 4 | D-pad Left | 4 | `0x04C4` | 2 | 19 | 16 | 152 | 13 |
| 5 | A | 3 | `0x04E2` | 17 | 19 | 136 | 152 | 13 |
| 6 | D-pad Down | 2 | `0x0544` | 2 | 21 | 16 | 168 | 13 |
| 7 | B | 1 | `0x0562` | 17 | 21 | 136 | 168 | 13 |
| 8 | Mode / unused | 0 | `0x05D4` | 10 | 23 | 80 | 184 | 20 |

Fields 0–7 are 13 tiles wide. Field 8 is 20 tiles wide. The drawer fills the whole field with blank tile word `0xE793`, then writes the string from the left edge of the field. Text is not centered.

## How a character becomes a tile

The pause font is the compressed block at `0x103376`. It is uploaded to VRAM `0xF1E0`, so its first tile index is `0x78F`.

For each character byte the drawer stores:

```text
nametable_word = character + 0xE76F
```

That word uses palette line 3 and priority. The tile index is `0x78F + (character - 0x20)`. Space is font tile 0 and is empty. The ROM strings use `$` for a blank. `$` becomes tile `0x793`, the same solid blank tile used to clear the field.

The layout CSV lists the displayed text, with `$` written as a space, plus these field coordinates.
