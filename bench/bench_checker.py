#!/usr/bin/env python3
"""Differential type-checker harness and benchmark runner for TsRT/TSRS.

Pure Python stdlib. Reuses bench/bench.py's timing, CPU pinning, IQR helper,
and C wait4(2) RSS shim (bench/rusage_shim.c), bench/bench_parser.py's
controlled syntax-rejection helper, and bench/bench_binder.py's shared tsc
config, SyntaxKind constants, trivia stripper, summary parser, and wall
summarizer without modifying any existing harness file.

Modes:
  - Standard (default): measures full parse + bind + check + observe/checksum
    loop via wait4(2) wall/CPU time and peak RSS.
      tsrs:        build/tsrs-check FILE.ts REPEATS
      rattle/host: build/rts-{o3,host} --check FILE.ts REPEATS
  - Phase timing (--check-time, opt-in): measures monotonic checker-only
    nanoseconds reported on stderr (`^check_ns [1-9][0-9]*\\n$`) with identical
    stdout `<total_rows> <checksum>\\n`. Wall/RSS remain owned by the separate
    uninstrumented standard run (no subtraction).
      all engines: EXE --check-time FILE.ts REPEATS   (REPEATS >= 1)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import resource
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

import bench as sb  # noqa: E402
import bench_binder as bb  # noqa: E402
import bench_parser as bp  # noqa: E402
import combined_workloads as cw  # noqa: E402
import members_workloads as mw  # noqa: E402
import structural_workloads as sw  # noqa: E402

CHECKER_CORPUS_DIR = BENCH_DIR / "checker-corpus"
VALID_CORPUS_DIR = CHECKER_CORPUS_DIR / "valid"
ERRORS_CORPUS_DIR = CHECKER_CORPUS_DIR / "errors"
MANIFEST_PATH = CHECKER_CORPUS_DIR / "manifest.json"
DEFAULT_WORKLOAD_DIR = sb.REPO_ROOT / "build" / "checker-harness" / "workloads"
DEFAULT_STRUCTURAL_WORKLOAD_DIR = (
    sb.REPO_ROOT / "build" / "checker-harness" / "structural-workloads"
)
DEFAULT_COMBINED_WORKLOAD_DIR = DEFAULT_WORKLOAD_DIR.parent / "combined-workloads"
DEFAULT_MEMBERS_WORKLOAD_DIR = DEFAULT_WORKLOAD_DIR.parent / "members-workloads"

ALL_WORKLOADS = (
    "typed_decls",
    "inference_chains",
    "functions_calls",
    "forward_returns",
    "heldout_large",
)

NUM_FIELDS = 4
VALID_DECL_KINDS = frozenset(
    (bb.KIND_PARAMETER, bb.KIND_VARIABLE_DECLARATION, bb.KIND_FUNCTION_DECLARATION)
)
TYPE_TAG_NAMES = {
    1: "number",
    2: "string",
    3: "boolean",
    4: "void",
    5: "any",
    6: "undefined",
    7: "never",
    8: "unknown",
    9: "null",
    10: "object",
    11: "array",
    12: "union",
    13: "type parameter",
    14: "tuple",
}
CONFORMANCE_CALLABLE_TAG = 15

CHECK_DIAG_RE = re.compile(r"^TS([0-9]+) ([1-9][0-9]*) ([1-9][0-9]*)$")
CHECK_NS_RE = re.compile(rb"^check_ns ([1-9][0-9]*)\n$")
ROW_FIELDS = tuple[int, int, int, int]

# Focused mutation cases testing real checking (not hardcoded/shortcut behavior).
TYPE_FLIP_CASES = (
    (b"const mutVal = 42;\n", 1),
    (b'const mutVal = "str";\n', 2),
    (b"const mutVal = true;\n", 3),
)
BODY_MUTATION_CASES: tuple[tuple[str, bytes, list[str]], ...] = (
    (
        "bad_return_expr",
        b'function mRet(x: number): number { return "bad"; }\n',
        ["TS2322 1 36"],
    ),
    (
        "bad_forward_arg",
        b'const mCall = mCallee("bad");\nfunction mCallee(n: number): number { return n + 1; }\n',
        ["TS2345 1 23"],
    ),
    (
        "bad_operator",
        b"const mOp = true + 1;\n",
        ["TS2365 1 13"],
    ),
    (
        "missing_ident",
        b"const mMiss = noSuchName + 1;\n",
        ["TS2304 1 15"],
    ),
)
UNSUPPORTED_SUBSET_SNIPPETS = (
    "declare const indexed: { [key: string]: number }; const xs = { ...indexed };",
    "function f() { return 1;",
    "let n: Date = 2;",
)


def engine_args(eng: sb.Engine, path: Path, repeats: int, check_time: bool = False) -> list[str]:
    if check_time:
        if repeats <= 0:
            raise ValueError("--check-time requires REPEATS >= 1")
        return ["--check-time", str(path), str(repeats)]
    if eng.name == "tsrs":
        return [str(path), str(repeats)]
    return ["--check", str(path), str(repeats)]


def parse_check_dump(
    data: bytes,
    src_bytes: bytes,
    *,
    allow_empty: bool = False,
    conformance_lib: bool = False,
) -> list[ROW_FIELDS]:
    """Parse and structurally validate a 4-field LF-terminated checker dump."""
    file_len = len(src_bytes)
    if b"\r" in data:
        raise ValueError("checker dump contains CR byte (must be LF-terminated)")
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"checker dump is not valid ASCII: {exc}") from exc

    if not text:
        if not allow_empty:
            raise ValueError("checker dump is empty (expected at least one declaration row)")
        return []
    if not text.endswith("\n"):
        raise ValueError("checker dump is missing trailing LF newline")

    rows: list[ROW_FIELDS] = []
    for lineno, line in enumerate(text.split("\n")[:-1], 1):
        parts = line.split(" ")
        if len(parts) != NUM_FIELDS or any(not bb.UNSIGNED_DEC_RE.match(p) for p in parts):
            raise ValueError(
                f"check dump line {lineno}: expected {NUM_FIELDS} unsigned decimal fields, got {line!r}"
            )
        vals = tuple(int(p) for p in parts)
        if any(v > bb.U64_MAX for v in vals):
            raise ValueError(f"check dump line {lineno}: field exceeds u64 range: {line!r}")

        decl_kind, name_pos, name_end, type_tag = vals
        if decl_kind not in VALID_DECL_KINDS:
            raise ValueError(f"check dump line {lineno}: invalid declaration_kind {decl_kind}")
        if name_pos > name_end or name_end > file_len:
            raise ValueError(
                f"check dump line {lineno}: invalid name span {name_pos}..{name_end} (file_len={file_len})"
            )
        if type_tag not in TYPE_TAG_NAMES and not (conformance_lib and type_tag == CONFORMANCE_CALLABLE_TAG):
            raise ValueError(
                f"check dump line {lineno}: invalid type_tag {type_tag}"
            )
        ident = bb.strip_leading_trivia(src_bytes, name_pos, name_end)
        if not ident:
            raise ValueError(
                f"check dump line {lineno}: empty identifier text at {name_pos}..{name_end}"
            )
        rows.append(vals)  # type: ignore[arg-type]

    return rows


def compute_check_checksum(rows: list[ROW_FIELDS], repeats: int = 1) -> tuple[int, int]:
    """Compute (total_rows, u64_checksum) across `repeats` passes in O(len(rows))."""
    if repeats < 0:
        raise ValueError(f"repeats must be non-negative, got {repeats}")
    mask = sb.MASK64
    single = 0
    for row in rows:
        for field in row:
            single = (single * 31 + field) & mask

    if repeats == 0:
        return 0, 0
    if repeats == 1:
        return len(rows), single

    mult = pow(31, NUM_FIELDS * len(rows), bb.U64_MOD)
    checksum = 0
    for _ in range(repeats):
        checksum = (checksum * mult + single) & mask
    return len(rows) * repeats, checksum


def parse_check_ns(stderr: bytes, wall_ns: int) -> int:
    """Validate and parse exact `^check_ns [1-9][0-9]*\\n$` stderr payload."""
    m = CHECK_NS_RE.fullmatch(stderr)
    if not m:
        raise ValueError(
            f"invalid --check-time stderr (expected '^check_ns [1-9][0-9]*\\n$'), got {stderr!r}"
        )
    check_ns = int(m.group(1))
    if check_ns <= 0 or check_ns > bb.U64_MAX:
        raise ValueError(f"check_ns out of positive u64 range: {check_ns}")
    if check_ns >= wall_ns:
        raise ValueError(f"check_ns ({check_ns}) must be < process wall_ns ({wall_ns})")
    return check_ns


def diagnostic_line_lengths(src_bytes: bytes) -> list[int]:
    """Count UTF-16 units on each decoded source line, excluding a leading BOM."""
    lines = re.split(r"\r\n|[\r\n\u2028\u2029]", src_bytes.decode("utf-8-sig"))
    return [len(line.encode("utf-16-le")) // 2 for line in lines]


def parse_check_diagnostics(stderr: bytes, src_bytes: bytes) -> list[str]:
    """Validate sorted, deduped `TS<code> <line> <column>` LF-terminated diagnostics."""
    if b"\r" in stderr:
        raise ValueError(f"checker diagnostics contain CR byte: {stderr!r}")
    try:
        text = stderr.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"checker diagnostics not valid ASCII: {exc}") from exc
    if not text or not text.endswith("\n"):
        raise ValueError(f"checker diagnostics must be non-empty and LF-terminated: {stderr!r}")

    text_low = text.lower()
    for marker in bp.BAD_REJECT_MARKERS:
        if marker in text_low:
            raise ValueError(f"non-checker failure marker ({marker!r}) in stderr: {text!r}")

    line_lens = diagnostic_line_lengths(src_bytes)
    lines = text.split("\n")[:-1]
    keys: list[tuple[int, int, int]] = []
    seen: set[tuple[int, int, int]] = set()
    for lineno, line in enumerate(lines, 1):
        m = CHECK_DIAG_RE.match(line)
        if not m:
            raise ValueError(
                f"checker diagnostic line {lineno}: expected 'TS<code> <line> <column>', got {line!r}"
            )
        code = int(m.group(1))
        row = int(m.group(2))
        col = int(m.group(3))
        if row > len(line_lens):
            raise ValueError(
                f"checker diagnostic line {lineno}: line {row} out of range (max {len(line_lens)})"
            )
        if col > line_lens[row - 1] + 1:
            raise ValueError(
                f"checker diagnostic line {lineno}: column {col} out of range for line {row} "
                f"(len={line_lens[row - 1]})"
            )
        key = (row, col, code)
        if key in seen:
            raise ValueError(f"checker diagnostic line {lineno}: duplicate diagnostic {line!r}")
        seen.add(key)
        keys.append(key)

    if keys != sorted(keys):
        raise ValueError(
            f"checker diagnostics are not sorted by (line, column, code): {lines!r}"
        )
    return lines


def first_dump_diff(ref_bytes: bytes, got_bytes: bytes, src_bytes: bytes) -> str:
    ref_lines = ref_bytes.decode("utf-8", errors="replace").splitlines()
    got_lines = got_bytes.decode("utf-8", errors="replace").splitlines()
    limit = min(len(ref_lines), len(got_lines))
    for idx in range(limit):
        if ref_lines[idx] != got_lines[idx]:
            snippet = ""
            parts = ref_lines[idx].split(" ")
            if len(parts) == NUM_FIELDS and all(p.isdigit() for p in parts):
                s, e = int(parts[1]), int(parts[2])
                if 0 <= s <= e <= len(src_bytes) and e - s <= 80:
                    snippet = f" name={src_bytes[s:e]!r}"
            return f"line {idx + 1}: ref={ref_lines[idx]!r} got={got_lines[idx]!r}{snippet}"
    return f"line count differs: ref={len(ref_lines)} got={len(got_lines)}"


def format_rows(rows: list[list[int]] | list[ROW_FIELDS]) -> bytes:
    return "".join(f"{r[0]} {r[1]} {r[2]} {r[3]}\n" for r in rows).encode("ascii")


def load_manifest() -> dict[str, Any]:
    if not MANIFEST_PATH.is_file():
        return {"valid": {}, "errors": {}, "fixtures_expected_rows": {}, "fixtures_es2026": {}}
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def generate_workload_bytes(profile: str) -> bytes:
    """Deterministically generate valid TypeScript checker workloads.

    Stays strictly inside the shared ASCII script subset: single initialized
    const/let/var, primitive types/values, numeric +/* (and -///%), comparisons,
    unary ops, string addition, typed params, explicit & inferred single-return
    functions (no newline after `return`), forward calls only to explicitly
    typed functions, no libraries, no imports, and unique global names.
    """
    specs: dict[str, int] = {
        "typed_decls": 256 * 1024,
        "inference_chains": 256 * 1024,
        "functions_calls": 256 * 1024,
        "forward_returns": 256 * 1024,
        "heldout_large": 1024 * 1024,
    }
    target_bytes = specs[profile]
    chunks: list[bytes] = []
    total = 0
    i = 0

    while total < target_bytes:
        n1 = (i * 37 + 13) % 997 + 1
        n2 = (i * 19 + 7) % 499 + 1
        n3 = (i * 11 + 3) % 127 + 1
        n4 = (i * 7 + 5) % 97 + 1
        b = "true" if (i % 2 == 0) else "false"
        nb = "false" if (i % 2 == 0) else "true"

        if profile == "typed_decls":
            # Many typed and inferred declarations with arithmetic, comparisons, string concat, and a helper call.
            text = (
                f"const td_a_{i}: number = {n1} + {n2} * 3;\n"
                f"let td_b_{i}: number = td_a_{i} * 2 + {n3} - {n4};\n"
                f"var td_c_{i} = td_b_{i} + {n1} * {n4};\n"
                f"const td_d_{i}: boolean = td_c_{i} >= {n2};\n"
                f"let td_e_{i} = !td_d_{i};\n"
                f"var td_f_{i}: string = \"td_{i}=\" + td_c_{i};\n"
                f"const td_g_{i} = td_f_{i} + \":\" + td_e_{i};\n"
                f"let td_h_{i}: boolean = (td_a_{i} !== td_b_{i}) === {b};\n"
                f"function td_fn_{i}(x: number, tag: string) {{ return tag + (x + {n3}); }}\n"
                f"const td_i_{i}: string = td_fn_{i}(td_a_{i}, td_g_{i});\n"
            )
        elif profile == "inference_chains":
            # Bounded-depth (depth ~8) operator and type-inference chains mixing typed roots and inferred steps.
            text = (
                f"const oi_r_{i}: number = {n1} + {n2};\n"
                f"const oi_1_{i} = oi_r_{i} * 3 + {n3};\n"
                f"const oi_2_{i} = (oi_1_{i} + {n4}) * 2 - oi_r_{i};\n"
                f"const oi_3_{i} = -(oi_2_{i} - {n1}) + +oi_1_{i};\n"
                f"const oi_4_{i} = oi_3_{i} / 2 + (oi_2_{i} % 17);\n"
                f"const oi_5_{i} = oi_4_{i} >= oi_1_{i};\n"
                f"const oi_6_{i} = (oi_5_{i} !== {nb});\n"
                f"const oi_7_{i} = \"oi_{i}=\" + oi_4_{i} + \"_\" + oi_6_{i};\n"
                f"const oi_8_{i}: string = oi_7_{i} + \"!\" + (oi_3_{i} + {n4});\n"
                f"function oi_wrap_{i}(v: number, flag: boolean) {{ return \"w=\" + (v * 2) + flag; }}\n"
                f"const oi_out_{i} = oi_wrap_{i}(oi_2_{i}, oi_6_{i});\n"
            )
        elif profile == "functions_calls":
            # Dense typed-parameter explicit-return and inferred-return functions with nested calls.
            text = (
                f"function fc_add_{i}(a: number, b: number): number {{ return a + b; }}\n"
                f"function fc_mul_{i}(a: number, b: number) {{ return a * b + {n3}; }}\n"
                f"function fc_mix_{i}(x: number, y: number, z: number): number {{ return (x + y) * z - {n4}; }}\n"
                f"function fc_cmp_{i}(v: number, lim: number) {{ return (v >= lim) === {b}; }}\n"
                f"function fc_fmt_{i}(tag: string, n: number, ok: boolean) {{ return tag + n + \"=\" + ok; }}\n"
                f"const fc_v1_{i}: number = fc_mix_{i}(fc_add_{i}({n1}, {n2}), fc_mul_{i}({n3}, 2), {n4});\n"
                f"let fc_v2_{i} = fc_mul_{i}(fc_v1_{i}, fc_add_{i}({n2}, 3));\n"
                f"var fc_v3_{i} = fc_cmp_{i}(fc_v2_{i}, {n1});\n"
                f"const fc_v4_{i}: string = fc_fmt_{i}(\"fc_{i}:\", fc_v2_{i}, fc_v3_{i});\n"
            )
        elif profile == "forward_returns":
            # Forward calls to explicit-return callees, plus inferred wrappers calling them downstream.
            text = (
                f"const fr_top_{i}: number = fr_step1_{i}({n1}, {n2});\n"
                f"const fr_msg_{i}: string = fr_label_{i}(\"fr_{i}=\", fr_step2_{i}(fr_top_{i}, {n3}));\n"
                f"function fr_step1_{i}(a: number, b: number): number {{ return fr_step2_{i}(a + b, {n4}) * 2; }}\n"
                f"function fr_step2_{i}(x: number, k: number): number {{ return fr_base_{i}(x) + k * 3; }}\n"
                f"function fr_base_{i}(n: number): number {{ return n * 2 + {n3}; }}\n"
                f"function fr_label_{i}(pfx: string, v: number): string {{ return pfx + v; }}\n"
                f"function fr_inf_{i}(v: number, ok: boolean) {{ return \"r=\" + (v + {n1}) + ok; }}\n"
                f"const fr_chk_{i} = fr_top_{i} >= fr_base_{i}({n4});\n"
                f"let fr_end_{i} = fr_inf_{i}(fr_step1_{i}({n3}, {n4}), fr_chk_{i});\n"
            )
        elif profile == "heldout_large":
            # Larger independent mix combining all 4 patterns with distinct ho_ prefix and trivia.
            h1 = (i * 53 + 29) % 4093 + 1
            h2 = (i * 41 + 17) % 1021 + 1
            h3 = (i * 23 + 11) % 251 + 1
            h4 = (i * 13 + 7) % 61 + 1
            branch = i % 4
            if branch == 0:
                text = (
                    f"// heldout typed decls {i}\n"
                    f"const ho_a_{i}: number = {h1} + {h2} * 2;\n"
                    f"let ho_b_{i} = ho_a_{i} * 3 + {h3};\n"
                    f"var ho_c_{i}: boolean = ho_b_{i} >= {h4};\n"
                    f"const ho_d_{i} = \"ho_{i}=\" + ho_b_{i} + \":\" + ho_c_{i};\n"
                )
            elif branch == 1:
                text = (
                    f"/* heldout inference chain {i} */\n"
                    f"const ho_c0_{i}: number = {h1} + {h2};\n"
                    f"const ho_c1_{i} = ho_c0_{i} * 2 + {h3};\n"
                    f"const ho_c2_{i} = -(ho_c1_{i} - {h4}) + ho_c0_{i};\n"
                    f"const ho_c3_{i} = (ho_c2_{i} / 2) + (ho_c1_{i} % 19);\n"
                    f"const ho_c4_{i} = ho_c3_{i} < {h1};\n"
                    f"const ho_c5_{i}: string = \"ch_\" + ho_c3_{i} + \"_\" + ho_c4_{i};\n"
                )
            elif branch == 2:
                text = (
                    f"function ho_fn_{i}(alpha: number, beta: number): number {{ return (alpha + beta) * {h4}; }}\n"
                    f"function ho_fmt_{i}(tag: string, v: number) {{ return tag + (v + {h3}); }}\n"
                    f"const ho_f1_{i} = ho_fn_{i}({h1}, {h2}) + {h3};\n"
                    f"let ho_f2_{i}: string = ho_fmt_{i}(\"f{i}=\", ho_f1_{i});\n"
                )
            else:
                text = (
                    f"const ho_fw_{i}: number = ho_cal_{i}({h1}, {h2});\n"
                    f"function ho_cal_{i}(x: number, y: number): number {{ return ho_hlp_{i}(x + y) * 2; }}\n"
                    f"function ho_hlp_{i}(z: number): number {{ return z + {h4}; }}\n"
                    f"function ho_ok_{i}(n: number) {{ return n !== {h3}; }}\n"
                    f"const ho_s_{i} = \"fw_\" + ho_fw_{i} + \"=\" + ho_ok_{i}(ho_fw_{i});\n"
                )
        else:
            raise ValueError(f"unknown profile: {profile}")

        raw = text.encode("ascii")
        chunks.append(raw)
        total += len(raw)
        i += 1

    return b"".join(chunks)


def ensure_workloads(
    workload_dir: Path, names: list[str], suite: str = "legacy"
) -> list[tuple[str, Path, int, str]]:
    workload_dir.mkdir(parents=True, exist_ok=True)
    result: list[tuple[str, Path, int, str]] = []
    for name in names:
        if suite == "structural":
            data = sw.generate_structural_workload_bytes(name)
        elif suite == "combined":
            data = cw.generate_workload_bytes(name)
        elif suite == "members":
            data = mw.generate_workload_bytes(name)
        else:
            data = generate_workload_bytes(name)
        path = workload_dir / f"{name}.ts"
        digest = hashlib.sha256(data).hexdigest()
        if not path.is_file() or sb.sha256_file(path) != digest:
            tmp = path.with_suffix(".ts.tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
        result.append((name, path, len(data), digest))
    return result


def ensure_tsc_available() -> tuple[bool, str | None]:
    if not bb.TSC_BIN.is_file():
        return False, f"pinned tsc not found at {bb.TSC_BIN} (run: cd tests && nub ci)"
    ver = subprocess.check_output([str(bb.TSC_BIN), "--version"]).strip()
    if ver != b"Version 7.1.2":
        return False, f"expected TypeScript 7.1.2, got {ver!r}"
    return True, None


def run_tsc_isolated(path: Path) -> tuple[int, list[str], str]:
    """Run pinned tsc 7.1.2 --strict on one isolated script file."""
    with tempfile.TemporaryDirectory(prefix="tsrt-tsc-") as iso_dir:
        res = subprocess.run(
            [str(bb.TSC_BIN), *bb.TSC_FLAGS, str(path.resolve())],
            cwd=iso_dir,
            capture_output=True,
            text=True,
        )
    keys: list[tuple[int, int, int]] = []
    seen: set[tuple[int, int, int]] = set()
    for line in res.stdout.splitlines():
        if keys and line.startswith("  "):
            continue
        m = re.fullmatch(r".+\.ts\((\d+),(\d+)\): error TS(\d+): .*", line)
        if not m:
            raise RuntimeError(f"unexpected tsc output for {path.name}: {line!r}")
        row, col, code = int(m.group(1)), int(m.group(2)), int(m.group(3))
        key = (row, col, code)
        if key not in seen:
            seen.add(key)
            keys.append(key)
    keys.sort()
    diags = [f"TS{code} {row} {col}" for row, col, code in keys]
    return res.returncode, diags, res.stderr


def verify_with_tsc(files: list[tuple[str, Path, list[str] | None]]) -> tuple[bool, list[dict[str, Any]]]:
    """Verify (label, path, expected_diags_or_none) against pinned tsc 7.1.2."""
    ok_tsc, err = ensure_tsc_available()
    if not ok_tsc:
        print(f"[FAIL] {err}")
        return False, []

    print(f"\n=== tsc 7.1.2 Verification ({len(files)} file(s)) ===")
    ok = True
    details: list[dict[str, Any]] = []
    for label, path, expected_diags in files:
        rc, got_diags, stderr = run_tsc_isolated(path)
        want_diags = list(expected_diags) if expected_diags is not None else got_diags
        want_rc = 2 if want_diags else 0
        passed = rc == want_rc and not stderr and got_diags == want_diags
        if not passed:
            ok = False
            print(
                f"[FAIL] {label}: tsc rc={rc} (want {want_rc}) "
                f"diags={got_diags!r} (want {want_diags!r})"
            )
            if stderr:
                print(f"       stderr={stderr.strip()!r}")
        else:
            desc = "OK" if not got_diags else f"{len(got_diags)} diags"
            print(f"[ OK ] {label} ({desc})")
        details.append(
            {
                "label": label,
                "ok": passed,
                "rc": rc,
                "diags": got_diags,
                "expected_diags": want_diags if expected_diags is not None else None,
            }
        )
    return ok, details


def resolve_engines(args: argparse.Namespace) -> list[sb.Engine]:
    explicit_any = any(
        (args.tsrs is not None, args.rattle is not None, args.host is not None, bool(args.engine))
    )
    if args.tsrs_only:
        if args.rattle is not None or args.host is not None or args.engine:
            raise SystemExit("error: --tsrs-only cannot be combined with --rattle, --host, or --engine")
        tsrs_path = Path(args.tsrs).expanduser() if args.tsrs else sb.REPO_ROOT / "build" / "tsrs-check"
        if not tsrs_path.is_file() or not os.access(tsrs_path, os.X_OK):
            raise SystemExit(f"error: engine 'tsrs' not executable: {tsrs_path}")
        resolved = tsrs_path.resolve()
        return [sb.Engine(name="tsrs", path=resolved, sha256=sb.sha256_file(resolved))]

    defaults = [
        ("tsrs", args.tsrs, sb.REPO_ROOT / "build" / "tsrs-check"),
        ("rattle", args.rattle, sb.REPO_ROOT / "build" / "rts-o3"),
        ("host", args.host, sb.REPO_ROOT / "build" / "rts-host"),
    ]
    requested: list[tuple[str, Path]] = []
    if explicit_any:
        for name, explicit, _default_path in defaults:
            if explicit is not None:
                requested.append((name, Path(explicit).expanduser()))
    else:
        for name, _explicit, default_path in defaults:
            requested.append((name, default_path))

    for spec in args.engine:
        if "=" not in spec:
            raise SystemExit(f"error: --engine expects NAME=PATH, got {spec!r}")
        name, path_s = spec.split("=", 1)
        if not name:
            raise SystemExit(f"error: empty engine name in {spec!r}")
        requested.append((name, Path(path_s).expanduser()))

    engines: list[sb.Engine] = []
    missing: list[str] = []
    seen: set[str] = set()
    for name, path in requested:
        if name in seen:
            raise SystemExit(f"error: duplicate engine name {name!r}")
        seen.add(name)
        if not path.is_file() or not os.access(path, os.X_OK):
            missing.append(f"{name}={path}")
            continue
        resolved = path.resolve()
        engines.append(sb.Engine(name=name, path=resolved, sha256=sb.sha256_file(resolved)))

    if missing:
        raise SystemExit(
            "error: missing/non-executable checker engine(s): "
            + ", ".join(missing)
            + " (pass --tsrs-only for a TSRS-only baseline, or explicit engine flags)"
        )
    if len(engines) < 2:
        raise SystemExit(
            "error: comparison requires at least 2 engines (pass --tsrs-only for a TSRS-only baseline)"
        )
    return engines


def collect_valid_entries(
    args: argparse.Namespace,
    manifest: dict[str, Any],
) -> list[tuple[Path, str, bool, list[list[int]] | None]]:
    """Return list of (path, category, allow_empty_rows, expected_rows_or_none)."""
    entries: list[tuple[Path, str, bool, list[list[int]] | None]] = []
    valid_meta = manifest.get("valid", {})
    fixture_expected = manifest.get("fixtures_expected_rows", {})
    es2026_meta = manifest.get("fixtures_es2026", {})

    if VALID_CORPUS_DIR.is_dir():
        for p in sorted(VALID_CORPUS_DIR.glob("*.ts")):
            meta = valid_meta.get(p.name, {})
            if meta.get("suite", args.suite) != args.suite:
                continue
            entries.append(
                (
                    p,
                    "valid",
                    bool(meta.get("allow_empty_rows", False)),
                    meta.get("expected_rows"),
                )
            )

    if not args.skip_fixtures and sb.DEFAULT_FIXTURES_DIR.is_dir():
        for p in sorted(sb.DEFAULT_FIXTURES_DIR.glob("*.ts")):
            if p.name.endswith(".errors.ts"):
                continue
            if args.skip_es2026 and p.name in es2026_meta:
                continue
            entries.append((p, "fixture", False, fixture_expected.get(p.name)))

    for extra in args.extra_corpus:
        p = Path(extra).expanduser()
        if not p.is_file():
            raise SystemExit(f"error: --extra-corpus file not found: {p}")
        entries.append((p.resolve(), "extra", False, None))
    return entries


def collect_error_entries(
    args: argparse.Namespace,
    manifest: dict[str, Any],
) -> list[tuple[Path, str, list[str] | None]]:
    """Return list of (path, category, expected_diags_or_none)."""
    entries: list[tuple[Path, str, list[str] | None]] = []
    err_meta = manifest.get("errors", {})
    es2026_meta = manifest.get("fixtures_es2026", {})

    if ERRORS_CORPUS_DIR.is_dir():
        for p in sorted(ERRORS_CORPUS_DIR.glob("*.ts")):
            meta = err_meta.get(p.name, {})
            if meta.get("suite", args.suite) != args.suite:
                continue
            exp = meta.get("tsc_diags")
            entries.append((p, "error", list(exp) if exp is not None else None))

    if not args.skip_fixtures and sb.DEFAULT_FIXTURES_DIR.is_dir():
        for p in sorted(sb.DEFAULT_FIXTURES_DIR.glob("*.errors.ts")):
            if args.skip_es2026 and p.name in es2026_meta:
                continue
            entries.append((p, "fixture_error", None))

    return entries


def differential_runner(launcher: sb.Launcher, conformance_lib: bool):
    def run(engine: sb.Engine, args: list[str]) -> sb.RunResult:
        if conformance_lib and engine.name == "tsrs":
            args = ["--conformance-lib", *args]
        return launcher.run(engine.path, args)

    return run


def check_phase_time_run(
    launcher: sb.Launcher,
    eng: sb.Engine,
    path: Path,
    repeats: int,
    expected: tuple[int, int],
    conformance_lib: bool = False,
) -> tuple[sb.RunResult, int]:
    run = differential_runner(launcher, conformance_lib)
    res = run(eng, engine_args(eng, path, repeats, check_time=True))
    if res.exit_code != 0:
        raise RuntimeError(
            f"--check-time exit={res.exit_code} stderr={res.stderr.decode(errors='replace').strip()!r}"
        )
    got = bb.parse_summary_strict(res.stdout)
    if got != expected:
        raise RuntimeError(f"--check-time stdout mismatch: expected={expected} got={got}")
    check_ns = parse_check_ns(res.stderr, res.wall_ns)
    return res, check_ns


def _check_cli_error_case(res: sb.RunResult, label: str) -> str | None:
    if res.exit_code != 1:
        return f"{label}: expected exit=1, got exit={res.exit_code}"
    if res.stdout:
        return f"{label}: expected empty stdout, got {len(res.stdout)} bytes"
    if not res.stderr.strip():
        return f"{label}: expected non-empty stderr"
    if b"check_ns" in res.stderr:
        return f"{label}: unexpected check_ns on failed CLI invocation: {res.stderr!r}"
    return None


def run_mutations(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    workloads: list[tuple[str, Path, int, str]],
    *,
    check_time: bool,
    verify_tsc: bool,
    suite: str,
    conformance_lib: bool = False,
) -> tuple[bool, list[dict[str, Any]]]:
    """Run focused negative mutations proving full-file real checking."""
    print("\n=== Negative Mutation Checks ===")
    run = differential_runner(launcher, conformance_lib)
    ok = True
    details: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="tsrt-check-mut-") as tmp_s:
        tmp = Path(tmp_s)

        # 1. Primitive literal -> normalized type_tag flip (1 -> 2 -> 3).
        for idx, (src, want_tag) in enumerate(TYPE_FLIP_CASES):
            p = tmp / f"flip_{idx}.ts"
            p.write_bytes(src)
            case_ok = True
            errs: dict[str, str] = {}
            for eng in engines:
                res = run(eng, engine_args(eng, p, 0))
                if res.exit_code != 0 or res.stderr:
                    errs[eng.name] = f"exit={res.exit_code} stderr={res.stderr!r}"
                    case_ok = False
                    continue
                try:
                    rows = parse_check_dump(res.stdout, src, conformance_lib=conformance_lib)
                except ValueError as exc:
                    errs[eng.name] = str(exc)
                    case_ok = False
                    continue
                if len(rows) != 1 or rows[0][3] != want_tag:
                    errs[eng.name] = f"expected 1 row with type_tag={want_tag}, got {rows!r}"
                    case_ok = False
            if case_ok:
                print(f"[ OK ] mutation type_flip_{TYPE_TAG_NAMES[want_tag]}")
            else:
                ok = False
                print(f"[FAIL] mutation type_flip_{TYPE_TAG_NAMES[want_tag]}: {errs}")
            details.append({"name": f"type_flip_{want_tag}", "ok": case_ok, "errors": errs})

        # 2. Focused body/call/operator/missing-name error mutations.
        for name, src, exp_diags in BODY_MUTATION_CASES:
            p = tmp / f"{name}.ts"
            p.write_bytes(src)
            want_diags = exp_diags
            case_ok = True
            errs = {}
            if verify_tsc:
                rc, tsc_diags, tsc_err = run_tsc_isolated(p)
                if rc != 2 or tsc_err or tsc_diags != want_diags:
                    errs["tsc"] = f"rc={rc} diags={tsc_diags!r} want={want_diags!r}"
                    case_ok = False
            for eng in engines:
                modes = [(0, "dump"), (1, "repeats=1")]
                if check_time:
                    modes.append((1, "check-time=1"))
                for rep, mode_label in modes:
                    res = run(eng, engine_args(eng, p, rep, check_time=mode_label.startswith("check-time")))
                    if res.exit_code != 2 or res.stdout:
                        errs[eng.name] = f"{mode_label}: expected exit=2 empty stdout, got rc={res.exit_code} out={len(res.stdout)}B"
                        case_ok = False
                        break
                    try:
                        diags = parse_check_diagnostics(res.stderr, src)
                    except ValueError as exc:
                        errs[eng.name] = f"{mode_label}: {exc}"
                        case_ok = False
                        break
                    if diags != want_diags:
                        errs[eng.name] = f"{mode_label}: got={diags!r} want={want_diags!r}"
                        case_ok = False
                        break
            if case_ok:
                print(f"[ OK ] mutation {name} ({want_diags})")
            else:
                ok = False
                print(f"[FAIL] mutation {name}: {errs}")
            details.append({"name": name, "ok": case_ok, "errors": errs})

        # 3. Tail-of-file mutation on each generated workload (defeats early-stop/skipping).
        for wname, wpath, _wsize, _wsha in workloads:
            base = wpath.read_bytes()
            tail_col = 7
            if suite == "members":
                mutated, tail_line, tail_col = mw.mutate_tail(wname, base)
            elif suite == "combined":
                mutated, tail_line = cw.mutate_tail(base)
            else:
                sep = b"" if base.endswith(b"\n") else b"\n"
                mutated = base + sep + b'const _mut_tail_bad: number = "tail";\n'
                tail_line = mutated.count(b"\n")
            want_diags = [f"TS2322 {tail_line} {tail_col}"]
            p = tmp / f"mut_tail_{wname}.ts"
            p.write_bytes(mutated)
            case_ok = True
            errs = {}
            if verify_tsc:
                rc, tsc_diags, tsc_err = run_tsc_isolated(p)
                if rc != 2 or tsc_err or tsc_diags != want_diags:
                    errs["tsc"] = f"rc={rc} diags={tsc_diags!r} want={want_diags!r}"
                    case_ok = False
            for eng in engines:
                modes = [(0, "dump"), (1, "repeats=1")]
                if check_time:
                    modes.append((1, "check-time=1"))
                for rep, mode_label in modes:
                    res = run(eng, engine_args(eng, p, rep, check_time=mode_label.startswith("check-time")))
                    if res.exit_code != 2 or res.stdout:
                        errs[eng.name] = f"{mode_label}: expected exit=2 empty stdout, got rc={res.exit_code} out={len(res.stdout)}B"
                        case_ok = False
                        break
                    try:
                        diags = parse_check_diagnostics(res.stderr, mutated)
                    except ValueError as exc:
                        errs[eng.name] = f"{mode_label}: {exc}"
                        case_ok = False
                        break
                    if diags != want_diags:
                        errs[eng.name] = f"{mode_label}: got={diags!r} want={want_diags!r}"
                        case_ok = False
                        break
            if case_ok:
                print(f"[ OK ] mutation tail_{wname} ({want_diags})")
            else:
                ok = False
                print(f"[FAIL] mutation tail_{wname}: {errs}")
            details.append({"name": f"tail_{wname}", "ok": case_ok, "errors": errs})

    return ok, details


def run_differential(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    ref_engine: sb.Engine,
    valid_entries: list[tuple[Path, str, bool, list[list[int]] | None]],
    error_entries: list[tuple[Path, str, list[str] | None]],
    invalid_files: list[Path],
    *,
    check_time: bool = False,
    verify_tsc: bool = False,
    conformance_lib: bool = False,
) -> tuple[bool, dict[str, Any]]:
    print(
        f"\n=== Checker Differential Check ({len(valid_entries)} valid, "
        f"{len(error_entries)} errors, {len(invalid_files)} syntax-invalid, "
        f"reference={ref_engine.name}, check_time_smoke={check_time}) ==="
    )
    run = differential_runner(launcher, conformance_lib)
    ok = True
    valid_details: list[dict[str, Any]] = []

    for path, category, allow_empty, expected_rows in valid_entries:
        src_bytes = path.read_bytes()
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        ref_res = run(ref_engine, engine_args(ref_engine, path, 0))
        if ref_res.exit_code != 0 or ref_res.stderr:
            err = ref_res.stderr.decode(errors="replace").strip()
            print(f"[FAIL] {rel}: {ref_engine.name} dump exit={ref_res.exit_code} stderr={err!r}")
            ok = False
            valid_details.append({"file": str(rel), "category": category, "ok": False, "error": err})
            continue

        try:
            ref_rows = parse_check_dump(
                ref_res.stdout, src_bytes, allow_empty=allow_empty, conformance_lib=conformance_lib,
            )
        except ValueError as exc:
            print(f"[FAIL] {rel}: invalid check dump from {ref_engine.name}: {exc}")
            ok = False
            valid_details.append({"file": str(rel), "category": category, "ok": False, "error": str(exc)})
            continue

        exp_rows_err: str | None = None
        if expected_rows is not None:
            want_bytes = format_rows(expected_rows)
            if ref_res.stdout != want_bytes:
                exp_rows_err = (
                    f"manifest expected_rows mismatch: "
                    f"{first_dump_diff(want_bytes, ref_res.stdout, src_bytes)}"
                )

        exp1 = compute_check_checksum(ref_rows, 1)
        exp3 = compute_check_checksum(ref_rows, 3)

        file_ok = exp_rows_err is None
        file_rec: dict[str, Any] = {
            "file": str(rel),
            "category": category,
            "bytes": len(src_bytes),
            "rows": len(ref_rows),
            "checksum_r1": exp1[1],
            "checksum_r3": exp3[1],
            "engines": {},
        }
        if exp_rows_err is not None:
            ok = False
            file_rec["manifest_error"] = exp_rows_err
            print(f"[FAIL] {rel}: {exp_rows_err}")

        for eng in engines:
            eng_err: str | None = None
            if eng.name != ref_engine.name:
                dump_res = run(eng, engine_args(eng, path, 0))
                if dump_res.exit_code != 0:
                    eng_err = f"dump exit={dump_res.exit_code}: {dump_res.stderr.decode(errors='replace').strip()}"
                elif dump_res.stderr:
                    eng_err = f"dump unexpected stderr: {dump_res.stderr.decode(errors='replace').strip()!r}"
                elif dump_res.stdout != ref_res.stdout:
                    eng_err = f"dump mismatch ({first_dump_diff(ref_res.stdout, dump_res.stdout, src_bytes)})"

            if eng_err is None:
                for rep, exp in ((1, exp1), (3, exp3)):
                    chk_res = run(eng, engine_args(eng, path, rep))
                    if chk_res.exit_code != 0:
                        eng_err = (
                            f"repeats={rep} exit={chk_res.exit_code}: "
                            f"{chk_res.stderr.decode(errors='replace').strip()}"
                        )
                        break
                    if chk_res.stderr:
                        eng_err = (
                            f"repeats={rep} unexpected stderr: "
                            f"{chk_res.stderr.decode(errors='replace').strip()!r}"
                        )
                        break
                    try:
                        got = bb.parse_summary_strict(chk_res.stdout)
                    except ValueError as exc:
                        eng_err = f"repeats={rep} bad output: {exc}"
                        break
                    if got != exp:
                        eng_err = f"repeats={rep} checksum mismatch: expected={exp} got={got}"
                        break

            if eng_err is None and check_time:
                for rep, exp in ((1, exp1), (3, exp3)):
                    try:
                        check_phase_time_run(launcher, eng, path, rep, exp, conformance_lib)
                    except (RuntimeError, ValueError) as exc:
                        eng_err = f"check-time r={rep}: {exc}"
                        break

            if eng_err is None:
                file_rec["engines"][eng.name] = "ok"
            else:
                file_ok = False
                ok = False
                file_rec["engines"][eng.name] = eng_err
                print(f"[FAIL] {rel} [{eng.name}]: {eng_err}")

        if file_ok:
            mtag = "manifest" if expected_rows is not None else "no-manifest"
            print(f"[ OK ] {rel} ({category}, {mtag}, {len(ref_rows)} rows, c1={exp1[1]}, c3={exp3[1]})")
        file_rec["ok"] = file_ok
        valid_details.append(file_rec)

    error_details: list[dict[str, Any]] = []
    for path, category, exp_diags in error_entries:
        src_bytes = path.read_bytes()
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        file_ok = True
        rec: dict[str, Any] = {"file": str(rel), "category": category, "bytes": len(src_bytes), "engines": {}}

        tsc_diags: list[str] | None = None
        if verify_tsc:
            rc, got_tsc, tsc_err = run_tsc_isolated(path)
            if rc != 2 or tsc_err or not got_tsc:
                file_ok = False
                ok = False
                rec["tsc_error"] = f"rc={rc} stderr={tsc_err!r} diags={got_tsc!r}"
                print(f"[FAIL] {rel} [tsc]: {rec['tsc_error']}")
            else:
                tsc_diags = got_tsc
                if exp_diags is not None and got_tsc != exp_diags:
                    file_ok = False
                    ok = False
                    rec["manifest_error"] = f"tsc={got_tsc!r} != manifest={exp_diags!r}"
                    print(f"[FAIL] {rel} [tsc vs manifest]: {rec['manifest_error']}")

        target_diags = tsc_diags if tsc_diags is not None else exp_diags
        ref_diags: list[str] | None = None
        ordered_engines = [ref_engine] + [e for e in engines if e.name != ref_engine.name]
        for eng in ordered_engines:
            eng_err = None
            eng_diags: list[str] | None = None
            modes = [(0, "dump"), (3, "repeats=3")]
            if check_time:
                modes.append((3, "check-time=3"))
            for rep, label in modes:
                ct = label.startswith("check-time")
                res = run(eng, engine_args(eng, path, rep, check_time=ct))
                if res.exit_code != 2:
                    eng_err = f"{label}: expected exit=2, got exit={res.exit_code}"
                    break
                if res.stdout:
                    eng_err = f"{label}: expected empty stdout, got {len(res.stdout)} bytes"
                    break
                try:
                    diags = parse_check_diagnostics(res.stderr, src_bytes)
                except ValueError as exc:
                    eng_err = f"{label}: {exc}"
                    break
                if eng_diags is None:
                    eng_diags = diags
                elif diags != eng_diags:
                    eng_err = f"{label}: diagnostic mismatch vs dump: {diags!r} != {eng_diags!r}"
                    break

            if eng_err is None and eng_diags is not None:
                if eng.name == ref_engine.name:
                    ref_diags = eng_diags
                    if target_diags is not None and eng_diags != target_diags:
                        eng_err = f"diagnostic mismatch vs expected: got={eng_diags!r} want={target_diags!r}"
                elif ref_diags is not None and eng_diags != ref_diags:
                    eng_err = f"diagnostic mismatch vs {ref_engine.name}: got={eng_diags!r} ref={ref_diags!r}"

            if eng_err is not None:
                file_ok = False
                ok = False
                rec["engines"][eng.name] = eng_err
                print(f"[FAIL] {rel} [{eng.name}]: {eng_err}")
            else:
                rec["engines"][eng.name] = eng_diags

        if file_ok:
            print(f"[ OK ] {rel} ({category}, {len(ref_diags or [])} diags)")
        rec["ok"] = file_ok
        error_details.append(rec)

    invalid_details: list[dict[str, Any]] = []
    for path in invalid_files:
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        file_ok = True
        rec = {"file": str(rel), "engines": {}}
        for eng in engines:
            eng_err = None
            modes = [(0, "dump"), (3, "repeats=3")]
            if check_time:
                modes.append((3, "check-time=3"))
            for rep, mode_label in modes:
                ct = mode_label.startswith("check-time")
                res = run(eng, engine_args(eng, path, rep, check_time=ct))
                eng_err = bp.check_controlled_rejection(res, mode_label)
                if eng_err is not None:
                    break
                if b"check_ns" in res.stderr:
                    eng_err = f"{mode_label}: unexpected check_ns on syntax error"
                    break
            if eng_err is not None:
                file_ok = False
                ok = False
                rec["engines"][eng.name] = eng_err
                print(f"[FAIL] {rel} [{eng.name}]: {eng_err}")
            else:
                rec["engines"][eng.name] = "rejected (exit=1)"
        if file_ok:
            print(f"[ OK ] {rel} (syntax error rejected by all engines)")
        rec["ok"] = file_ok
        invalid_details.append(rec)

    # CLI error contract checks & subset-only unsupported syntax checks.
    cli_details: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="tsrt-check-cli-") as tmp_s:
        tmp = Path(tmp_s)
        tiny = tmp / "tiny.ts"
        tiny.write_bytes(b"const x: number = 1;\n")
        missing = tmp / "does_not_exist.ts"
        for eng in engines:
            cases: list[tuple[str, list[str]]] = [
                ("missing_file", engine_args(eng, missing, 1)),
                ("bad_repeats_alpha", engine_args(eng, tiny, 1)[:-1] + ["abc"]),
                ("bad_repeats_neg", engine_args(eng, tiny, 1)[:-1] + ["-1"]),
            ]
            if check_time:
                cases.append(("check_time_zero", ["--check-time", str(tiny), "0"]))
            eng_ok = True
            eng_errs: list[str] = []
            for label, cmd_args in cases:
                res = run(eng, cmd_args)
                err = _check_cli_error_case(res, label)
                if err is not None:
                    eng_ok = False
                    ok = False
                    eng_errs.append(err)
                    print(f"[FAIL] cli [{eng.name}] {err}")
            if eng_ok:
                print(f"[ OK ] cli contract [{eng.name}] ({len(cases)} cases)")
            cli_details.append({"engine": eng.name, "ok": eng_ok, "errors": eng_errs})

        # Unsupported compiler-subset snippets (full tsrs supports arrays/lib refs, so check
        # non-syntax subset rejections on non-tsrs engines only; broken syntax on all engines).
        for idx, snippet in enumerate(UNSUPPORTED_SUBSET_SNIPPETS):
            p = tmp / f"unsupported_{idx}.ts"
            p.write_text("const ok = 0;\n" + snippet + "\n", encoding="ascii")
            is_syntax_err = "return 1;" in snippet and "}" not in snippet
            targets = engines if is_syntax_err else [e for e in engines if e.name != "tsrs"]
            if not targets:
                continue
            snip_ok = True
            for eng in targets:
                res = run(eng, engine_args(eng, p, 0))
                err = bp.check_controlled_rejection(res, f"unsupported:{snippet}")
                if err is not None:
                    snip_ok = False
                    ok = False
                    print(f"[FAIL] unsupported [{eng.name}] {err}")
            if snip_ok:
                print(f"[ OK ] unsupported rejected: {snippet!r}")
            cli_details.append({"unsupported": snippet, "ok": snip_ok})

        if conformance_lib:
            projection_guards = {
                "overloaded": "declare const observed: { (value: string): string; (value: number): number };",
                "mixed": "declare const observed: { (value: number): string; label: string };",
            }
            for eng in engines:
                if eng.name != "tsrs":
                    continue
                for name, snippet in projection_guards.items():
                    path = tmp / f"projection_{name}.ts"
                    path.write_text(snippet + "\n", encoding="ascii")
                    code, diagnostics, stderr = run_tsc_isolated(path)
                    result = run(eng, engine_args(eng, path, 0))
                    label = f"{name} callable object projection"
                    err = bp.check_controlled_rejection(result, label)
                    if code != 0 or diagnostics or stderr:
                        err = f"{label}: fixture must be valid in tsc, got {code} {diagnostics!r} {stderr!r}"
                    elif err is None and b"unsupported object type projection" not in result.stderr:
                        err = f"{label}: unexpected rejection {result.stderr!r}"
                    cli_details.append({"projection_guard": name, "ok": err is None})
                    if err is None:
                        print(f"[ OK ] {label} rejected")
                    else:
                        print(f"[FAIL] {err}")
                        ok = False

    v_pass = sum(1 for d in valid_details if d["ok"])
    e_pass = sum(1 for d in error_details if d["ok"])
    i_pass = sum(1 for d in invalid_details if d["ok"])
    print(
        f"Differential summary: {'PASS' if ok else 'FAIL'} "
        f"(valid {v_pass}/{len(valid_details)}, "
        f"errors {e_pass}/{len(error_details)}, "
        f"syntax-invalid {i_pass}/{len(invalid_details)})"
    )
    return ok, {
        "reference": ref_engine.name,
        "ok": ok,
        "valid": valid_details,
        "errors": error_details,
        "invalid": invalid_details,
        "cli": cli_details,
    }


def summarize_check_time(trials: list[dict[str, Any]]) -> dict[str, Any]:
    check_ms = [t["check_ms"] for t in trials]
    mib_s = [t["check_mib_s"] for t in trials]
    mrow_s = [t["check_mrow_s"] for t in trials]
    ns_per_b = [t["check_ns_per_b"] for t in trials]
    ns_per_row = [t["check_ns_per_row"] for t in trials]
    return {
        "trials": len(trials),
        "median_check_ms": statistics.median(check_ms),
        "iqr_check_ms": sb.iqr(check_ms),
        "min_check_ms": min(check_ms),
        "max_check_ms": max(check_ms),
        "median_check_mib_s": statistics.median(mib_s),
        "iqr_check_mib_s": sb.iqr(mib_s),
        "min_check_mib_s": min(mib_s),
        "max_check_mib_s": max(mib_s),
        "median_check_mrow_s": statistics.median(mrow_s),
        "iqr_check_mrow_s": sb.iqr(mrow_s),
        "median_check_ns_per_b": statistics.median(ns_per_b),
        "iqr_check_ns_per_b": sb.iqr(ns_per_b),
        "median_check_ns_per_row": statistics.median(ns_per_row),
        "iqr_check_ns_per_row": sb.iqr(ns_per_row),
    }


def calibrate_repeats(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    wpath: Path,
    base_repeats: int,
    min_wall_ms: float,
    max_repeats: int,
    check_time: bool,
) -> int:
    """Scale repeats upward if the fastest engine finishes below `min_wall_ms`."""
    repeats = base_repeats
    for _ in range(4):
        fastest_ms = float("inf")
        for eng in engines:
            res = launcher.run(eng.path, engine_args(eng, wpath, repeats, check_time=check_time))
            if res.exit_code != 0:
                return repeats
            fastest_ms = min(fastest_ms, res.wall_ns / 1e6)
        if fastest_ms >= min_wall_ms or repeats >= max_repeats:
            return repeats
        scale = max(2, int((min_wall_ms / max(fastest_ms, 0.1)) + 0.99))
        repeats = min(max_repeats, repeats * scale)
    return repeats


def run_benchmarks(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    ref_engine: sb.Engine,
    workloads: list[tuple[str, Path, int, str]],
    args: argparse.Namespace,
) -> tuple[bool, list[dict[str, Any]]]:
    check_time = bool(args.check_time)
    mode_label = (
        "check-time (check-only monotonic ns)"
        if check_time
        else "full wall (parse+bind+check+checksum)"
    )
    print(
        f"\n=== Checker Benchmark [{mode_label}] "
        f"(warmups={args.warmups}, trials={args.trials}, target={args.target_mib:.1f} MiB/run, "
        f"rss={launcher.rss_source}) ==="
    )
    all_ok = True
    report: list[dict[str, Any]] = []
    dump_limit_bytes = int(args.verify_dump_max_mib * sb.MIB)

    for wname, wpath, wsize, wsha in workloads:
        if args.repeats is not None:
            repeats = args.repeats
        else:
            repeats = max(1, min(args.max_repeats, round((args.target_mib * sb.MIB) / wsize)))
            if args.calibrate:
                repeats = calibrate_repeats(
                    launcher, engines, wpath, repeats, args.min_wall_ms, args.max_repeats, check_time
                )

        src_bytes = wpath.read_bytes()
        w_ok = True
        dump_verified = False
        expected_r1: tuple[int, int] | None = None
        expected_r3: tuple[int, int] | None = None
        expected_rep: tuple[int, int] | None = None

        # Pre-timing exact 4-field dump comparison (non-empty required).
        if wsize <= dump_limit_bytes:
            ref_dump = launcher.run(ref_engine.path, engine_args(ref_engine, wpath, 0))
            if ref_dump.exit_code != 0 or ref_dump.stderr:
                print(
                    f"[FAIL] workload {wname} dump [{ref_engine.name}]: exit={ref_dump.exit_code} "
                    f"{ref_dump.stderr.decode(errors='replace').strip()!r}"
                )
                all_ok = False
                report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
                continue
            try:
                rows = parse_check_dump(ref_dump.stdout, src_bytes, allow_empty=False)
            except ValueError as exc:
                print(f"[FAIL] workload {wname} invalid dump [{ref_engine.name}]: {exc}")
                all_ok = False
                report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
                continue
            expected_r1 = compute_check_checksum(rows, 1)
            expected_r3 = compute_check_checksum(rows, 3)
            expected_rep = compute_check_checksum(rows, repeats)

            for eng in engines:
                if eng.name == ref_engine.name:
                    continue
                dres = launcher.run(eng.path, engine_args(eng, wpath, 0))
                if dres.exit_code != 0 or dres.stderr:
                    print(
                        f"[FAIL] workload {wname} dump [{eng.name}]: exit={dres.exit_code} "
                        f"{dres.stderr.decode(errors='replace').strip()!r}"
                    )
                    w_ok = False
                    break
                if dres.stdout != ref_dump.stdout:
                    print(
                        f"[FAIL] workload {wname} dump mismatch [{eng.name}]: "
                        f"{first_dump_diff(ref_dump.stdout, dres.stdout, src_bytes)}"
                    )
                    w_ok = False
                    break
            if not w_ok:
                all_ok = False
                report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
                continue
            dump_verified = True

        # Pre-timing REPEATS=1 and REPEATS=3 verification across all engines.
        for rep_chk in (1, 3):
            exp_chk = expected_r1 if rep_chk == 1 else expected_r3
            for eng in engines:
                rr = launcher.run(eng.path, engine_args(eng, wpath, rep_chk, check_time=check_time))
                if rr.exit_code != 0:
                    print(
                        f"[FAIL] workload {wname} pre-check r={rep_chk} [{eng.name}]: "
                        f"exit={rr.exit_code} {rr.stderr.decode(errors='replace').strip()!r}"
                    )
                    w_ok = False
                    break
                try:
                    got = bb.parse_summary_strict(rr.stdout)
                    if check_time:
                        parse_check_ns(rr.stderr, rr.wall_ns)
                    elif rr.stderr:
                        raise ValueError(f"unexpected stderr: {rr.stderr!r}")
                except ValueError as exc:
                    print(f"[FAIL] workload {wname} pre-check r={rep_chk} [{eng.name}]: {exc}")
                    w_ok = False
                    break
                if got[0] <= 0:
                    print(f"[FAIL] workload {wname} pre-check r={rep_chk} [{eng.name}]: empty row count")
                    w_ok = False
                    break
                if exp_chk is None:
                    exp_chk = got
                elif got != exp_chk:
                    print(
                        f"[FAIL] workload {wname} r={rep_chk} mismatch [{eng.name}]: "
                        f"expected={exp_chk} got={got}"
                    )
                    w_ok = False
                    break
            if not w_ok:
                break
            if rep_chk == 1:
                expected_r1 = exp_chk
            else:
                expected_r3 = exp_chk

        if not w_ok or expected_r1 is None:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        single_rows = expected_r1[0]
        total_bytes = wsize * repeats
        expected_total_rows = single_rows * repeats

        # Pre-timing REPEATS=repeats verification across all engines.
        for eng in engines:
            rr = launcher.run(eng.path, engine_args(eng, wpath, repeats, check_time=check_time))
            if rr.exit_code != 0:
                print(
                    f"[FAIL] workload {wname} pre-check r={repeats} [{eng.name}]: "
                    f"exit={rr.exit_code} {rr.stderr.decode(errors='replace').strip()!r}"
                )
                w_ok = False
                break
            try:
                got = bb.parse_summary_strict(rr.stdout)
                if check_time:
                    parse_check_ns(rr.stderr, rr.wall_ns)
                elif rr.stderr:
                    raise ValueError(f"unexpected stderr: {rr.stderr!r}")
            except ValueError as exc:
                print(f"[FAIL] workload {wname} pre-check r={repeats} [{eng.name}]: {exc}")
                w_ok = False
                break
            if got[0] != expected_total_rows:
                print(
                    f"[FAIL] workload {wname} pre-check r={repeats} [{eng.name}]: "
                    f"row count {got[0]} != {expected_total_rows}"
                )
                w_ok = False
                break
            if expected_rep is None:
                expected_rep = got
            elif got != expected_rep:
                print(
                    f"[FAIL] workload {wname} pre-check r={repeats} [{eng.name}]: "
                    f"checksum mismatch expected={expected_rep} got={got}"
                )
                w_ok = False
                break

        if not w_ok or expected_rep is None:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        # Warmups in rotated order.
        for w in range(args.warmups):
            order = engines[w % len(engines) :] + engines[: w % len(engines)]
            for eng in order:
                res = launcher.run(eng.path, engine_args(eng, wpath, repeats, check_time=check_time))
                if res.exit_code != 0:
                    print(f"[FAIL] workload {wname} warmup [{eng.name}]: exit={res.exit_code}")
                    w_ok = False
                    break
                try:
                    got = bb.parse_summary_strict(res.stdout)
                    if check_time:
                        parse_check_ns(res.stderr, res.wall_ns)
                    elif res.stderr:
                        raise ValueError(f"unexpected stderr: {res.stderr!r}")
                except ValueError as exc:
                    print(f"[FAIL] workload {wname} warmup [{eng.name}]: {exc}")
                    w_ok = False
                    break
                if got != expected_rep:
                    print(
                        f"[FAIL] workload {wname} warmup [{eng.name}]: "
                        f"expected={expected_rep} got={got}"
                    )
                    w_ok = False
                    break
            if not w_ok:
                break

        if not w_ok:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        # Timed trials in rotated order.
        by_engine: dict[str, list[dict[str, Any]]] = {e.name: [] for e in engines}
        for t in range(args.trials):
            shift = t % len(engines)
            order = engines[shift:] + engines[:shift]
            for eng in order:
                res = launcher.run(eng.path, engine_args(eng, wpath, repeats, check_time=check_time))
                if res.exit_code != 0:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: exit={res.exit_code}")
                    w_ok = False
                    break
                try:
                    got = bb.parse_summary_strict(res.stdout)
                    check_ns = parse_check_ns(res.stderr, res.wall_ns) if check_time else None
                    if not check_time and res.stderr:
                        raise ValueError(f"unexpected stderr: {res.stderr!r}")
                except ValueError as exc:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: {exc}")
                    w_ok = False
                    break
                if got != expected_rep:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: checksum mismatch")
                    w_ok = False
                    break

                if check_time:
                    assert check_ns is not None
                    check_s = check_ns / 1e9
                    by_engine[eng.name].append(
                        {
                            "trial": t,
                            "order_pos": order.index(eng),
                            "check_ns": check_ns,
                            "check_ms": check_ns / 1e6,
                            "check_mib_s": (total_bytes / sb.MIB) / check_s,
                            "check_mrow_s": (got[0] / 1e6) / check_s,
                            "check_ns_per_b": check_ns / total_bytes,
                            "check_ns_per_row": check_ns / got[0],
                        }
                    )
                else:
                    wall_s = res.wall_ns / 1e9
                    user_ms = res.user_us / 1e3
                    sys_ms = res.sys_us / 1e3
                    by_engine[eng.name].append(
                        {
                            "trial": t,
                            "order_pos": order.index(eng),
                            "wall_ns": res.wall_ns,
                            "wall_ms": wall_s * 1e3,
                            "user_ms": user_ms,
                            "sys_ms": sys_ms,
                            "cpu_ms": user_ms + sys_ms,
                            "mib_s": (total_bytes / sb.MIB) / wall_s if wall_s > 0 else 0.0,
                            "mrow_s": (got[0] / 1e6) / wall_s if wall_s > 0 else 0.0,
                            "ns_per_b": res.wall_ns / total_bytes if total_bytes > 0 else 0.0,
                            "ns_per_row": res.wall_ns / got[0] if got[0] > 0 else 0.0,
                            "maxrss_kib": res.maxrss_kib,
                        }
                    )
            if not w_ok:
                break

        if not w_ok:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        print(
            f"\n-- {wname}: file={wsize / sb.MIB:.2f} MiB ({wsize:,} B), rows/pass={single_rows:,}, "
            f"repeats={repeats}, total={total_bytes / sb.MIB:.1f} MiB ({expected_rep[0]:,} rows), "
            f"dump_verified={dump_verified}, checksum={expected_rep[1]}"
        )
        if check_time:
            summaries = {name: summarize_check_time(trials) for name, trials in by_engine.items()}
            ref_ms = summaries[ref_engine.name]["median_check_ms"]
            header = (
                f"  {'engine':<10} {'check ms':>9} {'IQR':>7} {'Mrow/s':>8} {'IQR':>6} "
                f"{'MiB/s':>9} {'ns/B':>7} {'ns/row':>8} {'vs ref':>8}"
            )
            print(header)
            print("  " + "-" * (len(header) - 2))
            for eng in engines:
                s = summaries[eng.name]
                speedup = (ref_ms / s["median_check_ms"]) if s["median_check_ms"] > 0 else 0.0
                print(
                    f"  {eng.name:<10} {s['median_check_ms']:>9.2f} {s['iqr_check_ms']:>7.2f} "
                    f"{s['median_check_mrow_s']:>8.2f} {s['iqr_check_mrow_s']:>6.2f} "
                    f"{s['median_check_mib_s']:>9.1f} {s['median_check_ns_per_b']:>7.2f} "
                    f"{s['median_check_ns_per_row']:>8.1f} {speedup:>7.2f}x"
                )
        else:
            summaries = {name: bb.summarize_wall(trials) for name, trials in by_engine.items()}
            ref_mib_s = summaries[ref_engine.name]["median_mib_s"]
            header = (
                f"  {'engine':<10} {'MiB/s (med)':>12} {'IQR':>7} {'Mrow/s':>8} "
                f"{'wall ms':>9} {'IQR':>7} {'cpu ms':>9} {'RSS MiB':>9} {'vs ref':>8}"
            )
            print(header)
            print("  " + "-" * (len(header) - 2))
            for eng in engines:
                s = summaries[eng.name]
                ratio = (s["median_mib_s"] / ref_mib_s) if ref_mib_s > 0 else 0.0
                print(
                    f"  {eng.name:<10} {s['median_mib_s']:>12.1f} {s['iqr_mib_s']:>7.1f} "
                    f"{s['median_mrow_s']:>8.2f} {s['median_wall_ms']:>9.2f} "
                    f"{s['iqr_wall_ms']:>7.2f} {s['median_cpu_ms']:>9.2f} "
                    f"{s['median_rss_kib'] / 1024:>9.2f} {ratio:>7.2f}x"
                )

        report.append(
            {
                "name": wname,
                "ok": True,
                "mode": "check_time" if check_time else "wall",
                "path": str(wpath),
                "bytes": wsize,
                "sha256": wsha,
                "rows_per_pass": single_rows,
                "repeats": repeats,
                "total_bytes": total_bytes,
                "total_rows": expected_rep[0],
                "checksum": expected_rep[1],
                "dump_verified": dump_verified,
                "summaries": summaries,
                "trials": by_engine,
            }
        )

    return all_ok, report


def run_self_test() -> int:
    """Pure unit self-test for validators, checksums, diagnostics, manifest, and workloads."""
    # 1. Dump validation + independent checksum (fast modular vs naive loop).
    src = b"const x: number = 1;\r\nfunction f(p: string) { return p; }\n"
    dump = (
        b"261 5 7 1\n"
        b"263 30 32 2\n"
        b"170 33 34 2\n"
    )
    rows = parse_check_dump(dump, src)
    assert len(rows) == 3

    def naive_checksum(rs: list[ROW_FIELDS], reps: int) -> tuple[int, int]:
        c = 0
        total = 0
        for _ in range(reps):
            for r in rs:
                for f in r:
                    c = (c * 31 + f) & sb.MASK64
                total += 1
        return total, c

    for rep in (0, 1, 3, 17):
        assert compute_check_checksum(rows, rep) == naive_checksum(rows, rep)

    # 2. Reject invalid dumps.
    bad_dumps = [
        (b"", False),
        (b"261 5 7 1", False),  # missing trailing LF
        (b"261 5 7 1\r\n", False),  # CR
        (b"261 5 7\n", False),  # 3 fields
        (b"261 5 7 1 0\n", False),  # 5 fields
        (b"261 -5 7 1\n", False),  # negative
        (b"999 5 7 1\n", False),  # bad decl kind
        (b"261 5 7 0\n", False),  # tag 0
        (b"261 5 7 15\n", False),  # unknown tag
        (b"261 8 7 1\n", False),  # inverted span
        (b"261 5 999 1\n", False),  # OOB span
    ]
    for bad, allow_empty in bad_dumps:
        try:
            parse_check_dump(bad, src, allow_empty=allow_empty)
            raise AssertionError(f"expected parse_check_dump to reject {bad!r}")
        except ValueError:
            pass
    assert parse_check_dump(b"", b"", allow_empty=True) == []
    assert parse_check_dump(b"261 5 7 15\n", src, conformance_lib=True) == [(261, 5, 7, 15)]
    assert parse_check_dump(b"261 5 7 10\n261 5 7 11\n261 5 7 12\n261 5 7 13\n261 5 7 14\n", src) == [
        (261, 5, 7, 10),
        (261, 5, 7, 11),
        (261, 5, 7, 12),
        (261, 5, 7, 13),
        (261, 5, 7, 14),
    ]

    # 3. --check-time stderr parser.
    assert parse_check_ns(b"check_ns 12345\n", 20000) == 12345
    for bad_ct, wall in (
        (b"", 20000),
        (b"check_ns 0\n", 20000),
        (b"check_ns 01\n", 20000),
        (b"check_ns 123", 20000),
        (b"check_ns 123\r\n", 20000),
        (b"check_ns 123\nextra\n", 20000),
        (b"check_ns 20000\n", 20000),
        (b"check_ns 25000\n", 20000),
        (b"bind_ns 1234\n", 20000),
        (f"check_ns {bb.U64_MAX + 1}\n".encode(), bb.U64_MAX + 100),
    ):
        try:
            parse_check_ns(bad_ct, wall)
            raise AssertionError(f"expected parse_check_ns to reject {bad_ct!r} (wall={wall})")
        except ValueError:
            pass

    # 4. Diagnostics parser (sorting, dedup, CRLF line lengths, markers).
    assert diagnostic_line_lengths("\ufeffa😀\r\nb\u2028c\rd\u2029".encode()) == [3, 1, 1, 1, 0]
    assert parse_check_diagnostics(b"TS2322 1 7\nTS2345 2 10\n", src) == [
        "TS2322 1 7",
        "TS2345 2 10",
    ]
    for bad_d in (
        b"",
        b"TS2322 1 7",
        b"TS2322 1 7\r\n",
        b"TS2322 0 7\n",
        b"TS2322 1 0\n",
        b"TS2322 1 7\nTS2322 1 7\n",  # duplicate
        b"TS2345 2 10\nTS2322 1 7\n",  # unsorted
        b"TS2322 99 1\n",  # line OOB
        b"TS2322 1 99\n",  # column OOB
        b"panicked TS2322 1 7\n",
    ):
        try:
            parse_check_diagnostics(bad_d, src)
            raise AssertionError(f"expected parse_check_diagnostics to reject {bad_d!r}")
        except ValueError:
            pass

    # 5. Manifest expected_rows structurally valid against corpus files.
    manifest = load_manifest()
    for fname, meta in sorted(manifest.get("valid", {}).items()):
        p = VALID_CORPUS_DIR / fname
        assert p.is_file(), f"missing manifest valid file: {p}"
        data = format_rows(meta["expected_rows"])
        parse_check_dump(data, p.read_bytes(), allow_empty=bool(meta.get("allow_empty_rows", False)))
    for fname, exp_rows in sorted(manifest.get("fixtures_expected_rows", {}).items()):
        p = sb.DEFAULT_FIXTURES_DIR / fname
        assert p.is_file(), f"missing manifest fixture file: {p}"
        parse_check_dump(format_rows(exp_rows), p.read_bytes())

    # 6. Workload generators deterministic, ASCII, LF-only, expected sizes.
    for name in ALL_WORKLOADS:
        w1 = generate_workload_bytes(name)
        w2 = generate_workload_bytes(name)
        assert w1 == w2 and len(w1) >= 256 * 1024
        assert b"\r" not in w1
        w1.decode("ascii")
    for name in sw.STRUCTURAL_WORKLOADS:
        w1 = sw.generate_structural_workload_bytes(name)
        w2 = sw.generate_structural_workload_bytes(name)
        assert w1 == w2 and len(w1) >= sw.STRUCTURAL_SIZES[name]
        assert b"\r" not in w1
        w1.decode("ascii")

    print(
        f"Self-test PASS ({len(ALL_WORKLOADS)} legacy + {len(sw.STRUCTURAL_WORKLOADS)} structural "
        f"workload generators, manifest rows, validators, checksums, --check-time parser)"
    )
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Differential type-checker harness and benchmark runner for TsRT/TSRS."
    )
    p.add_argument("--tsrs", help="TSRS reference checker executable (default: build/tsrs-check)")
    p.add_argument("--rattle", help="Native Rattle checker executable (default: build/rts-o3)")
    p.add_argument("--host", help="Host rustc -O checker executable (default: build/rts-host)")
    p.add_argument(
        "--tsrs-only",
        action="store_true",
        help="Explicitly run only the TSRS reference (required when not comparing >= 2 engines)",
    )
    p.add_argument(
        "--engine",
        action="append",
        default=[],
        help="Additional checker executable as NAME=PATH (repeatable)",
    )
    p.add_argument("--reference", help="Reference engine name (default: tsrs if present, else first)")
    p.add_argument("--self-test", action="store_true", help="Run pure Python unit self-tests and exit")
    p.add_argument("--diff-only", action="store_true", help="Run checker differential checks only")
    p.add_argument(
        "--bench-only",
        action="store_true",
        help="Skip corpus diff checks (workload dumps/checksums still verified before timing)",
    )
    p.add_argument(
        "--check-time",
        action="store_true",
        help="Opt-in phase timing via EXE --check-time FILE.ts REPEATS (stderr check_ns)",
    )
    p.add_argument(
        "--verify-tsc",
        action="store_true",
        help="Verify corpus, fixtures, mutations, and generated workloads with pinned tsc 7.1.2 --strict",
    )
    p.add_argument(
        "--tsc-only",
        action="store_true",
        help="Run only tsc 7.1.2 validation of corpus, fixtures, mutations, and workloads (no checker binaries needed)",
    )
    p.add_argument(
        "--conformance-lib",
        action="store_true",
        help="Use the TSRS iterator library profile for differential checks only",
    )
    p.add_argument("--skip-fixtures", action="store_true", help="Skip tests/fixtures/*.ts in diff check")
    p.add_argument("--skip-es2026", action="store_true", help="Skip ES2026 Error.isError fixtures")
    p.add_argument("--skip-invalid", action="store_true", help="Skip bench/parser-corpus/invalid/*.ts")
    p.add_argument("--skip-mutations", action="store_true", help="Skip negative mutation checks")
    p.add_argument("--extra-corpus", action="append", default=[], help="Extra valid .ts file for diff check")
    p.add_argument(
        "--suite",
        choices=("legacy", "structural", "combined", "members"),
        default="legacy",
        help="Workload suite (members covers tuples, methods, and generic interface bases)",
    )
    p.add_argument(
        "--workloads",
        default=None,
        help=(
            f"Comma-separated workload profiles "
            f"(default: {','.join(ALL_WORKLOADS)} for legacy, "
            f"{','.join(sw.STRUCTURAL_WORKLOADS)} for structural, "
            f"{','.join(cw.COMBINED_WORKLOADS)} for combined, "
            f"{','.join(mw.MEMBERS_WORKLOADS)} for members)"
        ),
    )
    p.add_argument(
        "--workload-dir",
        default=None,
        help="Directory for generated workloads (default depends on --suite)",
    )
    p.add_argument(
        "--target-mib",
        type=float,
        default=16.0,
        help="Target total MiB processed per process run (default: 16.0)",
    )
    p.add_argument("--repeats", type=int, help="Override repeat count for all workloads (positive int)")
    p.add_argument("--max-repeats", type=int, default=2048, help="Cap for auto-computed repeats (default: 2048)")
    p.add_argument("--calibrate", action="store_true", help="Scale repeats up if fastest run < --min-wall-ms")
    p.add_argument(
        "--min-wall-ms",
        type=float,
        default=50.0,
        help="Target minimum wall ms per trial when --calibrate is set (default: 50.0)",
    )
    p.add_argument(
        "--verify-dump-max-mib",
        type=float,
        default=4.0,
        help="Max workload file size (MiB) for pre-timing full dump comparison (default: 4.0)",
    )
    p.add_argument("--warmups", type=int, default=2, help="Warmup rounds per workload (default: 2)")
    p.add_argument("--trials", type=int, default=9, help="Timed trials per workload (default: 9)")
    p.add_argument(
        "--cpu",
        default="auto",
        help="CPU core to pin via sched_setaffinity: integer, 'auto', or 'none' (default: auto)",
    )
    p.add_argument("--no-shim", action="store_true", help="Do not compile/use C wait4 RSS shim")
    p.add_argument("--json", dest="json_path", help="Write full structured JSON report to PATH")
    return p


def _collect_tsc_items(
    args: argparse.Namespace,
    manifest: dict[str, Any],
    workloads: list[tuple[str, Path, int, str]],
) -> list[tuple[str, Path, list[str] | None]]:
    items: list[tuple[str, Path, list[str] | None]] = []
    for fname, meta in sorted(manifest.get("valid", {}).items()):
        if meta.get("suite", args.suite) == args.suite:
            items.append((f"valid/{fname}", VALID_CORPUS_DIR / fname, []))
    for fname, meta in sorted(manifest.get("errors", {}).items()):
        if meta.get("suite", args.suite) == args.suite:
            items.append((f"errors/{fname}", ERRORS_CORPUS_DIR / fname, list(meta.get("tsc_diags", []))))
    if not args.skip_fixtures and sb.DEFAULT_FIXTURES_DIR.is_dir():
        es2026_meta = manifest.get("fixtures_es2026", {})
        for p in sorted(sb.DEFAULT_FIXTURES_DIR.glob("*.ts")):
            if args.skip_es2026 and p.name in es2026_meta:
                continue
            exp: list[str] | None = None if p.name.endswith(".errors.ts") else []
            items.append((f"fixture/{p.name}", p, exp))
    for wname, wpath, _wsize, _wsha in workloads:
        items.append((f"workload/{wname}.ts", wpath, []))
    return items


def main() -> int:
    args = build_arg_parser().parse_args()
    if args.self_test:
        return run_self_test()
    if args.diff_only and args.bench_only:
        raise SystemExit("error: --diff-only and --bench-only are mutually exclusive")
    if args.repeats is not None and args.repeats <= 0:
        raise SystemExit("error: --repeats must be a positive integer")
    if args.warmups < 0 or args.trials <= 0:
        raise SystemExit("error: --warmups must be >= 0 and --trials must be > 0")
    if args.target_mib <= 0 or args.verify_dump_max_mib < 0 or args.min_wall_ms <= 0:
        raise SystemExit("error: --target-mib and --min-wall-ms must be > 0 and --verify-dump-max-mib >= 0")

    suite_workloads, default_workload_dir = {
        "legacy": (ALL_WORKLOADS, DEFAULT_WORKLOAD_DIR),
        "structural": (sw.STRUCTURAL_WORKLOADS, DEFAULT_STRUCTURAL_WORKLOAD_DIR),
        "combined": (cw.COMBINED_WORKLOADS, DEFAULT_COMBINED_WORKLOAD_DIR),
        "members": (mw.MEMBERS_WORKLOADS, DEFAULT_MEMBERS_WORKLOAD_DIR),
    }[args.suite]
    gate_workloads = args.suite in ("combined", "members")
    args.verify_tsc = args.verify_tsc or gate_workloads
    raw_workloads = ",".join(suite_workloads) if args.workloads is None else args.workloads
    workload_names = [w.strip() for w in raw_workloads.split(",") if w.strip()]
    unknown = [w for w in workload_names if w not in suite_workloads]
    if unknown:
        raise SystemExit(
            f"error: unknown workload(s) for suite {args.suite!r}: {unknown}; valid: {list(suite_workloads)}"
        )

    manifest = load_manifest()
    overall_ok = True
    json_data: dict[str, Any] = {
        "suite": args.suite,
        "mode": "check_time" if args.check_time else "check",
        "env": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_model": sb.cpu_model(),
            "repo_head": sb.git_rev(sb.REPO_ROOT),
            "tsrs_head": sb.git_rev(sb.REPO_ROOT / ".tools" / "tsrs"),
            "parent_rss_kib_at_start": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        },
    }

    workloads: list[tuple[str, Path, int, str]] = []
    if not args.diff_only or args.verify_tsc or args.tsc_only or not args.skip_mutations:
        wl_dir = (
            Path(args.workload_dir).expanduser()
            if args.workload_dir is not None
            else default_workload_dir
        )
        workloads = ensure_workloads(wl_dir, workload_names, suite=args.suite)

    if args.verify_tsc or args.tsc_only:
        tsc_items = _collect_tsc_items(args, manifest, workloads)
        tsc_ok, tsc_details = verify_with_tsc(tsc_items)
        overall_ok = overall_ok and tsc_ok
        json_data["tsc_verification"] = {"ok": tsc_ok, "files": tsc_details}
        if args.tsc_only:
            json_data["ok"] = overall_ok
            if args.json_path:
                out_path = Path(args.json_path).expanduser()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(json.dumps(json_data, indent=2) + "\n", encoding="utf-8")
            return 0 if overall_ok else 1

    engines = resolve_engines(args)
    if args.reference:
        matches = [e for e in engines if e.name == args.reference]
        if not matches:
            raise SystemExit(f"error: reference engine {args.reference!r} not available")
        ref_engine = matches[0]
    else:
        tsrs_match = [e for e in engines if e.name == "tsrs"]
        ref_engine = tsrs_match[0] if tsrs_match else engines[0]

    pinned_cpu = sb.pin_cpu(args.cpu)
    json_data["env"]["pinned_cpu"] = pinned_cpu
    json_data["engines"] = [{"name": e.name, "path": str(e.path), "sha256": e.sha256} for e in engines]
    json_data["reference"] = ref_engine.name
    json_data["tsrs_differential_library"] = "minimal-with-iterators" if args.conformance_lib else "minimal"
    json_data["tsrs_timing_library"] = "minimal"
    if args.conformance_lib and not args.bench_only:
        print("TSRS differential checks use the iterator library profile. Timing uses the historical minimal library.")

    print(f"Environment: {platform.platform()} | cpu={sb.cpu_model()} | pinned_cpu={pinned_cpu}")
    for eng in engines:
        print(f"Engine: {eng.name:<8} -> {eng.path} (sha256={eng.sha256[:12]})")

    with tempfile.TemporaryDirectory(prefix="tsrt-check-bench-") as tmp_s:
        launcher = sb.Launcher(use_shim=not args.no_shim, temp_dir=Path(tmp_s))
        json_data["env"]["rss_source"] = launcher.rss_source
        if launcher.rss_source != "c_wait4_shim":
            print(
                "[note] using Python posix_spawn+wait4 fallback; peak RSS may be floored "
                "by parent Python RSS"
            )

        if not args.bench_only:
            valid_entries = collect_valid_entries(args, manifest)
            if gate_workloads:
                valid_entries.extend((path, "workload", False, None) for _, path, _, _ in workloads)
            error_entries = collect_error_entries(args, manifest)
            invalid_files = (
                []
                if args.skip_invalid or not bp.INVALID_CORPUS_DIR.is_dir()
                else sorted(bp.INVALID_CORPUS_DIR.glob("*.ts"))
            )
            diff_ok, diff_report = run_differential(
                launcher,
                engines,
                ref_engine,
                valid_entries,
                error_entries,
                invalid_files,
                check_time=args.check_time,
                verify_tsc=args.verify_tsc,
                conformance_lib=args.conformance_lib,
            )
            overall_ok = overall_ok and diff_ok
            json_data["differential"] = diff_report

            if not args.skip_mutations:
                mut_ok, mut_report = run_mutations(
                    launcher,
                    engines,
                    workloads,
                    check_time=args.check_time,
                    verify_tsc=args.verify_tsc,
                    suite=args.suite,
                    conformance_lib=args.conformance_lib,
                )
                overall_ok = overall_ok and mut_ok
                json_data["mutations"] = mut_report

        if not args.diff_only and (not gate_workloads or overall_ok):
            bench_ok, bench_report = run_benchmarks(
                launcher, engines, ref_engine, workloads, args
            )
            overall_ok = overall_ok and bench_ok
            json_data["benchmarks"] = bench_report

    # Re-verify binary hashes after benchmark to guarantee binaries stayed untouched.
    changed: list[str] = []
    for eng in engines:
        after_sha = sb.sha256_file(eng.path)
        if after_sha != eng.sha256:
            changed.append(f"{eng.name}: {eng.sha256[:12]} -> {after_sha[:12]}")
    if changed:
        print(f"[FAIL] engine binary hash changed during run: {', '.join(changed)}")
        overall_ok = False
    json_data["binaries_unchanged"] = not changed

    json_data["ok"] = overall_ok
    if args.json_path:
        out_path = Path(args.json_path).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(json_data, indent=2) + "\n", encoding="utf-8")
        print(f"\nWrote JSON report to {out_path}")

    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
