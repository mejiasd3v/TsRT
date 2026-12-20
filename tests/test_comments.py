#!/usr/bin/env python3
"""Focused comment scanning regression test against TSRS and TsRT contracts."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENGINE = REPO_ROOT / "build" / "rts-o3"
DEFAULT_TSRS = REPO_ROOT / "build" / "tsrs-scan"
LS = b"\xe2\x80\xa8"  # UTF-8 U+2028
PS = b"\xe2\x80\xa9"  # UTF-8 U+2029


def build_combined_corpus() -> bytes:
    """Pack non-error comment boundary cases into one source file."""
    parts: list[bytes] = []

    # 8/16-byte alignment across LF, CR, CRLF, U+2028, U+2029, and consecutive comments.
    for n in range(24):
        pad = b"a" * n
        for tag, eol in (
            (b"lf", b"\n"),
            (b"cr", b"\r"),
            (b"crlf", b"\r\n"),
            (b"ls", LS),
            (b"ps", PS),
        ):
            parts.append(b"//" + pad + eol + b"id_" + tag + str(n).encode() + b";")
            parts.append(
                b"//" + pad + eol + b"//c" + pad + eol + b"cc_" + tag + str(n).encode() + b";"
            )

        # Block comments: single-line, false '*' before '*/', '*/' straddling 8/16-byte boundaries.
        parts.append(b"/*" + pad + b"*/b" + str(n).encode() + b";")
        parts.append(b"/*" + pad + b"*x*/bs" + str(n).encode() + b";")
        # Multi-line block comments (forces switch to post-newline close scan).
        parts.append(b"/*" + pad + b"\n" + pad + b"*y*/bm" + str(n).encode() + b";")
        parts.append(b"/*" + pad + b"\r\n" + pad + b"*/bc" + str(n).encode() + b";")
        parts.append(b"/*" + pad + LS + pad + b"*/bl" + str(n).encode() + b";")
        parts.append(b"/*" + pad + PS + pad + b"*/bp" + str(n).encode() + b";")

    # UTF-8 near misses (must NOT terminate line comments) and multi-byte text.
    near_misses = [
        b"\xe2\x80\xa7",  # U+2027
        b"\xe2\x80\xaa",  # U+202A
        b"\xe2\x81\xa8",  # U+2068
        "\u20ac".encode("utf-8"),  # € (E2 82 AC)
        "\u00e9".encode("utf-8"),  # é (C3 A9)
        "\u65e5\u672c\u8a9e".encode("utf-8"),  # 日本語
        "\U0001f680".encode("utf-8"),  # rocket emoji
    ]
    for idx, nm in enumerate(near_misses):
        for n in (0, 5, 6, 7, 8, 13, 14, 15, 16):
            pad = b"a" * n
            parts.append(
                b"//" + pad + nm + b"z\nul" + str(idx).encode() + b"_" + str(n).encode() + b";"
            )
            parts.append(
                b"/*" + pad + nm + b"z*/ub" + str(idx).encode() + b"_" + str(n).encode() + b";"
            )
            parts.append(
                b"/*"
                + pad
                + nm
                + b"\n"
                + nm
                + b"*/um"
                + str(idx).encode()
                + b"_"
                + str(n).encode()
                + b";"
            )

    # VT (\x0b), FF (\x0c), TAB (\t), and NUL (\x00) inside comments.
    for idx, cs in enumerate((b"\x0b", b"\x0c", b"\t", b"\x00", b"\t\x0b\x0c\t")):
        for n in (0, 6, 7, 8, 15, 16):
            pad = b"a" * n
            parts.append(
                b"//" + pad + cs + b"after\nct" + str(idx).encode() + b"_" + str(n).encode() + b";"
            )
            parts.append(
                b"/*" + pad + cs + b"after*/cb" + str(idx).encode() + b"_" + str(n).encode() + b";"
            )

    # Dense and alternating star runs (before and after newline), plus slash/star shapes.
    parts.extend(
        [
            b"/*" + b"*" * 64 + b"*/ds0;",
            b"/*" + b"*" * 64 + b"\n" + b"*" * 64 + b"*/ds1;",
            b"/*" + b"*a" * 32 + b"*/as0;",
            b"/*" + b"*a" * 32 + b"\n" + b"*a" * 32 + b"*/as1;",
            b"/**/s0;",
            b"/***/s1;",
            b"/*/*/s2;",
            b"/*/**/s3;",
            b"/**//**/s4;",
            b"/*a*///b\ns5;",
            b"/*a*/\r\n/*b*/\r\n//c\r\ns6;",
            b"a/*b*/a/*c*/a/**/a/*d*/a;",
            b"a/b;a/=b;a / b;a/ /*c*/ b;a/ //c\nb;",
            b"// a */ b\ns7;",
            b"let z = 1;\n/*b*/c;",
            b"a /",  # trailing slash at EOF (no newline)
        ]
    )

    # Borrow-regression cases (`*+/`, `*++/`, etc.) across all 8/16-byte word offsets,
    # including real `*/` later in the same word, CRLF, and chained comments.
    borrow_pats = [
        b"*+/",
        b"*++/",
        b"**+/",
        b"***+/",
        b"*+*/",
        b"*+/*/",
        b"*+/*+/",
        b"/*+/",
        b"*.*/",
        b"*/./",
        b"*/+/",
        b"*)/",
        b"*0/",
    ]
    for n in range(24):
        pad = b"a" * n
        for pidx, pat in enumerate(borrow_pats):
            tag = str(pidx).encode() + b"_" + str(n).encode()
            parts.append(b"/*" + pad + pat + b"*/bsl" + tag + b";")
            parts.append(b"/*" + pad + pat + pad + b"*/bsp" + tag + b";")
            parts.append(b"/*\n" + pad + pat + b"*/bmn" + tag + b";")
            parts.append(b"/*\r\n" + pad + pat + b"*/bmc" + tag + b";")
            parts.append(b"/*\r" + pad + pat + b"*/bmr" + tag + b";")
            parts.append(b"/*" + LS + pad + pat + b"*/bml" + tag + b";")
            parts.append(b"/*" + PS + pad + pat + b"*/bmp" + tag + b";")
            parts.append(b"//c\n/*" + pad + pat + b"z*/bch" + tag + b";")
            parts.append(b"/*x*//*y\r\n" + pad + pat + b"z*/bcn" + tag + b";")

    parts.extend(
        [
            b"/**\n * a *+/ b\n * c *++/ d\n */jsdoc_bp;",
            b"/*\r\n**+/*/chain_bp0;",
            b"/*\n*+/\r\n*++/\n*/chain_bp1;",
            b"/*\n*+/*/same_w0;",
            b"/*\na*+/*/same_w1;",
            b"/*\nab*+/*/same_w2;",
            b"/*\nabc*+/*/same_w3;",
            b"/*\n*++/*/same_w4;",
            b"/*\n*+/ *+/ */same_w5;",
            b"//x\r\n/**+/\r\n*/chain_bp2;",
        ]
    )
    return b"\n".join(parts)


def run_cmd(exe: Path, args: list[str]) -> tuple[int, bytes, bytes]:
    r = subprocess.run([str(exe), *args], capture_output=True)
    return r.returncode, r.stdout, r.stderr


def check_dump(label: str, path: Path, engine: Path, tsrs: Path) -> None:
    ref = run_cmd(tsrs, [str(path), "0"])
    got = run_cmd(engine, [str(path), "0"])
    if ref[0] != 0 or got[0] != 0 or ref[1] != got[1]:
        raise AssertionError(
            f"FAIL [{label}]\n"
            f"  tsrs   rc={ref[0]} len={len(ref[1])} err={ref[2]!r}\n"
            f"  engine rc={got[0]} len={len(got[1])} err={got[2]!r}"
        )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--engine", type=Path, default=DEFAULT_ENGINE, help="Scanner binary (default: build/rts-o3)"
    )
    ap.add_argument(
        "--tsrs", type=Path, default=DEFAULT_TSRS, help="TSRS binary (default: build/tsrs-scan)"
    )
    ap.add_argument(
        "--error-ref",
        type=Path,
        default=None,
        help="Optional prior TsRT binary for byte-identical truncated-UTF-8/error parity",
    )
    args = ap.parse_args()

    checks = 0
    with tempfile.TemporaryDirectory(prefix="tsrt-comment-reg-") as td:
        tmp = Path(td)

        # 1. Combined positive dump corpus vs TSRS.
        combined = tmp / "combined.ts"
        combined.write_bytes(build_combined_corpus())
        check_dump("combined", combined, args.engine, args.tsrs)
        checks += 1

        # 2. Line comment EOF boundaries (0..23 covering 8/16-byte word tails).
        for n in (0, 1, 6, 7, 8, 14, 15, 16, 17, 23):
            f = tmp / f"line_eof_{n}.ts"
            f.write_bytes(b"//" + b"a" * n)
            check_dump(f"line_eof_{n}", f, args.engine, args.tsrs)
            checks += 1

        # 3. Unterminated block comment diagnostics (TsRT explicitly rejects these with exit 1).
        unterm_cases: list[tuple[str, bytes, bytes]] = [
            ("unterm_empty", b"/*", b"1:1 unsupported: unterminated comment"),
            ("unterm_slash", b"/*/", b"1:1 unsupported: unterminated comment"),
            ("unterm_star", b"/*a*", b"1:1 unsupported: unterminated comment"),
            ("unterm_after_line", b"//a\n/*", b"2:1 unsupported: unterminated comment"),
            ("unterm_after_consec_line", b"//a\n//b\n/* unterm", b"3:1 unsupported: unterminated comment"),
            ("unterm_after_consec_block", b"/*a*/\r\n/*b*/\r\n/* unterm", b"3:1 unsupported: unterminated comment"),
            ("unterm_after_nl_and_star", b"/*a\nb*c", b"1:1 unsupported: unterminated comment"),
            ("unterm_len_7", b"/*" + b"a" * 7, b"1:1 unsupported: unterminated comment"),
            ("unterm_len_8", b"/*" + b"a" * 8, b"1:1 unsupported: unterminated comment"),
            ("unterm_len_15", b"/*" + b"a" * 15, b"1:1 unsupported: unterminated comment"),
            ("unterm_len_16", b"/*" + b"a" * 16, b"1:1 unsupported: unterminated comment"),
            ("unterm_ml_star_plus_slash", b"/*\n *+/ trailing", b"1:1 unsupported: unterminated comment"),
            ("unterm_crlf_star_plus_slash", b"/*\r\n**+/ trailing", b"1:1 unsupported: unterminated comment"),
            ("unterm_ml_star_plus_plus_slash", b"/*\n*++/ trailing", b"1:1 unsupported: unterminated comment"),
            ("unterm_chain_star_plus_slash", b"//a\n/* *+/ trailing", b"2:1 unsupported: unterminated comment"),
            ("unterm_ls_star_plus_slash", b"/*" + LS + b"*+/ trailing", b"1:1 unsupported: unterminated comment"),
            ("unterm_sl_star_plus_slash", b"/* *+/ trailing", b"1:1 unsupported: unterminated comment"),
        ]
        for name, raw, expected_err in unterm_cases:
            f = tmp / f"{name}.ts"
            f.write_bytes(raw)
            got = run_cmd(args.engine, [str(f), "0"])
            if got[0] != 1 or got[1] != b"" or expected_err not in got[2]:
                raise AssertionError(
                    f"FAIL [{name}]: expected rc=1 stderr containing {expected_err!r}, got {got!r}"
                )
            if args.error_ref is not None:
                ref = run_cmd(args.error_ref, [str(f), "0"])
                if got != ref:
                    raise AssertionError(f"FAIL [{name}] vs error-ref: got={got!r} ref={ref!r}")
            checks += 1

        # 4. Preceding-line-break ASI and division semantics in compiler mode (exact tsc 7.1.2 parity).
        #    Note: U+2028/U+2029 inside comments are intentionally not asserted in
        #    compiler mode because scanner::line_and_column only tracks ASCII LF/CR.
        compiler_cases: list[tuple[str, str, int, bytes, bytes]] = [
            (
                "ret_same_line_block",
                "function f(): number { return /* c */ 1; }\n",
                0,
                b'"use strict";\nfunction f() { return /* c */ 1; }\n',
                b"",
            ),
            (
                "ret_multiline_block",
                "function f(): number { return /* \n */ 1; }\n",
                2,
                b'"use strict";\nfunction f() {\n    return; /*\n     */\n    1;\n}\n',
                b"1:24 TS2322\n",
            ),
            (
                "ret_crlf_block",
                "function f(): number { return /* \r\n */ 1; }\n",
                2,
                b'"use strict";\nfunction f() {\n    return; /*\n     */\n    1;\n}\n',
                b"1:24 TS2322\n",
            ),
            (
                "ret_cr_block",
                "function f(): number { return /* \r */ 1; }\n",
                2,
                b'"use strict";\nfunction f() {\n    return; /*\n     */\n    1;\n}\n',
                b"1:24 TS2322\n",
            ),
            (
                "ret_line_comment",
                "function f(): number { return // c\n1; }\n",
                2,
                b'"use strict";\nfunction f() {\n    return; // c\n    1;\n}\n',
                b"1:24 TS2322\n",
            ),
            (
                "div_and_comments",
                "let a: number = 10 / 2; // div\nlet b: number = /* x */ a / 5;\n",
                0,
                b'"use strict";\nlet a = 10 / 2; // div\nlet b = /* x */ a / 5;\n',
                b"",
            ),
        ]
        for name, text, want_rc, want_js, want_err in compiler_cases:
            f = tmp / f"{name}.ts"
            f.write_bytes(text.encode("utf-8"))
            got = run_cmd(args.engine, [str(f)])
            if got != (want_rc, want_js, want_err):
                raise AssertionError(
                    f"FAIL [compiler {name}]: expected {(want_rc, want_js, want_err)!r}, got {got!r}"
                )
            checks += 1

        # 5. Optional raw truncated-UTF-8 parity vs prior TsRT scanner.
        if args.error_ref is not None:
            raw_cases = [
                ("line_bare_e2_eof", b"//\xe2"),
                ("line_e2_80_eof", b"//\xe2\x80"),
                ("line_e2_80_pad7", b"//aaaaaaa\xe2\x80"),
                ("line_e2_e2_u2028", b"//\xe2\xe2\x80\xa8x"),
                ("block_bare_e2_eof", b"/*\xe2"),
                ("block_e2_80_eof", b"/*\xe2\x80"),
            ]
            for name, raw in raw_cases:
                f = tmp / f"{name}.ts"
                f.write_bytes(raw)
                got = run_cmd(args.engine, [str(f), "0"])
                ref = run_cmd(args.error_ref, [str(f), "0"])
                if got != ref:
                    raise AssertionError(f"FAIL [{name}] vs error-ref: got={got!r} ref={ref!r}")
                checks += 1

    print(f"PASS: {checks} comment regression checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
