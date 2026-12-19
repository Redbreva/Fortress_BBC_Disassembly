# Fortress (BBC Micro, PACE 1983) — Annotated Disassembly, Technical Reference & Asset Pipeline

A complete reverse-engineering reference and data-extraction pipeline for **Fortress** — Mat Newman / Amcom's 1983 BBC Micro Model B isometric shoot-'em-up (published by PACE Software), widely known as the BBC Micro's unofficial conversion of Sega's arcade classic **Zaxxon** (1982).

This standalone repository serves two purposes:
1. A clean, documented community resource for anyone studying **Fortress (BBC Micro)** or **Zaxxon-style** isometric 8-bit game engines.
2. The authoritative reference and machine-readable data source (`data/*.json`) for the separate native macOS remake repository (`Fortress`).

> **Discoverability note:** Looking for a **BBC Micro Zaxxon** disassembly, sprite dump, or level map? Sega never officially released *Zaxxon* for the BBC Micro — **Fortress** (PACE, 1983) is the BBC Micro *Zaxxon*. This repo cross-references both **Sega Arcade *Zaxxon* (1982)** and **Commodore 64 *Super Zaxxon* (1984)**.

---

## Visual Previews (Extracted Directly From Code)

### Decoded BBC Micro MODE 1 Sprite Sheet (`&2fb0–&3d06`)
![Fortress decoded MODE 1 sprite sheet](assets/sprite_sheet.png)

### Repeating Fortress Panel — With Mat Newman's `"MAT"` Signature (`&3300–&38af`)
![Fortress sprite_panel showing MAT signature](assets/panel.png)

### Complete Level 1 Course Map (`&0a00–&0bff`, 10 sections, 962 ticks)
![Fortress Level 1 complete course map](assets/level_1_map.png)

---

## Repository Layout

```text
Fortress_BBC_Disassembly/
├── upstream/
│   └── fortress-disassembly.txt    # Unmodified Level 7 human-authored disassembly
├── disassembly/
│   └── fortress_annotated.asm      # Cross-referenced disassembly ([ZAXXON-ARCADE]/[ZAXXON-C64]/[MAC-PORT])
├── tools/
│   ├── parse_fortress.py           # Parses all 9 segments, verifies &1f90-&1fff overlap & SHA-256
│   ├── extract_all.py              # Pure-stdlib extractor -> data/*.json + assets/**/*.png
│   └── annotate_disassembly.py     # Reproducibly generates disassembly/fortress_annotated.asm
├── data/
│   ├── manifest.json               # Segment bounds, byte counts, SHA-256 checksums
│   ├── palette.json                # MODE 1 palette + CRTC R9=3 / MODE 7 register tables
│   ├── sprites.json                # All 34 decoded sprite bitmaps (logical indices 0..3)
│   ├── levels.json                 # Complete decoded Level 1 & Level 2 records
│   ├── constants.json              # Verified bounds, fuel, collision, scoring, boss, high scores
│   ├── audio.json                  # TI SN76489 sound engine & 6 SFX specs
│   └── screens.json                # 3 MODE 7 screens extracted from hidden rows (&4100, &4900, &5100)
├── assets/
│   ├── sprite_sheet.png            # Labelled contact sheet of all MODE 1 sprites
│   ├── panel.png                   # Fortress panel bitmap + 'MAT' signature Easter egg
│   ├── level_1_map.png             # Complete Level 1 schematic map
│   ├── level_2_map.png             # Complete Level 2 schematic map
│   └── sprites/*.png               # Individual 4× upscaled RGBA PNG sprites (colour 0 transparent)
└── docs/
    ├── ARCHITECTURE.md             # CRTC R9=3 trick, DRAM NOP cascade, dual-buffer scrolling, loader
    ├── MEMORY_MAP.md               # Zero page, relocated &0a00-&10ff, runtime RAM, hardware registers
    ├── GRAPHICS_AND_LEVELS.md      # MODE 1 encoding, ground shadow, sprites, levels, Mode 7 screens
    ├── MECHANICS_AND_AUDIO.md      # Movement, fuel (code-verified!), collisions, AI, scoring, SN76489
    └── ZAXXON_COMPARISON.md        # BBC Fortress vs Sega Arcade Zaxxon vs C64 Super Zaxxon matrix
```

---

## Quickstart & Verification

All tools use **Python 3 standard library only** (zero `pip` dependencies):

```zsh
# 1. Verify all 9 segments, contiguity, SHA-256 hashes, and &1f90-&1fff identity
python3 tools/parse_fortress.py --verify

# 2. Extract all JSON data tables, sprite PNGs, contact sheet, panel, and level maps
python3 tools/extract_all.py

# 3. Regenerate the cross-referenced disassembly
python3 tools/annotate_disassembly.py
```

Key verification results:
- All **9** memory segments parse contiguously with zero silent overwrites (handling 1 documented upstream typo at L4588: `&0ee0` → `&0ee2` for CRTC R4).
- `&1f90–&1fff` (112 bytes) is **byte-for-byte identical** between `main_game_1f90_3fff` and `stream_1100_1fff`.
- Unified runtime image `&0a00–&59ff` (20,480 bytes): `SHA-256 109efed3c5a6a2fa0cf2a88b0a1350cb5d252362b4043e74f21b72ec80bc33b1`.
- Notable discovery: secondary sources claim higher altitude increases fuel burn in *Fortress*, but `player_fuel_drain_maximum_cooldown` (`&3f6f`) is fixed at `3` everywhere in the 6502 code (`&132c`) — altitude only shifts the engine hum pitch (`&3f40`).

---

## Consuming This Repo From the macOS `Fortress` Game

The separate macOS Swift/Metal `Fortress` game reads directly from `data/`:
- `palette.json` → exact BBC Micro MODE 1 display palette (`0=blue`, `1=red`, `2=black`, `3=white`).
- `sprites.json` → pixel-exact retro sprites (and reference proportions for Hi-Res 3D/vector art).
- `levels.json` → exact Level 1 (`962` ticks) and Level 2 (`1,069` ticks) courses, checkpoints, walls, and boss positions.
- `constants.json` → authentic 25 Hz timing, fuel economy, wall apertures, BCD scoring, extra life, and high-score defaults.
- `audio.json` → SN76489 channel envelopes for the synth engine.

---

## Credits & Legal Notice

- **Original game:** *Fortress* (1983), written by **Mat Newman** (**Amcom**), published by **PACE Software**. Inspired by Sega's *Zaxxon* (1982).
- **Upstream disassembly:** **Level 7** (`https://www.level7.org.uk/miscellany/fortress-disassembly.txt`), preserved unmodified in `upstream/fortress-disassembly.txt`. Verbatim reuse notice from Level 7:
  > "The author of this disassembly imposes no additional copyright restrictions beyond those already present on the game itself. It is provided for educational purposes only, and it is hoped that the original authors will accept it in the good faith it was intended - as a tribute to their skills."
- **Cross-references (not bundled):**
  - Sega *Zaxxon* arcade hardware specs via **MAME** (`src/mame/sega/zaxxon.cpp`, BSD-3-Clause).
  - Commodore 64 *Super Zaxxon* cartridge structure via **`mikroman/ZAXXON`** on GitHub.
  - No raw Sega arcade ROM dumps or Commodore 64 ROM dumps are committed to this repository.
