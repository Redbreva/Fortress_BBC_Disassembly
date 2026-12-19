# Architecture — Fortress (BBC Micro, PACE 1983)

**Fortress** (written by Mat Newman / Amcom, published by PACE Software in 1983) is an isometric scrolling shooter for the BBC Micro Model B inspired by Sega's *Zaxxon* (1982). This document describes how the 6502 engine achieves smooth diagonal scrolling, pseudo-3D layering, and hidden screen storage on a 2 MHz 8-bit machine with no hardware scroll tilt or sprites.

## 1. The CRTC `R9 = 3` Half-Row Trick

The BBC Micro's MODE 1 bitmap screen normally occupies `&4000–&7fff` (16 KB, organized as 8-byte character columns where each byte holds 4 interleaved 2-bit pixels).

In `game_video_register_data` (`&0eec`), *Fortress* reprograms the 6845 CRTC:

| Register | Value | Meaning |
|---|---|---|
| `R0` | `&3f` | Horizontal total |
| `R1` | `&28` | 40 characters displayed per line (160 MODE 1 pixels) |
| `R2` | `&31` | Horizontal sync position |
| `R3` | `&14` | Sync width |
| `R4` | `&4c` | Vertical total |
| `R5` | `&00` | Vertical total adjust |
| `R6` | `&32` | 50 vertical character rows displayed |
| `R7` | `&41` | Vertical sync position |
| `R8` | `&00` | Interlace and delay |
| **`R9`** | **`&03`** | **4 scan lines per character group (rows 0–3 only)** |

Setting `R9 = 3` tells the CRTC to display only the **first 4 bytes** of every 8-byte character cell. The remaining 4 bytes (`addr | &04`) are invisible — halving video bandwidth and freeing 8 KB interleaved inside `&4000–&7fff`.

*Fortress* puts those hidden bytes to work:
- `&4000+`: `nop_cascade` (`&4004`, `&400c`, `&4014`, …) — DRAM refresh routine.
- `&4100+`: `completion_screen_data` (MODE 7, 40×25, 1,024 bytes packed at `addr | &04`).
- `&4900+`: `new_high_score_screen_data` (MODE 7, 40×25).
- `&5100+`: `high_scores_screen_data` (MODE 7, 40×25).

### Why the `nop_cascade` Exists

Because the CRTC never scans rows 4–7, 12–15, …, 124–127 of the 64 KB DRAM, the memory rows storing the hidden data would decay and corrupt! To prevent this, `irq1_handler` (`&1133`) periodically jumps into `nop_cascade` (`&4004`), a chain of `NOP` + `JMP` instructions stepping through the undisplayed 8-byte slots so the CPU's own instruction fetches refresh those DRAM rows. During gameplay `nop_cascade_frequency` (`&08`) is `&ff` (less frequent); on the completion screen (`&2f36`) it is lowered to `&27` (more frequent).

## 2. Dual-Buffer Diagonal Scrolling

Rather than redrawing the entire isometric playfield every frame, *Fortress* maintains two small edge-entry strip buffers:

- **`foreground_buffer` (`&0400`)**: A vertical strip copied onto the **right edge** of the wrapped CRTC screen as the view advances.
- **`background_buffer` (`&0500`)**: A horizontal strip copied onto the **top edge** of the wrapped CRTC screen, masked diagonally along the top-right-to-bottom-left boundary (`inverse_top_right_to_bottom_left_edge` at `&150e`).

As `scroll_screen_start_address` (`&1451`) wraps `screen_start_address` (`&3f08/&3f09`) backwards through `&4000–&7fff` (with System VIA addressable latch `B4=0` at `&118e`), the entire fortress slides diagonally down-left while new wall strips, deck panels, fuel tanks, turrets, silos, and bosses feed smoothly in from the two edge buffers.

### Coordinate Spaces

Verbatim from Level 7's analysis:

```text
       world          screen         foreground      background
    y+  x-  z+          y+               y-
     |   \ /             |                |
     |    x         x- --x-- x+           x          x+ --x-- x-
     |   / \             |                |
    y-  z-  x+          y-               y+
```

World-to-screen conversion uses `calculate_screen_address` (`&125f`) with wrap-around checks (`BPL skip_wraparound; SBC #&3f`) whenever the high byte reaches `&80`.

## 3. Main Loop & Pacing

`start_game` (`&133b`) wipes zero page `&00–&0f`, sets `initial_player_lives = 3`, `initial_boss_energy = 4`, selects `level_1_data` (`&0a00`), and calls `start_level` (`&1352`).

`main_game_loop` (`&1392`) runs at **2 VSYNCs per tick (~25 Hz on 50 Hz PAL BBC Micro)**:

```text
main_game_loop (&1392):
  1. prepare_foreground (&14b1)
  2. prepare_background (&1516)
  3. if distance_before_foreground == 0: update_world (&1b81)
  4. wait_for_vsync (&12e0)          # VSYNC #1
  5. consider_updating_foreground_part_of_large_wall (&16cb)
  6. consider_updating_background_part_of_large_wall (&17f3)
  7. consider_updating_electric_fence (&291f)
  8. wait_for_vsync (&12e0)          # VSYNC #2
  9. reset vsync_counter (&3f55)
 10. poll controls, player, missiles, enemies, collisions, fuel, HUD, sounds
```

## 4. State Flow & Completion Loop

```text
FORTRESS (BASIC) -> FORTRESS1 (BASIC, Bad Program break trap)
    -> 3-stage tape stream loader (&6100 -> &7000 -> &6e00)
    -> real_entry_point (&3de8) -> relocates &5a00-&60ff to &0a00-&10ff
    -> high_score_screen (&1014, MODE 7) -> Space / Joystick Fire
    -> start_game (&133b, Level 1 at &0a00, difficulty = 0)
    -> completion_screen (&2f36, MODE 7 "Nice one!!")
    -> Level 2 at &0c00, difficulty = 0
    -> completion_screen (&2f36, MODE 7)
    -> Level 1 at &0a00, difficulty = &0c (harder loop, repeats forever)
    -> on 0 lives -> check_for_high_score (&0f00) -> high_score_screen (&1014)
```

## 5. Multi-Stage Tape Loader & Protection

1. **`FORTRESS` (`&1500`)**: Displays an Amcom MODE 7 loading screen and installs a BREAK handler (`&196b`) so that when `FORTRESS1` fails, execution redirects into the loader.
2. **`FORTRESS1` (`&6800`)**: Uses embedded backspace characters inside a `REM` statement (`360REM...` at `&6e26`) to obscure inspection, lets the user pick keyboard/joystick keys, then intentionally triggers a `Bad Program` error to invoke the break handler.
3. **Stream loaders**:
   - Stage 1 (`&6100–&62ff`): Reads `&7000–&717f` from cassette ACIA (`&FE08`).
   - Stage 2 (`&7000–&717f`): Reads `&1100–&17ff` and `&6e00–&6f7f`, overwrites the stack return address (`&01fe–&01ff`) to enter Stage 3.
   - Stage 3 (`&6e00–&6f7f`): Reads `&1800–&1fff`, overwrites `&01fe–&01ff` to jump to `real_entry_point` (`&3de8`).

For verification of all reconstructed segment bounds and SHA-256 hashes, run `python3 tools/parse_fortress.py --verify`.
