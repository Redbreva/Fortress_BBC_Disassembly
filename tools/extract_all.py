#!/usr/bin/env python3
"""
Extract all data tables, sprites, palette, audio specs, Mode 7 screens, and
decoded Level 1 / Level 2 maps from the reconstructed Fortress (BBC Micro,
PACE 1983) runtime memory image.

Zero external dependencies (Python 3 standard library only).

Outputs:
    data/manifest.json
    data/palette.json
    data/sprites.json
    data/levels.json
    data/constants.json
    data/audio.json
    data/screens.json
    assets/sprites/<name>.png   (4x upscaled, RGBA with colour 0 transparent for foreground sprites)
    assets/sprite_sheet.png     (labelled composite sheet over exact BBC Blue sky)
    assets/panel.png            (fortress panel strip sheet + isometric preview)
    assets/level_1_map.png      (complete Level 1 schematic map)
    assets/level_2_map.png      (complete Level 2 schematic map)
"""

from __future__ import annotations

import json
import struct
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_fortress import REPO_ROOT, load_runtime_memory

DATA_DIR = REPO_ROOT / "data"
ASSETS_DIR = REPO_ROOT / "assets"
SPRITES_DIR = ASSETS_DIR / "sprites"

# Exact BBC Micro MODE 1 palette confirmed at &1193, &149d, and &2c2d.
# Note: set_palette (&2355) EORs with &07 before writing &FE21.
BBC_PALETTE_RGBA: Dict[int, Tuple[int, int, int, int]] = {
    0: (0, 0, 255, 255),      # Blue   (&04 -> logical 0, physical 4) — sky / transparent key
    1: (255, 0, 0, 255),      # Red    (&21 -> logical 1, physical 1) — walls / enemies / fuel empty
    2: (0, 0, 0, 255),        # Black  (&80 -> logical 2, physical 0) — outlines / shadows
    3: (255, 255, 255, 255),  # White  (&a7 -> logical 3, physical 7) — ship / highlights / fuel full
}

BBC_PALETTE_NAMES = {0: "blue", 1: "red", 2: "black", 3: "white"}

OBJECT_TYPES = {
    0x00: "PANEL_RUN",
    0x01: "OBJECT_FUEL",
    0x02: "OBJECT_TURRET",
    0x03: "OBJECT_SILO",
    0x04: "OBJECT_ELECTRIC_WALL",
    0x05: "OBJECT_LARGE_WALL",
    0x06: "OBJECT_SMALL_WALL",
    0x07: "OBJECT_ROCKET",
    0x08: "OBJECT_BOSS",
    0x09: "OBJECT_FIGHTER",
    0xFF: "CHECKPOINT_OR_END",
}

# Tiny 5x7 uppercase/symbol bitmap font for crisp PNG labels (no external fonts).
FONT_5X7: Dict[str, List[str]] = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#..##", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#...#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#..##", "#.#.#", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "4": ["#...#", "#...#", "#...#", "#####", "....#", "....#", "....#"],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    "_": [".....", ".....", ".....", ".....", ".....", ".....", "#####"],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    ":": [".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", "..#..", "..#.."],
    ",": [".....", ".....", ".....", ".....", "..#..", "..#..", ".#..."],
    "&": [".##..", "#..#.", ".##..", ".#.#.", "#..#.", "#..#.", ".##.#"],
    "(": ["...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."],
    ")": [".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."],
    "/": ["....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."],
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    "=": [".....", ".....", "#####", ".....", "#####", ".....", "....."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
}


def write_png_rgba(path: Path, width: int, height: int, pixels: bytearray) -> None:
    """Write an 8-bit RGBA PNG using Python stdlib only."""
    assert len(pixels) == width * height * 4
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)  # filter type 0 (None)
        raw.extend(pixels[y * stride : (y + 1) * stride])

    def chunk(ctype: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + ctype
            + data
            + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


class Canvas:
    """Simple RGBA drawing buffer for contact sheets and level maps."""

    def __init__(self, width: int, height: int, bg: Tuple[int, int, int, int] = (20, 24, 34, 255)) -> None:
        self.width = width
        self.height = height
        self.buf = bytearray(bg * (width * height))

    def set_px(self, x: int, y: int, rgba: Tuple[int, int, int, int]) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            i = (y * self.width + x) * 4
            if rgba[3] == 255:
                self.buf[i : i + 4] = rgba
            elif rgba[3] > 0:
                a = rgba[3] / 255.0
                inv = 1.0 - a
                self.buf[i] = int(rgba[0] * a + self.buf[i] * inv)
                self.buf[i + 1] = int(rgba[1] * a + self.buf[i + 1] * inv)
                self.buf[i + 2] = int(rgba[2] * a + self.buf[i + 2] * inv)
                self.buf[i + 3] = 255

    def rect(self, x: int, y: int, w: int, h: int, rgba: Tuple[int, int, int, int]) -> None:
        x0, x1 = max(0, x), min(self.width, x + w)
        y0, y1 = max(0, y), min(self.height, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        if rgba[3] == 255:
            row = bytes(rgba) * (x1 - x0)
            for yy in range(y0, y1):
                i = (yy * self.width + x0) * 4
                self.buf[i : i + len(row)] = row
        else:
            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    self.set_px(xx, yy, rgba)

    def rect_outline(self, x: int, y: int, w: int, h: int, rgba: Tuple[int, int, int, int]) -> None:
        self.rect(x, y, w, 1, rgba)
        self.rect(x, y + h - 1, w, 1, rgba)
        self.rect(x, y, 1, h, rgba)
        self.rect(x + w - 1, y, 1, h, rgba)

    def line(self, x0: int, y0: int, x1: int, y1: int, rgba: Tuple[int, int, int, int]) -> None:
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.set_px(x0, y0, rgba)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def text(self, x: int, y: int, s: str, rgba: Tuple[int, int, int, int] = (235, 240, 250, 255), scale: int = 1) -> None:
        cx = x
        for ch in s.upper():
            glyph = FONT_5X7.get(ch, FONT_5X7[" "])
            for ry, row in enumerate(glyph):
                for rx, c in enumerate(row):
                    if c == "#":
                        self.rect(cx + rx * scale, y + ry * scale, scale, scale, rgba)
            cx += 6 * scale

    def blit_indices(
        self,
        x: int,
        y: int,
        grid: Sequence[Sequence[int]],
        scale_x: int = 4,
        scale_y: int = 4,
        transparent_zero: bool = False,
    ) -> None:
        for ry, row in enumerate(grid):
            for rx, idx in enumerate(row):
                if transparent_zero and idx == 0:
                    continue
                self.rect(x + rx * scale_x, y + ry * scale_y, scale_x, scale_y, BBC_PALETTE_RGBA[idx])

    def save(self, path: Path) -> None:
        write_png_rgba(path, self.width, self.height, self.buf)


def decode_mode1_byte(b: int) -> List[int]:
    """Decode one BBC Micro MODE 1 byte into 4 logical colour indices (0..3).

    Verified from plot_masked_sprite (&1e41) and plot_shadow_pixel_loop (&1f92):
        BIT &160d (#&88) tests bit 7 and bit 3 of the shifted byte.
    Pixel 0 (leftmost) = ((b>>7)&1)*2 + ((b>>3)&1).
    """
    return [
        (((b >> 7) & 1) << 1) | ((b >> 3) & 1),
        (((b >> 6) & 1) << 1) | ((b >> 2) & 1),
        (((b >> 5) & 1) << 1) | ((b >> 1) & 1),
        (((b >> 4) & 1) << 1) | ((b >> 0) & 1),
    ]


def decode_col_major(mem: bytearray, addr: int, width_bytes: int, height_rows: int) -> List[List[int]]:
    """Decode a column-major BBC MODE 1 sprite (plot_sprite / plot_masked_sprite format)."""
    grid = [[0] * (width_bytes * 4) for _ in range(height_rows)]
    for col in range(width_bytes):
        base = addr + col * height_rows
        for row in range(height_rows):
            pxs = decode_mode1_byte(mem[base + row])
            for k, v in enumerate(pxs):
                grid[row][col * 4 + k] = v
    return grid


def decode_bg_strips(
    mem: bytearray,
    addr: int,
    strip_count: int,
    width_bytes: int,
    rows_per_strip: int = 4,
) -> List[List[List[int]]]:
    """Decode background-buffer strips (row-major within each 4-row strip)."""
    strips: List[List[List[int]]] = []
    strip_size = width_bytes * rows_per_strip
    for s in range(strip_count):
        base = addr + s * strip_size
        strip_grid: List[List[int]] = []
        for r in range(rows_per_strip):
            row_px: List[int] = []
            for c in range(width_bytes):
                row_px.extend(decode_mode1_byte(mem[base + r * width_bytes + c]))
            strip_grid.append(row_px)
        strips.append(strip_grid)
    return strips


def render_sprite_png(path: Path, grid: Sequence[Sequence[int]], scale: int = 4, transparent_zero: bool = True) -> None:
    h = len(grid)
    w = len(grid[0]) if h else 0
    cv = Canvas(w * scale, h * scale, bg=(0, 0, 0, 0) if transparent_zero else BBC_PALETTE_RGBA[0])
    cv.blit_indices(0, 0, grid, scale_x=scale, scale_y=scale, transparent_zero=transparent_zero)
    cv.save(path)


def extract_palette(mem: bytearray) -> dict:
    # CRTC tables in relocated segment (&0ede, &0eec)
    comp_names = [
        "R0_htotal", "R1_hdisp", "R2_hsync", "R3_sync_w", "R4_vtotal",
        "R5_vadj", "R6_vdisp", "R7_vsync", "R8_interlace", "R9_scanlines",
        "R10_cursor_start", "R11_cursor_end", "R12_start_hi", "R13_start_lo",
    ]
    comp_crtc = {name: f"0x{mem[0x0EDE + i]:02x}" for i, name in enumerate(comp_names)}
    game_crtc = {
        f"R{mem[0x0EEC + i * 2 + 1]}": f"0x{mem[0x0EEC + i * 2]:02x}"
        for i in range(10)
    }
    return {
        "mode": 1,
        "notes": (
            "Gameplay uses BBC Micro MODE 1 (4 colours, 4 pixels/byte interleaved) with CRTC R9=3 "
            "(4 scanlines per character row, leaving half of &4000-&7fff undisplayed for hidden data). "
            "Completion and high-score screens switch to MODE 7 (Teletext)."
        ),
        "set_palette_routine": "0x2355",
        "gameplay_palette": [
            {"logical": 0, "ula_arg": "0x04", "physical": 4, "name": "blue",  "hex": "#0000ff", "rgb": [0, 0, 255],   "role": "Sky / background / transparent sprite key"},
            {"logical": 1, "ula_arg": "0x21", "physical": 1, "name": "red",   "hex": "#ff0000", "rgb": [255, 0, 0],   "role": "Enemy accents, walls, empty fuel bar"},
            {"logical": 2, "ula_arg": "0x80", "physical": 0, "name": "black", "hex": "#000000", "rgb": [0, 0, 0],     "role": "Outlines, ground shadow, panel shading"},
            {"logical": 3, "ula_arg": "0xa7", "physical": 7, "name": "white", "hex": "#ffffff", "rgb": [255, 255, 255], "role": "Player ship, fortress highlights, full fuel bar, digits"},
        ],
        "special_effects": {
            "player_death_flash": "50 frames (&2bcc) randomising all 4 logical colours + Caps/Shift Lock LEDs, restoring default palette at &2c2d.",
            "checkpoint_scroll_blank": "Sets all 4 logical colours to black at &1465 during 50-tick checkpoint scroll, restoring default palette at &149d.",
        },
        "crtc_game_0eec": game_crtc,
        "crtc_completion_mode7_0ede": comp_crtc,
        "video_ula_mode1_pixels_per_byte": 4,
        "video_ula_mode1_bit_order": "pixel[k] = ((byte >> (7 - k)) & 1) * 2 + ((byte >> (3 - k)) & 1) for k in 0..3",
        "video_ula_mode7_control": "0x0a",
    }


def extract_sprites(mem: bytearray) -> Tuple[dict, Dict[str, List[List[int]]]]:
    SPRITES_DIR.mkdir(parents=True, exist_ok=True)

    # Column-major sprites verified directly from 6502 plotting loops
    col_specs = [
        ("missile_sprite", 0x207F, 1, 4, "Player missile (single 4-byte column? plotted vertically in update_missiles)"),
        ("sprite_foreground_wall_left_one",   0x3000, 1, 23, "Foreground wall strip: left edge outer"),
        ("sprite_foreground_wall_left_two",   0x3017, 1, 28, "Foreground wall strip: left edge inner"),
        ("sprite_foreground_wall_middle_one", 0x3033, 1, 28, "Foreground wall strip: middle brick A"),
        ("sprite_foreground_wall_middle_two", 0x304F, 1, 28, "Foreground wall strip: middle brick B"),
        ("sprite_foreground_wall_right_one",  0x306B, 1, 28, "Foreground wall strip: right edge inner"),
        ("sprite_foreground_wall_right_two",  0x3087, 1, 23, "Foreground wall strip: right edge outer"),
        ("sprite_fuel",                0x3178, 3, 20, "Fuel tank (OBJECT_FUEL = 1); refill +12 (or +11 on loop 2+)"),
        ("sprite_turret",              0x31B4, 3, 16, "Gun turret (OBJECT_TURRET = 2)"),
        ("sprite_silo",                0x31E4, 3, 12, "Rocket launch silo (OBJECT_SILO = 3)"),
        ("sprite_player_odd",          0x3980, 4, 13, "Player starfighter (when player_x & 2 != 0)"),
        ("sprite_player_explosion_one",0x39B4, 4, 13, "Player explosion frame 1"),
        ("sprite_player_even",         0x39E8, 4, 13, "Player starfighter (when player_x & 2 == 0)"),
        ("sprite_player_explosion_two",0x3A1C, 4, 13, "Player explosion frame 2"),
        ("sprite_destroyed_large",     0x3A50, 3, 20, "Fuel tank crater / destroyed rubble"),
        ("sprite_destroyed_small",     0x3A8C, 3, 16, "Turret/silo crater / destroyed rubble"),
        ("sprite_explosion_large",     0x3ABC, 3, 20, "Large object explosion burst"),
        ("sprite_explosion_small",     0x3AF8, 3, 16, "Small object explosion burst"),
        ("sprite_rocket_one",          0x3B28, 2, 20, "Launching rocket frame 1"),
        ("sprite_rocket_two",          0x3B50, 2, 20, "Launching rocket frame 2"),
        ("sprite_rocket_explosion",    0x3B78, 2, 20, "Mid-air rocket explosion"),
        ("sprite_wall_explosion",      0x3BA0, 2, 8,  "Small wall/fighter hit spark"),
        ("sprite_fighter_even",        0x3BB0, 4, 20, "Enemy fighter frame A"),
        ("sprite_fighter_odd",         0x3C00, 4, 20, "Enemy fighter frame B"),
        ("sprite_fighter_explosion",   0x3C50, 4, 20, "Enemy fighter explosion"),
        ("sprite_enemy_missile_even",  0x3CA0, 3, 7,  "Enemy projectile frame A"),
        ("sprite_enemy_missile_odd",   0x3CB5, 3, 7,  "Enemy projectile frame B"),
        ("sprite_boss",                0x3CCA, 3, 16, "Fortress boss / exhaust port target (OBJECT_BOSS = 8)"),
        ("sprite_electric_fence",      0x3CFA, 1, 13, "Blinking electric force-field segment"),
    ]

    entries: List[dict] = []
    grids: Dict[str, List[List[int]]] = {}

    # Digits 0-9 (1x8 bytes each at &2fb0; top 7 rows plotted)
    digits_combined: List[List[int]] = [[0] * (10 * 5) for _ in range(7)]
    digit_data = {}
    for d in range(10):
        g = decode_col_major(mem, 0x2FB0 + d * 8, 1, 7)
        digit_data[str(d)] = g
        for r in range(7):
            for c in range(4):
                digits_combined[r][d * 5 + c] = g[r][c]
        render_sprite_png(SPRITES_DIR / f"digit_{d}.png", g, scale=6, transparent_zero=True)
    render_sprite_png(SPRITES_DIR / "digit_sprites.png", digits_combined, scale=4, transparent_zero=True)
    grids["digit_sprites"] = digits_combined
    entries.append({
        "name": "digit_sprites",
        "address": "0x2fb0",
        "bytes": 80,
        "layout": "10 glyphs x 1 byte x 8 rows (top 7 drawn)",
        "pixel_width": 4,
        "pixel_height": 7,
        "role": "Score and high-score HUD digits 0-9",
        "glyphs": digit_data,
    })

    for name, addr, wb, h, role in col_specs:
        g = decode_col_major(mem, addr, wb, h)
        grids[name] = g
        render_sprite_png(SPRITES_DIR / f"{name}.png", g, scale=4, transparent_zero=True)
        entries.append({
            "name": name,
            "address": f"0x{addr:04x}",
            "bytes": wb * h,
            "layout": "column_major",
            "width_bytes": wb,
            "pixel_width": wb * 4,
            "pixel_height": h,
            "role": role,
            "indices": g,
        })

    # Background wall strips (row-major per 4-row strip)
    bg_wall_specs = [
        ("sprite_background_wall_left",   0x30A0, 7, 2, "Background wall left cap (7 diagonal 4-row strips)"),
        ("sprite_background_wall_middle", 0x30D8, 8, 2, "Background wall middle section (8 diagonal 4-row strips)"),
        ("sprite_background_wall_right",  0x3118, 8, 3, "Background wall right cap (8 diagonal 4-row strips)"),
    ]
    bg_wall_grids: Dict[str, List[List[int]]] = {}
    for name, addr, count, wb, role in bg_wall_specs:
        strips = decode_bg_strips(mem, addr, count, wb, 4)
        # Render stacked diagonally (each strip shifts 1 byte = 4 px left, matching add_sprite_to_background_buffer!)
        # Actually, let's also render straight stacked for unambiguous inspection.
        straight: List[List[int]] = []
        for st in strips:
            straight.extend(st)
        render_sprite_png(SPRITES_DIR / f"{name}.png", straight, scale=4, transparent_zero=True)
        bg_wall_grids[name] = straight
        grids[name] = straight
        entries.append({
            "name": name,
            "address": f"0x{addr:04x}",
            "bytes": count * wb * 4,
            "layout": "background_strips_row_major",
            "strip_count": count,
            "width_bytes_per_strip": wb,
            "rows_per_strip": 4,
            "role": role,
            "strips": strips,
        })

    # Fortress background panel (&3300-&38af: 26 strips x 14 bytes x 4 rows)
    panel_strips = decode_bg_strips(mem, 0x3300, 26, 14, 4)
    entries.append({
        "name": "sprite_panel",
        "address": "0x3300",
        "bytes": 26 * 14 * 4,
        "layout": "background_strips_row_major",
        "strip_count": 26,
        "width_bytes_per_strip": 14,
        "rows_per_strip": 4,
        "role": "Repeating isometric fortress deck/sidewall panel (plotted backwards from strip 25 down to 0)",
        "strips": panel_strips,
    })

    # Build assets/panel.png showing all 26 strips stacked straight AND clean isometric wall view
    panel_scale = 4
    straight_w = 14 * 4 * panel_scale
    straight_h = 26 * 4 * panel_scale
    cv_panel = Canvas(max(820, straight_w * 2 + 120), straight_h + 110, bg=(18, 22, 34, 255))
    cv_panel.text(20, 14, "FORTRESS SPRITE_PANEL (&3300-&38AF)", (240, 245, 255, 255), scale=2)
    cv_panel.text(20, 38, "26 STRIPS X 14 BYTES X 4 ROWS = 1456 BYTES   |   CONTAINS MAT NEWMAN SIGNATURE 'MAT'", (170, 195, 230, 255), scale=1)
    cv_panel.text(20, 60, "TOP-TO-BOTTOM (STRIPS 0..25)", (170, 195, 230, 255), scale=1)
    cv_panel.rect(18, 72, straight_w + 4, straight_h + 4, (70, 85, 115, 255))
    cv_panel.rect(20, 74, straight_w, straight_h, BBC_PALETTE_RGBA[0])
    for s_idx, st in enumerate(panel_strips):
        cv_panel.blit_indices(20, 74 + s_idx * 4 * panel_scale, st, scale_x=panel_scale, scale_y=panel_scale, transparent_zero=False)

    # Second panel: two tiles joined edge-to-edge vertically to verify seamless repeat
    tx = 20 + straight_w + 50
    cv_panel.text(tx, 60, "2X VERTICAL REPEAT (SEAMLESS CHECK)", (170, 195, 230, 255), scale=1)
    cv_panel.rect(tx - 2, 72, straight_w + 4, straight_h + 4, (70, 85, 115, 255))
    cv_panel.rect(tx, 74, straight_w, straight_h, BBC_PALETTE_RGBA[0])
    rep_scale_y = panel_scale // 2
    for rep in range(2):
        for s_idx, st in enumerate(panel_strips):
            cv_panel.blit_indices(
                tx,
                74 + (rep * 26 * 4 + s_idx * 4) * rep_scale_y,
                st,
                scale_x=panel_scale,
                scale_y=rep_scale_y,
                transparent_zero=False,
            )
    cv_panel.save(ASSETS_DIR / "panel.png")

    # Build labelled sprite contact sheet over exact BBC Blue sky
    sheet_items = [
        ("PLAYER ODD", "sprite_player_odd"),
        ("PLAYER EVEN", "sprite_player_even"),
        ("PLAYER EXP 1", "sprite_player_explosion_one"),
        ("PLAYER EXP 2", "sprite_player_explosion_two"),
        ("FUEL TANK", "sprite_fuel"),
        ("TURRET", "sprite_turret"),
        ("SILO", "sprite_silo"),
        ("BOSS", "sprite_boss"),
        ("FIGHTER EVEN", "sprite_fighter_even"),
        ("FIGHTER ODD", "sprite_fighter_odd"),
        ("FIGHTER EXP", "sprite_fighter_explosion"),
        ("ROCKET 1", "sprite_rocket_one"),
        ("ROCKET 2", "sprite_rocket_two"),
        ("ROCKET EXP", "sprite_rocket_explosion"),
        ("ENEMY MSL E", "sprite_enemy_missile_even"),
        ("ENEMY MSL O", "sprite_enemy_missile_odd"),
        ("EXP LARGE", "sprite_explosion_large"),
        ("EXP SMALL", "sprite_explosion_small"),
        ("DEST LARGE", "sprite_destroyed_large"),
        ("DEST SMALL", "sprite_destroyed_small"),
        ("WALL EXP", "sprite_wall_explosion"),
        ("ELEC FENCE", "sprite_electric_fence"),
        ("FG WALL L1", "sprite_foreground_wall_left_one"),
        ("FG WALL L2", "sprite_foreground_wall_left_two"),
        ("FG WALL M1", "sprite_foreground_wall_middle_one"),
        ("FG WALL M2", "sprite_foreground_wall_middle_two"),
        ("FG WALL R1", "sprite_foreground_wall_right_one"),
        ("FG WALL R2", "sprite_foreground_wall_right_two"),
        ("BG WALL L", "sprite_background_wall_left"),
        ("BG WALL M", "sprite_background_wall_middle"),
        ("BG WALL R", "sprite_background_wall_right"),
        ("DIGITS 0-9", "digit_sprites"),
    ]
    cols = 6
    cell_w, cell_h = 190, 155
    margin = 20
    header_h = 58
    rows = (len(sheet_items) + cols - 1) // cols
    sheet = Canvas(cols * cell_w + margin * 2, header_h + rows * cell_h + margin * 2, bg=(18, 22, 34, 255))
    sheet.text(margin, 14, "FORTRESS (BBC MICRO, PACE 1983) - DECODED MODE 1 SPRITE SHEET", (245, 248, 255, 255), scale=2)
    sheet.text(margin, 36, "PALETTE: 0=BLUE  1=RED  2=BLACK  3=WHITE   |   EXACT BITMAPS FROM &2FB0-&3D06", (160, 185, 225, 255), scale=1)

    for idx, (label, key) in enumerate(sheet_items):
        r, c = divmod(idx, cols)
        cx = margin + c * cell_w
        cy = header_h + margin + r * cell_h
        g = grids[key]
        gw = len(g[0]) if g else 1
        gh = len(g)
        # Fit nicely inside 168x110 box while keeping crisp integer scale
        max_sc = min(160 // max(gw, 1), 104 // max(gh, 1))
        sc = max(2, min(5, max_sc))
        box_x, box_y, box_w, box_h = cx + 8, cy + 8, cell_w - 16, cell_h - 36
        sheet.rect(cx + 4, cy + 4, cell_w - 8, cell_h - 8, (30, 36, 52, 255))
        sheet.rect_outline(cx + 4, cy + 4, cell_w - 8, cell_h - 8, (65, 80, 110, 255))
        sheet.rect(box_x, box_y, box_w, box_h, BBC_PALETTE_RGBA[0])
        ox = box_x + (box_w - gw * sc) // 2
        oy = box_y + (box_h - gh * sc) // 2
        sheet.blit_indices(ox, oy, g, scale_x=sc, scale_y=sc, transparent_zero=False)
        sheet.text(cx + 10, cy + cell_h - 22, label, (235, 240, 250, 255), scale=1)
        sheet.text(cx + 10, cy + cell_h - 13, f"{gw}X{gh}PX", (145, 170, 210, 255), scale=1)

    sheet.save(ASSETS_DIR / "sprite_sheet.png")

    return {
        "encoding": "BBC Micro MODE 1, 4 pixels/byte interleaved (bits 7/3, 6/2, 5/1, 4/0)",
        "transparent_colour_index": 0,
        "count": len(entries),
        "sprites": entries,
    }, grids


def decode_level(mem: bytearray, start_addr: int, level_num: int) -> dict:
    """Decode a 4-byte-record Fortress level table until end-of-level (&ff, &01)."""
    addr = start_addr
    sections: List[dict] = []
    cur_records: List[dict] = []
    cum_offset = 0
    section_idx = 0
    totals: Dict[str, int] = {}

    while addr < 0x0E68:
        d, t, l, fy = mem[addr], mem[addr + 1], mem[addr + 2], mem[addr + 3]
        type_name = OBJECT_TYPES.get(t, f"UNKNOWN_0x{t:02x}")
        rec: dict = {
            "address": f"0x{addr:04x}",
            "raw": [d, t, l, fy],
            "distance_since_checkpoint": d,
            "cumulative_distance": cum_offset + d,
            "type_id": t,
            "type": type_name,
            "param_l": l,
            "foreground_y": fy,
        }

        if t == 0x00:
            rec["meaning"] = f"Start {l} repeating fortress panel(s)"
        elif t == 0x01:
            rec["meaning"] = f"Fuel tank at fy=0x{fy:02x} (min_x={0x14 + fy // 2}, z={0x20 - fy // 8})"
            rec["world_min_x"] = 0x14 + fy // 2
            rec["world_max_x"] = 0x20 + fy // 2
            rec["world_z"] = 0x20 - fy // 8
        elif t == 0x02:
            rec["meaning"] = f"Gun turret at fy=0x{fy:02x} (min_x={0x14 + fy // 2}, z={0x20 - fy // 8})"
            rec["world_min_x"] = 0x14 + fy // 2
            rec["world_max_x"] = 0x20 + fy // 2
            rec["world_z"] = 0x20 - fy // 8
        elif t == 0x03:
            silo_mode = "player_tracking" if l == 0 else ("never_fires" if l >= 0xC0 else f"always_fires_at_z_0x{l & 0x7F:02x}")
            rec["silo_fire_mode"] = silo_mode
            rec["world_min_x"] = 0x14 + fy // 2 - 1
            rec["world_max_x"] = 0x20 + fy // 2 - 1
            rec["world_z"] = 0x20 - fy // 8 + 1
            rec["meaning"] = f"Rocket silo at fy=0x{fy:02x} ({silo_mode})"
        elif t == 0x04:
            rec["opening"] = {"min_x": 0x1B, "max_x": 0x33, "min_y": 0x20, "max_y": 0x28, "z": 0x29}
            rec["meaning"] = "Electric force-field wall (blinking fence + central gate x:27..51, y:32..40)"
        elif t == 0x05:
            rec["opening"] = {"min_x": 0x23, "max_x": 0x35, "min_y": 0x30, "max_y": 0x40, "z": 0x29}
            rec["meaning"] = "Large solid fortress wall (top gate x:35..53, y:48..64)"
        elif t == 0x06:
            fy_adj = (fy - 0x20) & 0xFF
            min_x = 0x17 + fy_adj // 2
            max_x = min_x + 0x1F + l * 8
            rec["world_min_x"] = min_x
            rec["world_max_x"] = max_x
            rec["world_z"] = 0x1F - fy_adj // 8
            rec["meaning"] = f"Small ground wall, length_param={l} at fy=0x{fy:02x}"
        elif t == 0x08:
            rec["world_min_x"] = 0x14 + fy // 2
            rec["world_max_x"] = 0x20 + fy // 2
            rec["world_z"] = 0x20 - fy // 8
            rec["meaning"] = f"Fortress boss target at fy=0x{fy:02x}"
        elif t == 0x09:
            rec["meaning"] = "Enemy fighter wave trigger"
        elif t == 0xFF:
            is_end = l != 0
            rec["is_end_of_level"] = is_end
            rec["meaning"] = "END OF LEVEL" if is_end else "CHECKPOINT"
            cur_records.append(rec)
            sections.append({
                "section": section_idx,
                "start_distance": cum_offset,
                "length": d,
                "end_distance": cum_offset + d,
                "ends_level": is_end,
                "records": cur_records,
            })
            cum_offset += d
            section_idx += 1
            cur_records = []
            addr += 4
            if is_end:
                break
            continue

        totals[type_name] = totals.get(type_name, 0) + 1
        cur_records.append(rec)
        addr += 4

    return {
        "level": level_num,
        "start_address": f"0x{start_addr:04x}",
        "end_address": f"0x{addr - 1:04x}",
        "byte_size": addr - start_addr,
        "total_distance": cum_offset,
        "section_count": len(sections),
        "object_counts": totals,
        "sections": sections,
    }


def render_level_map(level: dict, out_path: Path) -> None:
    """Render a crisp top-down schematic course map of Level 1 or Level 2."""
    total_d = level["total_distance"]
    px_per_d = 2
    margin_l, margin_r = 90, 40
    top_y = 95
    lane_h = 220
    width = margin_l + total_d * px_per_d + margin_r
    height = top_y + lane_h + 115

    cv = Canvas(width, height, bg=(14, 18, 28, 255))
    title = f"FORTRESS LEVEL {level['level']} - COMPLETE COURSE MAP ({level['start_address']}..{level['end_address']})"
    cv.text(20, 14, title, (245, 248, 255, 255), scale=2)
    cv.text(20, 38, f"TOTAL DISTANCE: {total_d} TICKS   |   SECTIONS: {level['section_count']}   |   L=FUEL  T=TURRET  S=SILO  F=FIGHTER  B=BOSS", (160, 188, 230, 255), scale=1)

    # Legend bar
    lx = 20
    legend = [
        ((60, 210, 95, 255), "FUEL"),
        ((240, 80, 75, 255), "TURRET"),
        ((245, 175, 50, 255), "SILO"),
        ((220, 90, 255, 255), "FIGHTER"),
        ((255, 255, 255, 255), "LARGE WALL"),
        ((90, 220, 255, 255), "ELEC WALL"),
        ((170, 175, 190, 255), "SMALL WALL"),
        ((255, 50, 120, 255), "BOSS"),
    ]
    for col, lbl in legend:
        cv.rect(lx, 58, 12, 10, col)
        cv.text(lx + 16, 60, lbl, (220, 228, 242, 255), scale=1)
        lx += 16 + len(lbl) * 6 + 18

    # Playfield band (corridor width fy = 0x00 .. 0x50)
    cv.rect(margin_l, top_y, total_d * px_per_d, lane_h, (24, 30, 46, 255))
    cv.rect_outline(margin_l, top_y, total_d * px_per_d, lane_h, (75, 95, 130, 255))

    # Y axis labels (foreground_y: 0x0a top edge -> 0x46 bottom edge)
    for fy_tick in (0x0A, 0x20, 0x30, 0x40):
        yy = top_y + int((fy_tick / 0x50) * lane_h)
        cv.line(margin_l, yy, margin_l + total_d * px_per_d, yy, (36, 44, 64, 255))
        cv.text(24, yy - 3, f"FY=&{fy_tick:02X}", (140, 165, 200, 255), scale=1)

    # Distance grid + panel runs + checkpoints
    for sec in level["sections"]:
        sx0 = margin_l + sec["start_distance"] * px_per_d
        sx1 = margin_l + sec["end_distance"] * px_per_d
        cv.text(sx0 + 4, top_y - 14, f"SEC {sec['section']} (+&{sec['length']:02X})", (160, 185, 220, 255), scale=1)
        cv.line(sx1, top_y - 18, sx1, top_y + lane_h + 16, (95, 120, 165, 255))
        label_end = "END" if sec["ends_level"] else f"CP {sec['section']+1}"
        cv.text(sx1 - 14, top_y + lane_h + 22, label_end, (255, 215, 110, 255), scale=1)

        # Draw panel spans subtly at top bar
        for rec in sec["records"]:
            cx = margin_l + rec["cumulative_distance"] * px_per_d
            t = rec["type_id"]
            fy = rec["foreground_y"]
            cy = top_y + int((min(max(fy, 0), 0x4A) / 0x50) * lane_h)

            if t == 0x00:
                pw = max(12, rec["param_l"] * 26 * px_per_d)
                cv.rect(cx, top_y + lane_h + 4, pw, 8, (55, 95, 180, 200))
            elif t == 0x01:  # FUEL
                cv.rect(cx - 4, cy - 4, 9, 9, (60, 210, 95, 255))
                cv.text(cx - 2, cy - 13, "L", (140, 245, 165, 255), scale=1)
            elif t == 0x02:  # TURRET
                cv.rect(cx - 4, cy - 4, 9, 9, (240, 80, 75, 255))
                cv.text(cx - 2, cy - 13, "T", (255, 150, 145, 255), scale=1)
            elif t == 0x03:  # SILO
                cv.rect(cx - 4, cy - 4, 9, 9, (245, 175, 50, 255))
                cv.text(cx - 2, cy - 13, "S", (255, 215, 120, 255), scale=1)
            elif t == 0x04:  # ELECTRIC WALL
                cv.rect(cx - 2, top_y + 2, 5, lane_h - 4, (90, 220, 255, 255))
                cv.rect(cx - 3, top_y + int(0.4 * lane_h), 7, int(0.2 * lane_h), (24, 30, 46, 255))
                cv.text(cx - 12, top_y + lane_h + 34, "ELEC", (90, 220, 255, 255), scale=1)
            elif t == 0x05:  # LARGE WALL
                cv.rect(cx - 3, top_y + 2, 7, lane_h - 4, (245, 248, 255, 255))
                cv.rect(cx - 4, top_y + 10, 9, 32, (24, 30, 46, 255))
                cv.text(cx - 12, top_y + lane_h + 34, "WALL", (245, 248, 255, 255), scale=1)
            elif t == 0x06:  # SMALL WALL
                sw = max(14, (rec["param_l"] + 1) * 10 * px_per_d)
                cv.rect(cx, cy - 5, sw, 10, (170, 175, 190, 255))
                cv.rect_outline(cx, cy - 5, sw, 10, (235, 240, 250, 255))
            elif t == 0x08:  # BOSS
                cv.rect(cx - 7, cy - 7, 15, 15, (255, 50, 120, 255))
                cv.rect_outline(cx - 7, cy - 7, 15, 15, (255, 255, 255, 255))
                cv.text(cx - 10, cy - 18, "BOSS", (255, 130, 175, 255), scale=1)
            elif t == 0x09:  # FIGHTER
                cv.line(cx, top_y + 6, cx, top_y + lane_h - 6, (180, 70, 220, 160))
                cv.rect(cx - 4, top_y + 6, 9, 9, (220, 90, 255, 255))
                cv.text(cx - 2, top_y + 18, "F", (235, 155, 255, 255), scale=1)

    cv.text(margin_l, height - 24, "BLUE BAR BELOW CORRIDOR = REPEATING FORTRESS DECK PANEL RUNS (TYPE 0x00)   |   VERTICAL LINES = CHECKPOINTS", (145, 168, 205, 255), scale=1)
    cv.save(out_path)


def extract_constants(mem: bytearray) -> dict:
    # Default high score table at &3d10 (10 entries x 18 bytes: 3-byte BCD LE + 15-byte ASCII)
    high_scores = []
    for i in range(10):
        base = 0x3D10 + i * 18
        b0, b1, b2 = mem[base], mem[base + 1], mem[base + 2]
        score = int(f"{b2:02x}{b1:02x}{b0:02x}")
        name = bytes(mem[base + 3 : base + 18]).decode("ascii", errors="replace").rstrip()
        high_scores.append({"rank": i + 1, "score": score, "raw_bcd_le": [b0, b1, b2], "name": name})

    return {
        "game_title": "Fortress",
        "publisher": "PACE Software",
        "developer": "Amcom (Mat Newman)",
        "year": 1983,
        "platform": "BBC Micro Model B",
        "source_inspiration": "Sega Zaxxon (Arcade, 1982)",
        "initial_lives": mem[0x1348],
        "initial_boss_energy": mem[0x1348] + 1,  # INX after LDX #3 -> 4 hits
        "game_speed": mem[0x1318],
        "extra_life_threshold_points": 10000,
        "extra_life_once_only": True,
        "fuel": {
            "max": mem[0x1328],
            "initial": mem[0x1328],
            "drain_cooldown_frames": mem[0x132D],
            "low_fuel_warning_threshold": 0x10,
            "refill_normal": mem[0x229E],
            "refill_hard_loop": mem[0x22A5],
            "crash_threshold": 4,
            "bar_sections": 14,
            "bar_pixel_values_2a1a": [f"0x{mem[0x2A1A + i]:02x}" for i in range(4)],
        },
        "player": {
            "start_x": mem[0x1CDF],
            "start_y": mem[0x1CDA],
            "min_x": mem[0x1D53],
            "max_x_exclusive": mem[0x1D3F],
            "min_y": mem[0x1D28],
            "max_y_exclusive": mem[0x1D11],
            "step_x": mem[0x1D3D],
            "step_y": mem[0x1D0F],
            "shadow_y": mem[0x1F0C],
            "death_explosion_frames": mem[0x2BC9],
        },
        "scoring_bcd": {
            "rocket": 100,
            "fuel_tank": 200,
            "turret": 300,
            "silo": 300,
            "fighter": 750,
            "boss_destroy": 5000,
        },
        "wall_apertures": {
            "large_wall": {"z": 0x29, "min_x": 0x23, "max_x": 0x35, "min_y": 0x30, "max_y": 0x40},
            "electric_wall_active": {"z": 0x29, "min_x": 0x1B, "max_x": 0x33, "min_y": 0x20, "max_y": 0x28},
            "electric_wall_unused_upper_code_1c77": {"z": 0x29, "min_x": 0x1B, "max_x": 0x4B, "min_y": 0x30, "max_y": 0x40},
        },
        "difficulty_scaling": {
            "level_1": "0x0a00, difficulty = 0",
            "level_2": "0x0c00, difficulty = 0",
            "level_3_plus": "Cycles back to level_1_data (0x0a00) then level_2_data with initial_difficulty != 0 (0x0c): fuel refill drops 12 -> 11, faster/more aggressive enemy firing.",
        },
        "background_wall_parts_tables": {
            "electric_wall_38b0": [[mem[0x38B0 + r * 8 + c] for c in range(8)] for r in range(13)],
            "large_wall_3918": [[mem[0x3918 + r * 8 + c] for c in range(8)] for r in range(13)],
        },
        "default_high_scores": high_scores,
    }


def extract_audio() -> dict:
    return {
        "chip": "Texas Instruments SN76489 (via BBC System VIA &FE43 / &FE4F / &FE40)",
        "write_routine": "0x236a",
        "volume_helper": "0x2384 (called with X = 3 - channel, A = volume 0..15; inverted to SN76489 attenuation 15-A)",
        "frequency_helper": "0x239a (called with X = 3 - channel, A = 8-bit frequency; packed into 10-bit SN76489 tone divider)",
        "channel_mapping": {
            "channel_0": "Background engine rumble / death sweep volume (passed X=3)",
            "channel_1": "Background engine / death sweep tone / explosion frequency (passed X=2)",
            "channel_2": "Player laser / firing sweep (passed X=1)",
            "channel_3": "Low-fuel warning beep / electric fence buzz (passed X=0)",
        },
        "effects": [
            {
                "name": "background_engine",
                "handler": "0x2491",
                "channel": "tone 1 + volume on 0",
                "notes": "Continuous hum pitch controlled by 0x3f40 (default 0x11; decreases when climbing, increases when descending/out of fuel).",
            },
            {
                "name": "firing",
                "handler": "0x255a",
                "channel": 2,
                "cooldown_frames": 2,
                "frequency_formula": "0x80 - firing_sound_duration",
                "duration_step": -2,
                "volume_decay": "Decrements every time (duration & 0x07) == 0",
            },
            {
                "name": "explosion",
                "trigger": "0x2592",
                "handler": "0x25a7",
                "channel": "tone 1 (X=2) + volume 0 (X=3)",
                "initial_frequency": 15,
                "initial_volume": 15,
                "initial_cooldown": 3,
                "notes": "Sweeps frequency down by 1 per tick; once < 0, reduces volume by 3 per tick until silent.",
            },
            {
                "name": "low_fuel_warning",
                "trigger": "0x2a1e",
                "handler": "0x24b8",
                "channel": 3,
                "frequency": 20,
                "initial_duration": 15,
                "cooldown_frames": 3,
                "notes": "Triggered in update_fuel when player_fuel <= 0x10 and (drain_cooldown & 1) == 0.",
            },
            {
                "name": "death_sweep",
                "handler": "0x24db",
                "channel": "tone 1 (X=2) + volume 0 (X=3)",
                "cooldown_frames": 3,
                "notes": "Increments frequency by 1 per tick while fading volume every 4th tick.",
            },
            {
                "name": "electric_fence",
                "handler": "0x2512",
                "channel": 3,
                "cooldown_frames": 3,
                "delta_flip_cooldown": 10,
                "delta_xor": "0xfe (alternates +delta / -delta)",
                "notes": "Warbling buzz while electric force-field wall is active.",
            },
        ],
    }


def extract_mode7_screen(mem: bytearray, base_addr: int) -> List[str]:
    """Extract a 40x25 Mode 7 Teletext screen stored in the 4 hidden bytes of each 8-byte CRTC cell."""
    # Exact loop from completion_screen (&2f73): reads addr | 0x04 sequentially for 1024 bytes (to &7c00-&7fff)
    raw = bytearray()
    lo = 0
    hi = base_addr >> 8
    for _ in range(0x0400):
        lo |= 0x04
        raw.append(mem[(hi << 8) | lo])
        lo = (lo + 1) & 0xFF
        if lo == 0:
            hi += 1
    rows: List[str] = []
    for r in range(25):
        row_bytes = raw[r * 40 : (r + 1) * 40]
        # Render printable ASCII directly; show Teletext control codes (0x80..0x9f or <0x20) as space
        line = "".join(chr(b & 0x7F) if 0x20 <= (b & 0x7F) <= 0x7E else " " for b in row_bytes)
        rows.append(line)
    return rows


def main() -> int:
    mem, segments = load_runtime_memory()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    palette = extract_palette(mem)
    sprites_doc, _ = extract_sprites(mem)
    levels_doc = {
        "record_format": "4 bytes per entry: [d, t, l, fy] — delta/distance_since_checkpoint, type, param_l, foreground_y",
        "levels": [
            decode_level(mem, 0x0A00, 1),
            decode_level(mem, 0x0C00, 2),
        ],
    }
    constants_doc = extract_constants(mem)
    audio_doc = extract_audio()
    screens_doc = {
        "encoding": "BBC Micro MODE 7 (Teletext), 40x25, interleaved in the 4 undisplayed bytes of every 8-byte CRTC cell (addr | 0x04)",
        "completion_screen_4100": extract_mode7_screen(mem, 0x4100),
        "new_high_score_screen_4900": extract_mode7_screen(mem, 0x4900),
        "high_scores_screen_5100": extract_mode7_screen(mem, 0x5100),
    }

    render_level_map(levels_doc["levels"][0], ASSETS_DIR / "level_1_map.png")
    render_level_map(levels_doc["levels"][1], ASSETS_DIR / "level_2_map.png")

    manifest = {
        "title": "Fortress (BBC Micro, PACE Software, 1983)",
        "inspired_by": "Sega Zaxxon (1982)",
        "upstream_source": "https://www.level7.org.uk/miscellany/fortress-disassembly.txt",
        "segments": {
            name: {
                "range": f"0x{seg.start:04x}-0x{seg.end:04x}",
                "bytes": seg.size,
                "sha256": seg.sha256,
                "description": seg.description,
            }
            for name, seg in segments.items()
        },
        "extracted_counts": {
            "sprites": sprites_doc["count"],
            "level_1_sections": levels_doc["levels"][0]["section_count"],
            "level_2_sections": levels_doc["levels"][1]["section_count"],
            "level_1_objects": levels_doc["levels"][0]["object_counts"],
            "level_2_objects": levels_doc["levels"][1]["object_counts"],
            "sound_effects": len(audio_doc["effects"]),
        },
    }

    for fname, obj in (
        ("manifest.json", manifest),
        ("palette.json", palette),
        ("sprites.json", sprites_doc),
        ("levels.json", levels_doc),
        ("constants.json", constants_doc),
        ("audio.json", audio_doc),
        ("screens.json", screens_doc),
    ):
        (DATA_DIR / fname).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")

    print("Extracted successfully:")
    print(f"  data/     : 7 JSON files")
    print(f"  sprites   : {sprites_doc['count']} entries -> assets/sprites/*.png + assets/sprite_sheet.png + assets/panel.png")
    print(f"  level 1   : {levels_doc['levels'][0]['section_count']} sections, distance {levels_doc['levels'][0]['total_distance']} -> assets/level_1_map.png")
    print(f"  level 2   : {levels_doc['levels'][1]['section_count']} sections, distance {levels_doc['levels'][1]['total_distance']} -> assets/level_2_map.png")
    print(f"  screens   : 3 MODE 7 screens -> data/screens.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
