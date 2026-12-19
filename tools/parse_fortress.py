#!/usr/bin/env python3
"""
Parse Level 7's Fortress (BBC Micro, PACE 1983) disassembly into verified
memory segments and reconstruct the runtime 64 KB address space.

Zero external dependencies (Python 3 standard library only).

Upstream source:
    upstream/fortress-disassembly.txt
    https://www.level7.org.uk/miscellany/fortress-disassembly.txt
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
UPSTREAM_PATH = REPO_ROOT / "upstream" / "fortress-disassembly.txt"

HEX_LINE_RE = re.compile(r"^&([0-9a-fA-F]{4})\s+(.+)$")
HEX_BYTE_RE = re.compile(r"^[0-9a-fA-F]{2}$")

# Known single typo in upstream/fortress-disassembly.txt:
# Line 4588 reads "&0ee0 1e ; R4: Vertical total register" inside
# completion_screen_video_register_data, between &0ee1 and &0ee3.
# We keep upstream/ unmodified and handle the exact line deterministically.
UPSTREAM_ADDR_TYPOS: Dict[Tuple[int, int, str], int] = {
    (4588, 0x0EE0, "R4: Vertical total register"): 0x0EE2,
}


@dataclass
class Segment:
    name: str
    description: str
    start: int
    data: bytearray = field(default_factory=bytearray)
    source_lines: List[int] = field(default_factory=list)

    @property
    def end(self) -> int:
        return self.start + len(self.data) - 1 if self.data else self.start

    @property
    def size(self) -> int:
        return len(self.data)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()

    def slice_addr(self, addr_start: int, addr_end_inclusive: int) -> bytes:
        lo = addr_start - self.start
        hi = addr_end_inclusive - self.start + 1
        if lo < 0 or hi > len(self.data):
            raise ValueError(
                f"Range &{addr_start:04x}-&{addr_end_inclusive:04x} outside "
                f"{self.name} (&{self.start:04x}-&{self.end:04x})"
            )
        return bytes(self.data[lo:hi])


def _extract_leading_hex_bytes(rest: str) -> List[int]:
    """Extract consecutive 2-digit hex bytes before any mnemonic or comment."""
    out: List[int] = []
    # Strip trailing ; or # comments only after stopping at first non-byte token
    for tok in rest.split():
        if HEX_BYTE_RE.match(tok):
            out.append(int(tok, 16))
        else:
            break
    return out


def parse_segments(path: Path = UPSTREAM_PATH) -> Dict[str, Segment]:
    """Parse upstream/fortress-disassembly.txt into distinct named segments."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    segments: Dict[str, Segment] = {}
    current_name: str | None = None
    in_game = False
    seen_5a00_reloc = False
    typos_fixed: List[str] = []

    def begin(name: str, description: str, start: int) -> None:
        nonlocal current_name
        if name in segments:
            raise ValueError(f"Segment {name!r} started twice")
        segments[name] = Segment(name=name, description=description, start=start)
        current_name = name

    def append_bytes(line_no: int, addr: int, bs: List[int]) -> None:
        if current_name is None:
            raise ValueError(f"Line {line_no}: hex data &{addr:04x} outside any segment")
        seg = segments[current_name]
        expected = seg.start + len(seg.data)
        if addr != expected:
            raise ValueError(
                f"Line {line_no}: non-contiguous address in {seg.name}: "
                f"got &{addr:04x}, expected &{expected:04x}"
            )
        seg.data.extend(bs)
        seg.source_lines.append(line_no)

    for line_no, raw in enumerate(lines, 1):
        stripped = raw.strip()

        if stripped == "Game disassembly":
            in_game = True
            current_name = None
            continue

        if not in_game:
            if stripped == "; FORTRESS":
                begin("basic_fortress", "BASIC loader 1 (FORTRESS, sets break handler)", 0x1500)
                continue
            if stripped == "; FORTRESS1":
                begin("basic_fortress1", "BASIC loader 2 (FORTRESS1, triggers Bad Program trap)", 0x6800)
                continue
        else:
            if stripped == "# &5a00 - &60ff is moved to &0a00 - &10ff at &123e":
                seen_5a00_reloc = True
                begin(
                    "relocated_0a00_10ff",
                    "Relocated from &5a00-&60ff to &0a00-&10ff (levels, joystick, CRTC, high scores)",
                    0x0A00,
                )
                continue
            if stripped == "# &6100 - &62ff is used unrelocated":
                begin("loader_stage1_6100_62ff", "Stage 1 tape stream loader", 0x6100)
                continue
            if stripped == "# &7000 - &717f is read from stream by first stage":
                begin("loader_stage2_7000_717f", "Stage 2 tape stream loader", 0x7000)
                continue
            if stripped == "# &6e00 - &6e7f is read from stream by second stage":
                begin("loader_stage3_6e00_6f7f", "Stage 3 tape stream loader (&6e00-&6f7f)", 0x6E00)
                continue
            if stripped == "# &1100 - &1fff is read from stream by second and third stages":
                begin("stream_1100_1fff", "Stream-loaded core engine (&1100-&1fff)", 0x1100)
                continue

        m = HEX_LINE_RE.match(raw)
        if not m:
            continue

        addr = int(m.group(1), 16)
        rest = m.group(2)
        bs = _extract_leading_hex_bytes(rest)
        if not bs:
            continue

        # Handle documented single upstream address label typo
        for (t_line, t_addr, t_substr), fixed_addr in UPSTREAM_ADDR_TYPOS.items():
            if line_no == t_line and addr == t_addr and t_substr in raw:
                typos_fixed.append(
                    f"L{line_no}: &{addr:04x} -> &{fixed_addr:04x} ({t_substr})"
                )
                addr = fixed_addr
                break

        # Start main_game_1f90_3fff on first hex line of Game disassembly
        if in_game and current_name is None and not seen_5a00_reloc:
            begin("main_game_1f90_3fff", "Main game engine, sprites, variables (&1f90-&3fff)", 0x1F90)

        # Split contiguous &1f90-&59ff cleanly at &4000 (screen memory / hidden rows)
        if current_name == "main_game_1f90_3fff" and addr == 0x4000:
            begin(
                "screen_hidden_4000_59ff",
                "Hidden-row DRAM refresh NOP cascade & screen data (&4000-&59ff)",
                0x4000,
            )

        append_bytes(line_no, addr, bs)

    # Store metadata check note via attribute on returned dict? Better: verify() prints it.
    verify_segments(segments)
    return segments


def verify_segments(segments: Dict[str, Segment]) -> None:
    """Assert expected segment presence, sizes, and &1f90-&1fff identity."""
    required = [
        "basic_fortress",
        "basic_fortress1",
        "main_game_1f90_3fff",
        "screen_hidden_4000_59ff",
        "relocated_0a00_10ff",
        "loader_stage1_6100_62ff",
        "loader_stage2_7000_717f",
        "loader_stage3_6e00_6f7f",
        "stream_1100_1fff",
    ]
    for name in required:
        if name not in segments:
            raise AssertionError(f"Missing expected segment: {name}")

    expected_bounds = {
        "main_game_1f90_3fff": (0x1F90, 0x3FFF),
        "screen_hidden_4000_59ff": (0x4000, 0x59FF),
        "relocated_0a00_10ff": (0x0A00, 0x10FF),
        "loader_stage1_6100_62ff": (0x6100, 0x62FF),
        "loader_stage2_7000_717f": (0x7000, 0x717F),
        "loader_stage3_6e00_6f7f": (0x6E00, 0x6F7F),
        "stream_1100_1fff": (0x1100, 0x1FFF),
    }
    for name, (exp_lo, exp_hi) in expected_bounds.items():
        seg = segments[name]
        if seg.start != exp_lo or seg.end != exp_hi:
            raise AssertionError(
                f"{name} bounds mismatch: got &{seg.start:04x}-&{seg.end:04x}, "
                f"expected &{exp_lo:04x}-&{exp_hi:04x}"
            )

    # Critical cross-check: &1f90-&1fff appears in BOTH main_game and stream_1100_1fff
    a = segments["main_game_1f90_3fff"].slice_addr(0x1F90, 0x1FFF)
    b = segments["stream_1100_1fff"].slice_addr(0x1F90, 0x1FFF)
    if a != b:
        diffs = [
            f"&{0x1f90 + i:04x}: {x:02x} != {y:02x}"
            for i, (x, y) in enumerate(zip(a, b))
            if x != y
        ]
        raise AssertionError(
            f"&1f90-&1fff overlap mismatch ({len(diffs)} diffs): " + ", ".join(diffs[:8])
        )


def load_runtime_memory(path: Path = UPSTREAM_PATH) -> Tuple[bytearray, Dict[str, Segment]]:
    """
    Reconstruct the unified 64 KB BBC Micro runtime memory image once all
    stream loaders have finished and &5a00-&60ff has been copied to &0a00-&10ff.
    """
    segments = parse_segments(path)
    mem = bytearray(0x10000)

    # Place runtime segments (non-overlapping after &1f90-&1fff identity check)
    for name in (
        "relocated_0a00_10ff",
        "stream_1100_1fff",
        "main_game_1f90_3fff",
        "screen_hidden_4000_59ff",
    ):
        seg = segments[name]
        mem[seg.start : seg.start + len(seg.data)] = seg.data

    return mem, segments


def main() -> int:
    parser = argparse.ArgumentParser(description="Parse and verify Fortress BBC Micro disassembly.")
    parser.add_argument("--verify", action="store_true", help="Print segment checksums and verify integrity.")
    parser.add_argument("--dump-dir", type=Path, help="Optional directory to write reconstructed .bin segments.")
    args = parser.parse_args()

    mem, segments = load_runtime_memory()

    if args.verify or not args.dump_dir:
        print(f"Source: {UPSTREAM_PATH}")
        print(f"Total segments: {len(segments)}")
        print()
        print(f"{'Segment':<26} {'Range':<13} {'Bytes':>6}  SHA-256")
        print("-" * 116)
        total = 0
        for seg in segments.values():
            total += seg.size
            print(
                f"{seg.name:<26} &{seg.start:04x}-&{seg.end:04x}  {seg.size:6d}  {seg.sha256}"
            )
        print("-" * 116)
        print(f"Total parsed bytes (incl. &1f90-&1fff overlap of 112 B): {total}")
        runtime_sha = hashlib.sha256(mem[0x0A00:0x5A00]).hexdigest()
        print(f"Unified runtime &0a00-&59ff ({0x5A00 - 0x0A00} B) SHA-256: {runtime_sha}")
        print("Checks passed:")
        print("  [OK] All 9 named segments present and contiguous")
        print("  [OK] &1f90-&1fff byte-for-byte identical between main_game and stream_1100_1fff")
        print("  [OK] Handled 1 documented upstream label typo: L4588 (&0ee0 -> &0ee2, CRTC R4)")

    if args.dump_dir:
        args.dump_dir.mkdir(parents=True, exist_ok=True)
        for seg in segments.values():
            out_path = args.dump_dir / f"{seg.name}.bin"
            out_path.write_bytes(seg.data)
        runtime_path = args.dump_dir / "runtime_0a00_59ff.bin"
        runtime_path.write_bytes(mem[0x0A00:0x5A00])
        print(f"Wrote reconstructed binaries to {args.dump_dir}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
