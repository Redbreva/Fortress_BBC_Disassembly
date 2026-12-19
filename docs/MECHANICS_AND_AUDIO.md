# Mechanics & Audio — Fortress (BBC Micro, PACE 1983)

Every constant and rule below is verified directly against the 6502 disassembly (`disassembly/fortress_annotated.asm`) and exported to `data/constants.json` and `data/audio.json`.

## 1. Player Movement & Bounds (`move_player`, `&1d03`)

- **Start position**: `player_x = &15` (21), `player_y = &98` (152).
- **Horizontal bounds**: `&15 <= player_x < &46` (21..69), step **`±2` per tick**.
- **Vertical (altitude) bounds**: `&98 <= player_y < &c8` (152..199), step **`±3` per tick**.
- **Sub-byte alignment**: `update_player` (`&1d5a`) toggles between `sprite_player_odd` (`&3980`) and `sprite_player_even` (`&39e8`) based on `(player_x & 2)`.
- **Out-of-fuel dive (`&1cf2`)**: When `player_fuel == 0`, controls lock out and the ship descends by `-3` per tick down to `y = &90` (ground), raising `background_sound_frequency` (`&3f40`) to pitch the engine whine.
- **Controls**: Rebindable BBC keyboard keys (`&30–&34`) or analogue joystick polled via µPD7002 ADC (`&FEC0`) with fire on System VIA PB4 (`&FE40` bit 4).

## 2. Fuel Economy (`update_fuel`, `&29a3`)

| Parameter | Value | Address |
|---|---|---|
| Starting / max fuel | `&3c` (**60**) | `&1327` / `&22aa` |
| Drain interval | Every **3** ticks (`-1` fuel) | `&132c` (`&3f6f = &03`) |
| Crash threshold | `< 4` snaps directly to `0` | `&29b9` |
| Low-fuel warning trigger | `player_fuel <= &10` (**16**) | `&29c2` |
| Refill (Levels 1–2, `difficulty == 0`) | **+12** fuel per tank | `&229d` |
| Refill (Level 3+, `difficulty != 0`) | **+11** fuel per tank | `&22a4` |
| Fuel bar HUD | 14 segments × 4 pixels at `(&68, &3b)` | `&29d3` |

> **Fact-check vs secondary reviews:** Several retro-game summaries (including Wikipedia) claim that flying at higher altitudes drains fuel faster in *Fortress*. **The 6502 code proves this is false**: `player_fuel_drain_maximum_cooldown` (`&3f6f`) is set to `3` once at `&132e` and never modified anywhere in the game. Altitude changes *do* modulate the background engine tone (`&3f40`).

## 3. Collision Detection & Wall Apertures

All player/object collisions are checked in `check_for_player_collision_with_objects` (`&1ff7`):

- **Standard solid objects (`type` bit 7 clear)**: Fuel (`1`), Turret (`2`), Silo (`3`), Small wall (`6`), Rocket (`7`), Boss (`8`), Fighter (`9`) — colliding kills the player.
- **Pass-through walls (`type` bit 7 set)**:
  - **Large wall (`&85`, `&1c18`)**: Solid barrier spanning the corridor at `z = &29`. You must fly **inside** the top opening: `x ∈ [&23, &35]`, `y ∈ [&30, &40]`.
  - **Electric force-field wall (`&84`, `&1c43`)**: Blinking fence at `z = &29` with central opening `x ∈ [&1b, &33]`, `y ∈ [&20, &28]`.
  - *Unused code note (`&1c77`)*: Dead code exists for an optional second upper electric-wall opening (`x ∈ [&1b, &4b]`, `y ∈ [&30, &40]`), never reached because level data always sets byte 2 to `1`.

## 4. Enemy & Boss Behaviour

- **Gun Turrets (`OBJECT_TURRET`, `2`)**: Fire aimed diagonal energy bolts (`enemy_missiles_*`) toward the player's screen coordinates.
- **Rocket Silos (`OBJECT_SILO`, `3`)**: Launch vertical rockets (`sprite_rocket_one/two`). Level byte `l` controls launch trigger: `0` = tracks player position, `&80 + z` = always fires at `z`, `&c0+` = dummy/never fires.
- **Enemy Fighters (`OBJECT_FIGHTER`, `9`)**: Homing interceptors spawned by wave records; display their own ground shadow (`&3f7b/&3f7c`), fire shots, and explode for 750 points.
- **Boss Targets (`OBJECT_BOSS`, `8`)**: Two boss objects appear near the end of each level. `boss_energy` (`&3f81`) starts at **`4`** hits (`&134b`). Destroying the boss awards **5,000 points** and triggers `completion_screen` (`&2f36`).

## 5. Scoring, Lives & Difficulty Scaling

Scoring (`add_XY_to_score`, `&2a31`) uses 3-byte little-endian **BCD** (`SED`):

| Target | Points (BCD) | Address |
|---|---|---|
| Rocket (in flight) | **100** | `&2457` |
| Fuel tank | **200** (+12 or +11 fuel) | `&22b3` |
| Gun turret | **300** | `&2297` |
| Rocket silo | **300** | `&2297` |
| Enemy fighter | **750** | `&2f2f` |
| Boss (destroyed) | **5,000** | `&228e` |

- **Starting lives**: `3` (`&1347`).
- **Extra life**: Awarded **once only** at **10,000 points** (gated by `suppress_extra_life` at `&3f57`).
- **Difficulty loop (`&2f93`)**: After clearing Level 2 (`&0c00`), `initial_difficulty` (`&0a`) is set to `&0c` (non-zero) and gameplay wraps back to Level 1 data (`&0a00`). With `difficulty != 0`, fuel tank refill drops from `12` to `11` (`&229f`) and enemy firing/aggression tightens (`&286a`, `&28e5`, `&2dc7`, `&2df8`).
- **Default high scores (`&3d10`)**: 10 entries alternating `"Amcom"` and `"Mat Newman"` from `10,000` down to `1,000`.

## 6. SN76489 Sound Engine

*Fortress* drives the BBC Micro's Texas Instruments **SN76489** PSG directly via System VIA (`write_to_sound_chip` at `&236a`, bypassing OS `SOUND` calls for speed).

- `set_sound_channel_volume` (`&2384`): Called with `X = 3 - channel`, `A = 0..15` (ANDed with `sound_enabled` at `&12`, inverted to attenuation `15 - A`).
- `set_sound_channel_frequency` (`&239a`): Called with `X = 3 - channel`, `A = 8-bit divider`.

| Effect | Channel(s) | Handler | Behaviour |
|---|---|---|---|
| **Background engine** | Tone ch. 1 + vol ch. 0 | `&2491` | Continuous hum; pitch (`&3f40`, default `&11`) falls when climbing and rises when descending / out of fuel |
| **Firing laser** | ch. 2 | `&255a` | Sweeping pitch `0x80 - duration`, `duration -= 2` every 2 ticks, volume decays every 8th duration bit |
| **Explosion** | Tone ch. 1 + vol ch. 0 | `&25a7` | Starts freq `15` / vol `15` / cooldown `3`; drops freq by `1`, then vol by `3` until silent |
| **Low-fuel warning** | ch. 3 | `&24b8` | Fixed freq `20`, duration `15`, cooldown `3` while `fuel <= 16` |
| **Death sweep** | Tone ch. 1 + vol ch. 0 | `&24db` | Increments freq by `1` every 3 ticks while fading volume every 4th step |
| **Electric fence** | ch. 3 | `&2512` | Warbling buzz toggling delta via `EOR #&fe` every 10 updates |
