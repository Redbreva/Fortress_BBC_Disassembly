# Memory Map — Fortress (BBC Micro, PACE 1983)

All addresses below refer to the **runtime** 64 KB BBC Micro memory map once the 3-stage tape loader finishes and `&5a00–&60ff` has been relocated to `&0a00–&10ff` (at `&123e`).

## 1. Zero Page (`&00–&ff`)

| Address | Label(s) | Purpose |
|---|---|---|
| `&00–&01` | `initial_level_data_address` | Saved level pointer for checkpoint respawn (reused as `block_address` by loader) |
| `&02` | `initial_player_lives` | Saved lives across restarts (starts at `3`) |
| `&03–&05` | `initial_score` | Saved 3-byte BCD score across checkpoints/levels |
| `&06` | `initial_reached_checkpoint` | Non-zero once at least one checkpoint has been passed |
| `&07` | `initial_suppress_extra_life` | Prevents awarding the 10,000-point extra life more than once |
| `&08` | `nop_cascade_frequency` | Reload period for DRAM refresh NOP cascade (`&ff` in game, `&27` on completion screen) |
| `&09` | `initial_boss_energy` | Boss hits remaining to finish level (`4`) |
| `&0a` | `initial_difficulty` | `0` on Levels 1–2; `&0c` (non-zero) on Level 3+ loop |
| `&10–&11` | `previous_irq1_vector` | Saved original `IRQ1V` (`&0204/&0205`) |
| `&12` | `sound_enabled` | Bitmask ANDed with SN76489 volume (`&0f` on / `&00` mute) |
| `&13` | `initial_sound_enabled` | Saved sound enable flag |
| `&14` | `level_data_base_address_high` | `&0a` (Level 1) or `&0c` (Level 2) |
| `&20` | `joystick_fire` | Non-zero when System VIA PB4 (`&10`) indicates fire pressed |
| `&21` | `keyboard_or_joystick` | Control mode flag |
| `&24` | `tmp_y` | Scratch register |
| `&30–&34` | `key_up`, `key_down`, `key_left`, `key_right`, `key_fire` | BBC internal key scan codes selected in `FORTRESS1` |
| `&50` | `distance_before_foreground` | Countdown before scrolling foreground updates start (`&40`) |
| `&51` | `distance_before_background` | Countdown before background updates start (`&28`) |
| `&52–&54` | `foreground_walls_*` | Active wall `width_remaining`, `foreground_y`, and `length` |
| `&5e` | `distance_before_large_wall` | Countdown triggering large wall foreground strips (`&25`) |
| `&6e–&82` | Scratch / routine parameters | Reused across plotting, collision, sound, and level helpers (`&70–&7a` heavily shared; `&7b–&7c` player sprite pointer; `&7d–&7f` active object/missile slot) |
| `&85–&86` | `level_data_address` | Pointer into current 4-byte record in `level_1_data` / `level_2_data` |
| `&89` | `game_speed` | Constant `2` |
| `&8b–&8d` | `rnd_state` | 24-bit LFSR/PRNG state (`rnd` at `&12c6`) |
| `&fc` | `irq_accumulator` | Saved `A` during `irq1_handler` |

## 2. Main Runtime Regions

| Range | Size | Segment / Contents |
|---|---|---|
| `&0400–&04ff` | 256 B | `foreground_buffer` (vertical strip buffer) |
| `&0500–&05ff` | 256 B | `background_buffer` (horizontal diagonal strip buffer) |
| `&0634–&0677` | — | Saved screen-under buffers (`player_shadow_buffer` `&0634`, `missile_buffers` `&0668`) |
| `&0678–&06ff` | — | `wall_explosion_buffers` |
| `&0700–&07ff` | 256 B | Runtime working buffers (cleared at `initialise_level`) |
| `&0800–&08ff` | 256 B | `first_enemy_missile_buffer` (`&0800`), OS/name input block (`&08fd` offset) |
| `&0900–&09ff` | 256 B | `background_wall_parts_*` (`&0900–&0969`), `large_wall_updates_remaining` (`&0974`), active panel state (`&0980–&0988`) |
| **`&0a00–&0bff`** | **512 B** | **`level_1_data`** (relocated from `&5a00`) — 10 sections, 962 ticks |
| **`&0c00–&0e67`** | **616 B** | **`level_2_data`** (relocated from `&5c00`) — 10 sections, 1,069 ticks |
| `&0e68–&0edb` | 116 B | Joystick/movement polling (`check_joystick`, `check_for_movement`) |
| `&0ede–&0eeb` | 14 B | `completion_screen_video_register_data` (MODE 7 CRTC R0–R13) *(Note: upstream L4588 misprints `&0ee2` as `&0ee0`)* |
| `&0eec–&0eff` | 20 B | `game_video_register_data` (MODE 1 CRTC R0–R9 pairs, `R9=&03`) |
| `&0f00–&10ff` | 512 B | High-score detection, entry, display (`check_for_high_score`, `high_score_screen`) |
| `&1100–&1fff` | 3,840 B | Core engine loaded by stream stages 2 & 3 (`irq1_handler`, `initialise_level`, `start_game`, `main_game_loop`, scrolling, wall/panel builders, player movement, sprite blit, shadow, start of collision) |
| `&1f90–&1fff` | 112 B | Verified **byte-for-byte identical** overlap between `stream_1100_1fff` and `main_game_1f90_3fff` |
| `&1ff7–&2faa` | 4,020 B | Collisions, missiles, explosions, palette & SN76489 sound engine, silos/rockets, turrets, enemy missiles, electric fence, fuel, BCD scoring, HUD, fighter AI, completion screen |
| `&2fb0–&3d06` | 3,415 B | Sprites, `digit_sprites`, `sprite_panel` (`&3300–&38af`), wall parts tables (`&38b0`, `&3918`) |
| `&3d10–&3dc3` | 180 B | Default `high_scores` table (10 × 18 bytes: 3B BCD LE + 15B ASCII) |
| `&3de8–&3dff` | 24 B | `real_entry_point` (installs jump vector, resets ACIA, copies key codes) |
| `&3e00–&3f92` | 403 B | Runtime entity arrays (`objects_*`, `player_*`, `missiles_*`, `explosions_*`, sound states, `score`, `player_lives`, `player_fuel`, `fighter_*`, `boss_energy`, `electric_fence_*`, `difficulty`, ADC) |
| `&3f93–&3fff` | 109 B | Unused zero padding |
| **`&4000–&59ff`** | **6,656 B** | **Hidden-row DRAM data & Mode 7 screens**: `nop_cascade` (`&4004`), `completion_screen_data` (`&4100`), `new_high_score_screen_data` (`&4900`), `high_scores_screen_data` (`&5100`), plus source-code fragments in unused slack (`&3d09`, `&3dc5`, `&4080+`, `&59xx`) |

## 3. BBC Micro Hardware Registers Used

| Address | Chip | Usage in *Fortress* |
|---|---|---|
| `&FE00` / `&FE01` | 6845 CRTC | Address/data registers for MODE 1 `R9=3` trick, MODE 7 switch, and hardware screen start scrolling (`R12`/`R13`) |
| `&FE08` | 6850 ACIA | Cassette stream loader control/status (used in loader stages 1–3 only) |
| `&FE20` | Video ULA Control | Switched to `&0a` for MODE 7 completion/high-score screens |
| `&FE21` | Video ULA Palette | Written by `set_palette` (`&2355`, EOR `&07` applied to colour bits) |
| `&FE40` | System VIA Port B | Addressable latch (`B4=0` scroll base `&4000`, `B5=0`, Caps/Shift Lock LED flash on player death), keyboard auto-scan (`&0b`), SN76489 write strobe (`&00`/`&08`), joystick fire button (`&10`) |
| `&FE43` | System VIA DDRA | Set to `&ff` (output) before writing to SN76489 sound chip |
| `&FE4F` | System VIA ORA | Sound chip 8-bit data bus |
| `&FEC0–&FEC3` | µPD7002 ADC | Analogue joystick axis conversion polling (`check_joystick` at `&0e68`) |
