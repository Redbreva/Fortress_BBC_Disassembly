# Comparison: BBC Micro *Fortress* vs Arcade *Zaxxon* vs C64 *Super Zaxxon*

This document cross-references **BBC Micro *Fortress* (PACE Software, 1983)** against:
1. **Sega Arcade *Zaxxon* (1982)** — hardware & system facts verified via MAME's `src/mame/sega/zaxxon.cpp` (`MASTER_CLOCK = 48.66 MHz`, Z80, `256×224`).
2. **Commodore 64 *Super Zaxxon* (1984)** — cartridge structure verified via `mikroman/ZAXXON` (`build_zaxxon_cart.asm` / `Zaxxon_info.asm`). *(Note: although the GitHub repo is named `ZAXXON`, its cartridge header and build script identify the ROM as **Super Zaxxon** — a 20 KB banked CRT at `$8000–$8FFF` mirrored at `$9000–$9FFF` plus two 8 KB banks at `$A000–$BFFF`.)*

## Compatibility Matrix

Status tags: **Confirmed Compatible** · **Modified** · **BBC-Specific** · **Omitted in Fortress**

| Feature | BBC Micro *Fortress* (1983) | Sega Arcade *Zaxxon* (1982) | C64 *Super Zaxxon* (1984) | Status |
|---|---|---|---|---|
| **CPU & Clock** | 6502 (2 MHz) | Zilog Z80 (3.04125 MHz, `48.66/16`) | 6510 (~1 MHz) | Platform diff |
| **Video Resolution & Colours** | MODE 1: 160×200 (CRTC `R9=3`), 4 colours (Blue/Red/Black/White) | `256×224` (`HB:0..256`, `VB:16..240`), 256-colour palette | VIC-II multicolour bitmap/charset, 16 colours | Modified |
| **Isometric Scrolling** | Software dual-buffer (`&0400`/`&0500`) + CRTC wrap (`&4000–&7fff`) | Hardware axonometric background tilemap (`&fff8–&fff9`, `&fffb`) | VIC-II banked charset/scrolling | **Confirmed Compatible** (concept) / **BBC-Specific** (technique) |
| **Hidden DRAM Refresh Hack** | `nop_cascade` (`&4004`) refreshes undisplayed DRAM rows | Not needed | Not needed | **BBC-Specific** |
| **Course Structure** | 2 fortress levels (`&0a00`, `&0c00`) looping with `difficulty = &0c` | Fortress 1 → Space → Fortress 2 → Zaxxon Boss | Tunnel/Fortress → Space → Fortress → Dragon Boss | **Modified** |
| **Space Sector** | Replaced by fighter waves flying over fortress | Dedicated open-space dogfight stage | Dedicated space stage | **Omitted in Fortress** |
| **Fuel Mechanic** | Max `60`, drains `1` per `3` ticks (constant!), refill `+12`/`+11` | Continuous drain; shooting fuel tanks refills; altitude HUD gauge | Continuous drain; shooting fuel tanks refills | **Confirmed Compatible** (drain rule simplified) |
| **Altitude Fuel Penalty** | **None** (`&3f6f` fixed at `3`) — only engine pitch changes | None (fuel drains at steady rate) | None | **Confirmed Compatible** *(corrects secondary sources)* |
| **Ground Shadow Depth Cue** | Player + fighter silhouettes clipped to colour `0` at `y=&90` (`&1f02`) | Solid shadow on ground plane + vertical altimeter gauge | Shadow + altimeter | **Confirmed Compatible** |
| **Solid Fortress Walls w/ Gates** | `OBJECT_LARGE_WALL` (`&85`, top opening `x:35..53, y:48..64`) | Fortress walls with fixed height/gap apertures | Walls/tunnel barriers | **Confirmed Compatible** |
| **Electric Force-Field Walls** | `OBJECT_ELECTRIC_WALL` (`&84`, blinking fence, opening `x:27..51, y:32..40`) | Electrified force-field gates | Force-field / barrier walls | **Confirmed Compatible** |
| **Enemies** | Turrets, Rocket Silos, Rockets, Fighters | Turrets, Radar, Rockets, Fuel, Enemy Fighters, Missiles | Turrets, Rockets, Fighters, Dragon | **Modified** (no radar dishes) |
| **Boss Encounter** | Twin `OBJECT_BOSS` targets (4 HP total -> 5,000 pts) | Zaxxon giant robot firing homing missiles | Dragon boss | **Modified** |
| **Scoring** | BCD: Rocket 100, Fuel 200, Turret/Silo 300, Fighter 750, Boss 5,000 | Varied by altitude/target (100–1,000, Boss bonus) | Arcade-style scoring | **Modified** |
| **Extra Life** | Single extra life at 10,000 (`&2a4c`, `&3f57`) | 10,000 or 20,000 via DIP switches | Standard bonus life | **Confirmed Compatible** |
| **Audio** | TI SN76489 PSG via System VIA (`&236a`), 6 synthesized SFX | Dedicated audio CPU + discrete/sample board (`&ff3c–&ff3f`) | MOS 6581 SID | Platform diff |
| **Colour Bank Switch** | Default Blue/Red/Black/White; random flash on death | Hardware register `&fffa` (`0`=standard, `1`=reddish) | Level palette shift | **Modified** |
| **Controls** | Rebindable BBC keys (`&30–&34`) or ADC analogue joystick (`&fec0`) | 4-way arcade flight stick + fire button | Digital joystick | **Confirmed Compatible** |
| **Distribution / Copy Protection** | Dual BASIC loaders (`FORTRESS`/`FORTRESS1`), REM backspaces, 3-stage ACIA stream | Arcade ROM chips (`0x0000–0x4fff`) | 20 KB banked `.crt` (`EXROM`/`GAME` low) | **BBC-Specific** |
| **Easter Eggs** | `"MAT"` signed inside `sprite_panel` (`&3300`) + `"The terrific ten"` | None in background tile | — | **BBC-Specific** |

## Notable Architecture Parallels & Divergences

1. **Both hardware designs dodge redrawing the whole diagonal screen every frame.**
   - Arcade *Zaxxon* stores an orthogonal background playfield and scrolls/skews it with an 11-bit hardware counter (`&fff8–&fff9`).
   - BBC *Fortress* achieves the visual equivalent in software using only two 256-byte edge strip buffers (`foreground_buffer` `&0400` and `background_buffer` `&0500`) fed into a CRTC-wrapped `&4000–&7fff` framebuffer.

2. **BBC *Fortress* trims *Zaxxon*'s Space sector & robot boss to fit in 32 KB.**
   - Total *Fortress* runtime code + sprites + both levels + 3 Mode 7 screens fits inside **20 KB** (`&0a00–&59ff`, leaving `&5a00–&7fff` for display/stack/buffers on a 32 KB BBC Micro Model B).
   - That budget explains why Mat Newman merged fighters directly over the fortress, used twin `OBJECT_BOSS` targets (4 HP) instead of a multi-part animated robot, and tucked all three Mode 7 UI screens inside the hidden half-rows of video RAM.

3. **Design Guidance for the Separate macOS `Fortress` Remake**
   - **BBC Micro Display Mode (`F12` off):** Use `data/palette.json`, `data/sprites.json`, `data/levels.json`, `data/constants.json`, and `data/audio.json` directly at a fixed **25 Hz** logic tick (smoothly rendered in Metal) for a faithful reproduction of Mat Newman's 1983 game — including the `"MAT"` wall panel!
   - **Hi-Res Display Mode (`F12` on):** Map 3D/HD Metal models, dynamic lighting, shadows, and HDR bloom **1:1** onto the exact BBC Level 1 & Level 2 coordinates, wall apertures, and fuel economy so both modes share identical gameplay timing and fairness.
   - **Optional Arcade-Parity Mode:** A future enhancement can optionally add a Space sector or animated Zaxxon-style robot boss while keeping authentic BBC *Fortress* as the default ruleset.
