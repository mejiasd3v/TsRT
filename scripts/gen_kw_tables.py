#!/usr/bin/env python3
"""Generate or verify packed keyword tables in src/scanner.rt from pinned TSRS source.

Derived from `.tools/tsrs/crates/tsrs_scanner/src/scanner.rs` (Apache-2.0) at
commit `9551cbe0ec390411cd563b46068ea008ab336dfb`. Replaces `KEYWORDS` /
`KEYWORD_SLOTS` with collision-free 256-slot packed `(KW_LO, KW_HI, KW_KIND)`
tables (`KW_HI` packs `len << 24` in the top byte, so `0` marks an empty slot).

Usage:
  python3 scripts/gen_kw_tables.py --check [PATH_TO_SCANNER_RT]
  python3 scripts/gen_kw_tables.py --write [PATH_TO_SCANNER_RT]
"""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

PINNED_TSRS_REV = "9551cbe0ec390411cd563b46068ea008ab336dfb"
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TSRS_REPO = REPO_ROOT / ".tools" / "tsrs"
DEFAULT_SCANNER_RT = REPO_ROOT / "src" / "scanner.rt"

BEGIN_MARKER = "// BEGIN GENERATED KEYWORD TABLES (scripts/gen_kw_tables.py)"
END_MARKER = "// END GENERATED KEYWORD TABLES (scripts/gen_kw_tables.py)"


def parse_tsrs_keywords(scanner_rs: Path) -> tuple[int, int, int, list[tuple[str, str]]]:
    text = scanner_rs.read_text(encoding="utf-8")
    m_block = re.search(r"keywords!\s*\{(.*?)\n\}", text, re.S)
    if not m_block:
        raise SystemExit(f"error: could not locate keywords! block in {scanner_rs}")
    kws = re.findall(r'"([^"]+)"\s*=>\s*(\w+)\s*,', m_block.group(1))
    if not kws:
        raise SystemExit(f"error: parsed 0 keywords from {scanner_rs}")

    m_min = re.search(r"const MIN_KEYWORD_LENGTH:\s*usize\s*=\s*(\d+);", text)
    m_max = re.search(r"const MAX_KEYWORD_LENGTH:\s*usize\s*=\s*(\d+);", text)
    m_mul = re.search(r"const KEYWORD_HASH_MULTIPLIER:\s*u32\s*=\s*(0x[0-9A-Fa-f_]+);", text)
    if not (m_min and m_max and m_mul):
        raise SystemExit(f"error: missing keyword constants in {scanner_rs}")

    min_len = int(m_min.group(1))
    max_len = int(m_max.group(1))
    multiplier = int(m_mul.group(1).replace("_", ""), 16)
    return min_len, max_len, multiplier, kws


def keyword_hash(word: bytes, multiplier: int) -> int:
    x = len(word) | (word[0] << 8) | (word[1] << 16) | (word[-1] << 24)
    return ((x * multiplier) & 0xFFFFFFFF) >> 24


def render_tables(min_len: int, max_len: int, multiplier: int, kws: list[tuple[str, str]]) -> str:
    if min_len < 2 or max_len > 11:
        raise SystemExit(
            f"error: packed u64+u32 layout expects len in 2..=11, got {min_len}..={max_len}"
        )

    kw_lo = [0] * 256
    kw_hi = [0] * 256
    kw_kind = ["Kind::Identifier"] * 256
    seen_words: set[str] = set()

    for word, kind in kws:
        b = word.encode("ascii")
        if word in seen_words:
            raise SystemExit(f"error: duplicate keyword {word!r}")
        seen_words.add(word)
        if not (min_len <= len(b) <= max_len and ord("a") <= b[0] <= ord("z")):
            raise SystemExit(
                f"error: keyword {word!r} outside {min_len}..={max_len} or lowercase ASCII start"
            )
        slot = keyword_hash(b, multiplier)
        if kw_hi[slot] != 0:
            raise SystemExit(f"error: hash collision on slot {slot} for {word!r}")
        kw_lo[slot] = sum(b[i] << (8 * i) for i in range(min(len(b), 8)))
        kw_hi[slot] = sum(b[i] << (8 * (i - 8)) for i in range(8, len(b))) | (len(b) << 24)
        kw_kind[slot] = f"Kind::{kind}"

    # Verify round-trip decoding for every keyword before emitting.
    for word, kind in kws:
        b = word.encode("ascii")
        slot = keyword_hash(b, multiplier)
        lo = sum(b[i] << (8 * i) for i in range(min(len(b), 8)))
        hi = sum(b[i] << (8 * (i - 8)) for i in range(8, len(b))) | (len(b) << 24)
        assert kw_lo[slot] == lo and kw_hi[slot] == hi and kw_kind[slot] == f"Kind::{kind}"

    lo_rows = "\n".join(
        "    " + ", ".join(f"0x{v:016x}" for v in kw_lo[i : i + 4]) + ","
        for i in range(0, 256, 4)
    )
    hi_rows = "\n".join(
        "    " + ", ".join(f"0x{v:08x}" for v in kw_hi[i : i + 6]) + ","
        for i in range(0, 256, 6)
    )
    kind_rows = "\n".join(
        "    " + ", ".join(kw_kind[i : i + 4]) + ","
        for i in range(0, 256, 4)
    )
    mask_lo = ", ".join(f"0x{(1 << (8 * min(n, 8))) - 1:016x}" for n in range(12))
    mask_hi = ", ".join(f"0x{(1 << (8 * max(0, n - 8))) - 1:08x}" for n in range(12))

    return "\n".join(
        [
            BEGIN_MARKER,
            f"// Source: .tools/tsrs/crates/tsrs_scanner/src/scanner.rs @ {PINNED_TSRS_REV} (Apache-2.0)",
            f"// Count: {len(kws)} keywords, len {min_len}..={max_len}, multiplier 0x{multiplier:08X} (0 collisions).",
            "// Encoding: KW_LO = bytes[0..min(len,8)] LE; KW_HI = bytes[8..len] LE | (len << 24) (0 => empty).",
            "// Regenerate/verify: python3 scripts/gen_kw_tables.py --write|--check",
            f"const KW_LO: [u64; 256] = [\n{lo_rows}\n];",
            f"const KW_HI: [u32; 256] = [\n{hi_rows}\n];",
            f"const KW_KIND: [Kind; 256] = [\n{kind_rows}\n];",
            f"const KW_MASK_LO: [u64; 12] = [\n    {mask_lo},\n];",
            f"const KW_MASK_HI: [u32; 12] = [\n    {mask_hi},\n];",
            END_MARKER,
        ]
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Verify generated tables match pinned TSRS")
    mode.add_argument("--write", action="store_true", help="Rewrite generated tables in target scanner.rt")
    ap.add_argument(
        "target",
        nargs="?",
        type=Path,
        default=DEFAULT_SCANNER_RT,
        help="Path to scanner.rt (default: src/scanner.rt)",
    )
    ap.add_argument(
        "--tsrs-repo",
        type=Path,
        default=DEFAULT_TSRS_REPO,
        help="Path to pinned TSRS checkout (default: .tools/tsrs)",
    )
    args = ap.parse_args()

    tsrs_repo = args.tsrs_repo
    tsrs_scanner = tsrs_repo / "crates" / "tsrs_scanner" / "src" / "scanner.rs"
    actual_rev = subprocess.check_output(
        ["git", "-C", str(tsrs_repo), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual_rev != PINNED_TSRS_REV:
        raise SystemExit(f"error: expected TSRS revision {PINNED_TSRS_REV}, found {actual_rev}")

    min_len, max_len, multiplier, kws = parse_tsrs_keywords(tsrs_scanner)
    block = render_tables(min_len, max_len, multiplier, kws)

    src = args.target.read_text(encoding="utf-8")
    pattern = re.escape(BEGIN_MARKER) + r".*?" + re.escape(END_MARKER)
    if not re.search(pattern, src, re.S):
        raise SystemExit(f"error: BEGIN/END markers not found in {args.target}")

    updated = re.sub(pattern, block, src, count=1, flags=re.S)
    if args.check:
        if updated != src:
            print(f"FAIL: {args.target} generated keyword tables differ from TSRS @ {PINNED_TSRS_REV}")
            return 1
        print(f"OK: {args.target} matches TSRS @ {PINNED_TSRS_REV} ({len(kws)} keywords, 0 collisions)")
        return 0

    args.target.write_text(updated, encoding="utf-8")
    print(f"Wrote {len(kws)} keywords to {args.target} (0 collisions, mult=0x{multiplier:08X})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
