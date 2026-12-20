#!/usr/bin/env python3
"""Focused numeric literal and string escape validation regression tests."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENGINE = REPO_ROOT / "build" / "rts-o3"
DEFAULT_TSRS = REPO_ROOT / "build" / "tsrs-scan"
TSC = REPO_ROOT / "tests" / "node_modules" / ".bin" / "tsc"
TSC_FLAGS = [
    "--ignoreConfig",
    "--strict",
    "--target",
    "es2026",
    "--module",
    "esnext",
    "--moduleDetection",
    "legacy",
    "--newLine",
    "lf",
    "--pretty",
    "false",
    "--skipLibCheck",
    "--types",
    "",
]

INVALID_CASES: list[tuple[str, str, bytes]] = [
    ("exp_eof", "1e", b"1:1 unsupported: digit expected in exponent"),
    ("exp_upper_semi", "1E;", b"1:1 unsupported: digit expected in exponent"),
    ("exp_plus_eof", "1e+", b"1:1 unsupported: digit expected in exponent"),
    ("exp_minus_semi", "1e-;", b"1:1 unsupported: digit expected in exponent"),
    ("exp_frac_plus", "1.5e+;", b"1:1 unsupported: digit expected in exponent"),
    ("exp_sep_only", "1e_;", b"1:1 unsupported: digit expected in exponent"),
    ("hex_eof", "0x", b"1:1 unsupported: hexadecimal digit expected"),
    ("hex_upper_semi", "0X;", b"1:1 unsupported: hexadecimal digit expected"),
    ("hex_sep_only", "0x_;", b"1:1 unsupported: hexadecimal digit expected"),
    ("bin_eof", "0b", b"1:1 unsupported: binary digit expected"),
    ("bin_sep_only", "0B_;", b"1:1 unsupported: binary digit expected"),
    ("oct_eof", "0o", b"1:1 unsupported: octal digit expected"),
    ("oct_sep_only", "0O_;", b"1:1 unsupported: octal digit expected"),
    ("uni_bad_digit", '"\\u000G"', b"1:1 unsupported: invalid escape sequence"),
    ("uni_short", '"\\u00";', b"1:1 unsupported: invalid escape sequence"),
    ("uni_bare", '"\\u";', b"1:1 unsupported: invalid escape sequence"),
    ("uni_brace_empty", '"\\u{}";', b"1:1 unsupported: invalid escape sequence"),
    ("uni_brace_bad_digit", '"\\u{1G}";', b"1:1 unsupported: invalid escape sequence"),
    ("uni_brace_overflow", '"\\u{110000}";', b"1:1 unsupported: invalid escape sequence"),
    ("uni_brace_huge", '"\\u{FFFFFFFFFFFFFFFF}";', b"1:1 unsupported: invalid escape sequence"),
    ("hex_esc_bad_digit", '"\\x0G";', b"1:1 unsupported: invalid escape sequence"),
    ("hex_esc_short", '"\\x1";', b"1:1 unsupported: invalid escape sequence"),
    ("hex_esc_bare", '"\\x";', b"1:1 unsupported: invalid escape sequence"),
]

VALID_CASES: list[tuple[str, str]] = [
    ("exp_zero", "const a = 1e0;\n"),
    ("exp_plus", "const a = 1e+0;\n"),
    ("exp_minus", "const a = 1e-0;\n"),
    ("exp_frac_signed", "const a = 1.5e+10;\n"),
    ("exp_dot_signed", "const a = 1.e-2;\n"),
    ("exp_zero_base", "const a = 0e1;\n"),
    ("hex_zero", "const a = 0x0;\n"),
    ("hex_mixed", "const a = 0x1aF;\n"),
    ("bin_valid", "const a = 0b10;\n"),
    ("oct_valid", "const a = 0o77;\n"),
    ("uni_4", 'const a = "\\u0041";\n'),
    ("uni_brace", 'const a = "\\u{41}";\n'),
    ("uni_brace_max", 'const a = "\\u{10FFFF}";\n'),
    ("uni_brace_leading_zeros", 'const a = "\\u{000000041}";\n'),
    ("hex_esc", 'const a = "\\x41";\n'),
    ("escaped_backslash", 'const a = "\\\\";\n'),
    ("escaped_backslash_u", 'const a = "\\\\u000G";\n'),
    ("escaped_backslash_x", 'const a = "\\\\x0G";\n'),
]


def run_cmd(exe: Path, args: list[str]) -> tuple[int, bytes, bytes]:
    r = subprocess.run([str(exe), *args], capture_output=True)
    return r.returncode, r.stdout, r.stderr


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--engine", type=Path, default=DEFAULT_ENGINE)
    ap.add_argument("--tsrs", type=Path, default=DEFAULT_TSRS)
    args = ap.parse_args()

    check_tsrs = args.tsrs.is_file()
    check_tsc = TSC.is_file()
    checks = 0

    with tempfile.TemporaryDirectory(prefix="tsrt-lit-reg-") as td:
        tmp = Path(td)

        # 1. Invalid literals/escapes: compiler rejects with exit 1 and no JS;
        #    scanner mode preserves exact TSRS token stream.
        for name, src, want_err in INVALID_CASES:
            p = tmp / f"{name}.ts"
            p.write_text(src, encoding="utf-8")
            got = run_cmd(args.engine, [str(p)])
            if got[0] != 1 or got[1] != b"" or want_err not in got[2]:
                raise AssertionError(
                    f"FAIL [invalid {name}]: expected rc=1 empty stdout stderr~={want_err!r}, got {got!r}"
                )
            if check_tsrs:
                sr = run_cmd(args.engine, [str(p), "0"])
                tr = run_cmd(args.tsrs, [str(p), "0"])
                if sr != tr:
                    raise AssertionError(f"FAIL [scanner {name}]: engine={sr!r} tsrs={tr!r}")
            checks += 1

        # 2. Valid neighbors: compiler accepts cleanly and matches tsc 7.1.2 JS bytes.
        for name, src in VALID_CASES:
            p = tmp / f"{name}.ts"
            p.write_text(src, encoding="utf-8")
            got = run_cmd(args.engine, [str(p)])
            if got[0] != 0 or got[2] != b"":
                raise AssertionError(f"FAIL [valid {name}]: expected rc=0 empty stderr, got {got!r}")
            if check_tsc:
                rt = subprocess.run(
                    [str(TSC.resolve()), *TSC_FLAGS, "--outDir", str(tmp), str(p.resolve())],
                    cwd=REPO_ROOT / "tests",
                    capture_output=True,
                )
                want_js = (tmp / f"{name}.js").read_bytes()
                if rt.returncode != 0 or got[1] != want_js:
                    raise AssertionError(
                        f"FAIL [valid tsc {name}]: tsc_rc={rt.returncode} want={want_js!r} got={got[1]!r}"
                    )
            checks += 1

    print(
        f"PASS: {checks} literal/escape regression checks "
        f"(invalid={len(INVALID_CASES)}, valid={len(VALID_CASES)}, tsrs={check_tsrs}, tsc={check_tsc})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
