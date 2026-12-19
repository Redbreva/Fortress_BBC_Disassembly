# Graphics & Level Data — Fortress (BBC Micro, PACE 1983)

All images below are generated directly from the verified runtime memory image by `python3 tools/extract_all.py`.

## 1. BBC Micro MODE 1 Encoding & Palette

*Fortress* uses **MODE 1** (4 colours, 4 pixels per byte, bit-interleaved):

```text
byte bits:  [ 7  6  5  4 | 3  2  1  0 ]
              hi nibble    lo nibble

pixel[k] = ((byte >> (7 - k)) & 1) * 2 + ((byte >> (3 - k)) & 1)   for k = 0..3
```

This is verified directly in `plot_masked_sprite` (`&1e41`) and `plot_shadow_pixel_loop` (`&1f92`), both of which test `BIT &160d` (`#&88`, bits 7 and 3) and shift left with `ASL A` four times.

### Gameplay Palette (`&1193`, `&149d`, `&2c2d`)

| Logical | `set_palette` Arg | Physical Colour | RGB Hex | Role |
|---|---|---|---|---|
| `0` | `&04` | Blue (`4`) | `#0000ff` | Sky, background, transparent sprite key |
| `1` | `&21` | Red (`1`) | `#ff0000` | Enemy accents, fuel tank stripes, empty fuel bar |
| `2` | `&80` | Black (`0`) | `#000000` | Outlines, ground shadow, destroyed craters |
| `3` | `&a7` | White (`7`) | `#ffffff` | Player ship, fortress structure, full fuel bar, score digits |

Special palette effects:
- **Player death (`&2bcc`)**: 50 frames randomising all 4 logical colours plus the Caps Lock and Shift Lock LEDs on the BBC keyboard, restoring the default palette at `&2c2d`.
- **Checkpoint warp (`&1465`)**: Sets all 4 logical colours to black during the 50-tick scroll-to-checkpoint transition, restoring the palette at `&149d`.

## 2. Sprite Sheet

![Fortress BBC Micro decoded MODE 1 sprite sheet](../assets/sprite_sheet.png)

All foreground sprites are stored **column-major** (`width_bytes` columns of `height_rows` bytes top-to-bottom), masked at draw time against logical colour `0` (`plot_masked_sprite` at `&1e1b`), and erased via saved background buffers (`buffer_sprite` at `&1dbd`).

| Sprite | Address | Bytes | Pixels | Layout / Notes |
|---|---|---|---|---|
| `digit_sprites` | `&2fb0` | 80 | 4×7 (×10) | Digits `0–9` (stored 8 rows, top 7 plotted) |
| `sprite_foreground_wall_left_one` | `&3000` | 23 | 4×23 | Left outer vertical strip |
| `sprite_foreground_wall_left_two` | `&3017` | 28 | 4×28 | Left inner vertical strip |
| `sprite_foreground_wall_middle_one` | `&3033` | 28 | 4×28 | Repeatable brick strip A |
| `sprite_foreground_wall_middle_two` | `&304f` | 28 | 4×28 | Repeatable brick strip B |
| `sprite_foreground_wall_right_one` | `&306b` | 28 | 4×28 | Right inner vertical strip |
| `sprite_foreground_wall_right_two` | `&3087` | 23 | 4×23 | Right outer vertical strip |
| `sprite_background_wall_left` | `&30a0` | 56 | 7 strips × 2B × 4 | Row-major per 4-row strip |
| `sprite_background_wall_middle` | `&30d8` | 64 | 8 strips × 2B × 4 | Row-major per 4-row strip |
| `sprite_background_wall_right` | `&3118` | 96 | 8 strips × 3B × 4 | Row-major per 4-row strip |
| `sprite_fuel` | `&3178` | 60 | 12×20 | `OBJECT_FUEL` (1) |
| `sprite_turret` | `&31b4` | 48 | 12×16 | `OBJECT_TURRET` (2) |
| `sprite_silo` | `&31e4` | 36 | 12×12 | `OBJECT_SILO` (3) |
| `sprite_panel` | `&3300` | 1,456 | 26 strips × 14B × 4 | Isometric fortress deck/wall panel (see below) |
| `sprite_player_odd` / `even` | `&3980` / `&39e8` | 52 ea | 16×13 | Alternated by `player_x & 2` for 2-px alignment |
| `sprite_player_explosion_one` / `two` | `&39b4` / `&3a1c` | 52 ea | 16×13 | 2-frame death explosion |
| `sprite_destroyed_large` / `small` | `&3a50` / `&3a8c` | 60 / 48 | 12×20 / 12×16 | Black scorch craters |
| `sprite_explosion_large` / `small` | `&3abc` / `&3af8` | 60 / 48 | 12×20 / 12×16 | Red/white bursts |
| `sprite_rocket_one` / `two` / `explosion` | `&3b28` / `&3b50` / `&3b78` | 40 ea | 8×20 | Launching rockets |
| `sprite_wall_explosion` | `&3ba0` | 16 | 8×8 | Small spark on wall/fighter hit |
| `sprite_fighter_even` / `odd` / `explosion` | `&3bb0` / `&3c00` / `&3c50` | 80 ea | 16×20 | Enemy fighter animation |
| `sprite_enemy_missile_even` / `odd` | `&3ca0` / `&3cb5` | 21 ea | 12×7 | Enemy diagonal shots |
| `sprite_boss` | `&3cca` | 48 | 12×16 | Fortress boss / exhaust target (`OBJECT_BOSS` = 8) |
| `sprite_electric_fence` | `&3cfa` | 13 | 4×13 | Blinking force-field bolt |

## 3. Repeating Fortress Panel & `"MAT"` Signature Easter Egg

![Fortress sprite_panel decoded bitmap showing MAT signature](../assets/panel.png)

Decoding `sprite_panel` (`&3300–&38af`, 26 strips × 14 bytes × 4 rows) revealed **Mat Newman's signature `"MAT"`** drawn in white inside the red side panel of every repeating fortress block!

## 4. Clipped Ground Shadow (`&1f02`)

`update_player_shadow` projects the player's current sprite (`sprite_player_odd` or `even`) straight down onto ground height `y = &90` (`&1f0b`). Before drawing solid colour `2` (black), `calculate_clipped_shadow_sprite_pixel_loop` (`&1f6b`) masks the shadow against existing screen pixels so it only fills **logical colour `0` (blue ground/sky)** — keeping the shadow cleanly *underneath* walls, turrets, and sprites rather than overwriting them.

## 5. Level Data Format & Complete Course Maps

Both levels use packed **4-byte records**: `(d, t, l, fy)`.

- **`d`**: Distance (in scroll ticks) since the previous checkpoint (`0x0a00` / `0x0c00` section start).
- **`t`**: Object type (`0` = panel run, `1` = fuel, `2` = turret, `3` = silo, `4` = electric wall, `5` = large wall, `6` = small wall, `8` = boss, `9` = fighter wave, `0xff` = checkpoint / end of level).
- **`l`**: Parameter (panel count for `t=0`, silo firing mode for `t=3` — `0` = tracks player, `&80+z` = always fires at `z`, `&c0+` = never fires — wall length for `t=6`, end-of-level flag for `t=0xff`).
- **`fy`**: Foreground Y position (sets both `world_min_x` and `world_z` via `&1ae6` / `&1bcc`).

Full machine-readable decoded records are in `data/levels.json`.

### Level 1 (`&0a00–&0bff`, 512 bytes, 10 sections, 962 ticks)

![Fortress Level 1 complete course map](../assets/level_1_map.png)

| Object | Count | Notes |
|---|---|---|
| Fuel tanks (`OBJECT_FUEL`) | 25 | Critical early/mid clusters along `fy = &0a` |
| Rocket silos (`OBJECT_SILO`) | 41 | Mix of tracking & fixed-`z` launchers |
| Gun turrets (`OBJECT_TURRET`) | 27 | Fire aimed diagonal shots |
| Fighter waves (`OBJECT_FIGHTER`) | 8 | Triggered starting section 4 |
| Large solid walls (`OBJECT_LARGE_WALL`) | 1 | Opening gate at top (`x:35..53, y:48..64`) |
| Electric force-field walls (`OBJECT_ELECTRIC_WALL`) | 2 | Blinking fence with central gate (`x:27..51, y:32..40`) |
| Small ground walls (`OBJECT_SMALL_WALL`) | 3 | Variable-length low barriers |
| Boss targets (`OBJECT_BOSS`) | 2 | Twin targets at end of section 9 (4 total HP) |
| Panel runs (`PANEL_RUN`) | 9 | Repeating deck/wall sections |

### Level 2 (`&0c00–&0e67`, 616 bytes, 10 sections, 1,069 ticks)

![Fortress Level 2 complete course map](../assets/level_2_map.png)

| Object | Count | Notes |
|---|---|---|
| Fuel tanks (`OBJECT_FUEL`) | 26 | Spread across tighter hazard corridors |
| Rocket silos (`OBJECT_SILO`) | 57 | Dense volleys (+39% vs Level 1) |
| Gun turrets (`OBJECT_TURRET`) | 31 | Denser crossfire |
| Fighter waves (`OBJECT_FIGHTER`) | 11 | Aggressive interception from section 3 onward |
| Large solid walls (`OBJECT_LARGE_WALL`) | 2 | Start of level + late section 8 |
| Electric force-field walls (`OBJECT_ELECTRIC_WALL`) | 1 | Section 5 mid-level choke |
| Small ground walls (`OBJECT_SMALL_WALL`) | 4 | Low ground barriers |
| Boss targets (`OBJECT_BOSS`) | 2 | Twin targets at end of section 9 |
| Panel runs (`PANEL_RUN`) | 10 | Repeating deck/wall sections |

## 6. Hidden-Row Mode 7 Screens (`data/screens.json`)

Unpacking the `addr | &04` bytes from `&4100`, `&4900`, and `&5100` reveals the three 40×25 Teletext screens:
- **Completion screen (`&4100`)**: `"Amcom's FORTRESS / Nice one!! / (NOW DO IT AGAIN!!) / (C) Matthew Newman 1983"` (with block-graphic ship/base art).
- **New high score screen (`&4900`)**: `"Amcom's FORTRESS / Congratulations / Your score is in the terrific ten! / Please type your name, then press RETURN."`
- **High score table (`&5100`)**: `"Amcom's FORTRESS / The terrific ten... / Press the SPACE bar or (FIRE) on joystick _1 to play."`
