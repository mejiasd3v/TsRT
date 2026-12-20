#!/usr/bin/env python3
"""Focused keyword lookup regression check against TSRS (same-slot near misses & EOF boundaries)."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENGINE = REPO_ROOT / "build" / "rts-o3"
DEFAULT_TSRS = REPO_ROOT / "build" / "tsrs-scan"
DEFAULT_TSRS_SCANNER = REPO_ROOT / ".tools" / "tsrs" / "crates" / "tsrs_scanner" / "src" / "scanner.rs"


def keyword_hash(word: bytes, multiplier: int) -> int:
    x = len(word) | (word[0] << 8) | (word[1] << 16) | (word[-1] << 24)
    return ((x * multiplier) & 0xFFFFFFFF) >> 24


def load_keywords(scanner_rs: Path) -> tuple[int, list[tuple[str, str]]]:
    text = scanner_rs.read_text(encoding="utf-8")
    m_mul = re.search(r"const KEYWORD_HASH_MULTIPLIER:\s*u32\s*=\s*(0x[0-9A-Fa-f_]+);", text)
    m_blk = re.search(r"keywords!\s*\{(.*?)\n\}", text, re.S)
    if not (m_mul and m_blk):
        raise SystemExit(f"error: failed to parse keywords from {scanner_rs}")
    multiplier = int(m_mul.group(1).replace("_", ""), 16)
    kws = re.findall(r'"([^"]+)"\s*=>\s*(\w+)\s*,', m_blk.group(1))
    return multiplier, kws


def check_dump(label: str, data: bytes, engine: Path, tsrs: Path, tmp_dir: Path) -> None:
    path = tmp_dir / "case.ts"
    path.write_bytes(data)
    ref = subprocess.run([str(tsrs), str(path), "0"], capture_output=True)
    got = subprocess.run([str(engine), str(path), "0"], capture_output=True)
    if ref.returncode != 0 or got.returncode != 0 or ref.stdout != got.stdout:
        raise AssertionError(
            f"FAIL [{label}] input={data!r}\n"
            f"  tsrs   rc={ref.returncode} out={ref.stdout!r} err={ref.stderr!r}\n"
            f"  engine rc={got.returncode} out={got.stdout!r} err={got.stderr!r}"
        )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--engine", type=Path, default=DEFAULT_ENGINE, help="Scanner binary (default: build/rts-o3)")
    ap.add_argument("--tsrs", type=Path, default=DEFAULT_TSRS, help="TSRS binary (default: build/tsrs-scan)")
    ap.add_argument(
        "--tsrs-scanner",
        type=Path,
        default=DEFAULT_TSRS_SCANNER,
        help="Path to TSRS scanner.rs",
    )
    ap.add_argument(
        "--error-ref",
        type=Path,
        default=None,
        help="Optional prior TsRT scanner binary to assert identical unsupported-input errors",
    )
    args = ap.parse_args()

    multiplier, kws = load_keywords(args.tsrs_scanner)
    kw_set = {w for w, _ in kws}
    by_slot = {keyword_hash(w.encode("ascii"), multiplier): w for w, _ in kws}
    assert len(by_slot) == len(kws), "expected collision-free TSRS keyword set"

    cases = 0
    same_slot_cols = 0
    cross_len_cols = 0
    with tempfile.TemporaryDirectory(prefix="tsrt-kw-reg-") as td:
        tmp = Path(td)

        # 1. All keywords (len 2..=11, incl. shortest and longest) across the 0..=12 byte EOF boundary.
        for w, _ in kws:
            wb = w.encode("ascii")
            for tlen in range(13):
                tail = b"" if tlen == 0 else b";" + (b"x" * (tlen - 1))
                check_dump(f"kw-{w}-t{tlen}", wb + tail, args.engine, args.tsrs, tmp)
                cases += 1

        # 2. Same-slot interior mutations (same len, b0, b1, blast) and cross-length collisions
        #    for every occupied slot, tested at both EOF and >=12-byte fast-path boundary.
        for w, _ in kws:
            h = keyword_hash(w.encode("ascii"), multiplier)
            col = None
            if len(w) >= 4:
                for ch in "zxqvjk":
                    cand = w[:2] + ch + w[3:]
                    if cand not in kw_set and keyword_hash(cand.encode("ascii"), multiplier) == h:
                        col = cand
                        break
            else:
                for c0 in "abcdefghijklmnopqrstuvwxyz":
                    if col:
                        break
                    for c1 in "abcdefghijklmnopqrstuvwxyz0123456789_$":
                        cand = c0 + c1
                        if cand not in kw_set and keyword_hash(cand.encode("ascii"), multiplier) == h:
                            col = cand
                            break
            assert col is not None, f"no collision candidate found for {w!r}"
            cb = col.encode("ascii")
            for tlen in (0, 1, 4, 8, 11, 12):
                tail = b"" if tlen == 0 else b";" + (b"a" * (tlen - 1))
                check_dump(f"col-{w}-{col}-t{tlen}", cb + tail, args.engine, args.tsrs, tmp)
                cases += 1
            same_slot_cols += 1

        for c0 in "abcdefghijklmnopqrstuvwxyz":
            if cross_len_cols >= 85:
                break
            for c1 in "abcdefghijklmnopqrstuvwxyz":
                if cross_len_cols >= 85:
                    break
                for c2 in "0123456789_":
                    for clen in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11):
                        if clen == 2:
                            cand = c0 + c1
                        elif clen == 3:
                            cand = c0 + c1 + c2
                        else:
                            cand = c0 + c1 + ("x" * (clen - 3)) + c2
                        if cand in kw_set:
                            continue
                        h = keyword_hash(cand.encode("ascii"), multiplier)
                        if h in by_slot and len(by_slot[h]) != clen:
                            cb = cand.encode("ascii")
                            check_dump(f"xlen-{by_slot[h]}-{cand}-eof", cb, args.engine, args.tsrs, tmp)
                            check_dump(f"xlen-{by_slot[h]}-{cand}-pad", cb + b";abcdefghijk", args.engine, args.tsrs, tmp)
                            cases += 2
                            cross_len_cols += 1
                            if cross_len_cols >= 85:
                                break

        # 3. Near-miss boundaries (prefix, suffix, case flip, 1-char, 12-char).
        near_misses = {
            "a", "i", "f", "r", "c", "If", "IN", "Return", "CONSTRUCTOR",
            "constructo", "constructor1", "constructor_", "implement", "implements$",
            "instanceo", "instanceof0", "returm", "funtion", "swtich", "defau1t",
        }
        for nm in sorted(near_misses):
            nb = nm.encode("ascii")
            check_dump(f"nm-{nm}-eof", nb, args.engine, args.tsrs, tmp)
            check_dump(f"nm-{nm}-pad", nb + b";abcdefghijk", args.engine, args.tsrs, tmp)
            cases += 2

        # 4. Dense file containing all 85 keywords at EOF with 0..=12 trailing spaces.
        joined = " ".join(w for w, _ in kws).encode("ascii")
        for tlen in range(13):
            check_dump(f"all85-t{tlen}", joined + (b" " * tlen), args.engine, args.tsrs, tmp)
            cases += 1

        # 5. U+2028/U+2029 line separators terminate ASCII identifiers and private identifiers.
        for sep_name, sep in (("ls", b"\xe2\x80\xa8"), ("ps", b"\xe2\x80\xa9")):
            for prefix in (b"let", b"return", b"foo", b"#priv"):
                check_dump(f"{prefix.decode()}-{sep_name}", prefix + sep + b"x", args.engine, args.tsrs, tmp)
                cases += 1

        # 6. Unsupported non-ASCII / escape / truncated 0xE2 tails still fail.
        for bad in (
            b"return\\u0061",
            b"const\xc3\xa9",
            b"#if\\u0061",
            b"let\xe2",
            b"let\xe2\x80",
            b"let\xe2\x80\xa7x",
            b"#a\xe2\x80\xa7x",
            b"#\xe2\x80\xa8x",
        ):
            p = tmp / "err.ts"
            p.write_bytes(bad)
            got = subprocess.run([str(args.engine), str(p), "0"], capture_output=True)
            assert got.returncode != 0, f"expected failure for {bad!r}, got {got}"
            if args.error_ref is not None:
                ref = subprocess.run([str(args.error_ref), str(p), "0"], capture_output=True)
                assert (ref.returncode, ref.stdout, ref.stderr) == (got.returncode, got.stdout, got.stderr), (
                    bad, ref, got
                )
            cases += 1

    print(
        f"PASS: {cases} keyword regression cases "
        f"({len(kws)} keywords, {same_slot_cols}/{len(kws)} same-slot collisions, "
        f"{cross_len_cols} cross-length collisions, {len(near_misses)} near misses, 0..12 EOF tails)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
