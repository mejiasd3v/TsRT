#!/usr/bin/env python3
"""Differential emitter/printer conformance harness and benchmark runner for TsRT/TSRS.

Pure Python stdlib. Reuses bench/bench.py's timing, CPU pinning, IQR helper,
and C wait4(2) RSS shim (bench/rusage_shim.c), bench/bench_parser.py's
controlled syntax-rejection helper, bench/bench_binder.py's shared tsc path,
strict summary parser, and u64 constants, and bench/bench_checker.py's tsc
version check without modifying any existing harness file.

Shared executable protocol (identical across all three binaries):
  tsrs:   build/tsrs-emit
  rattle: build/rts-o3
  host:   build/rts-host

  EXE FILE.ts                    -> exact JS bytes on stdout; exit 0 clean,
                                    exit 2 semantic/binder errors WITH JS plus
                                    sorted deduped 'line:column TS<code>\\n' on
                                    stderr, exit 1 syntax/unsupported/CLI error
                                    with empty stdout and non-empty stderr.
  EXE --emit FILE.ts 0           -> identical to `EXE FILE.ts`.
  EXE --emit FILE.ts REPEATS     -> REPEATS >= 1: read once, N fresh
                                    parse+bind+check+transform+print+checksum+
                                    teardown passes (no cached trees). Clean
                                    stdout: '<total_js_bytes> <checksum>\\n'
                                    (u64 wrapping checksum seeded 0, *31 + byte
                                    for every emitted JS byte across repeats).
                                    On semantic errors: exit 2, empty stdout,
                                    same diagnostics on stderr, no emit_ns.
  EXE --emit-time FILE.ts N      -> N >= 1 only (0 rejected with exit 1): same
                                    stdout as --emit, plus single stderr line
                                    'emit_ns <positive decimal total>\\n' via
                                    Instant bracketing transform + JS print to
                                    in-memory output after semantic checks on
                                    each fresh file (outside IO, parse/bind/
                                    check, checksum, and teardown).

Benchmark modes:
  - wall (default, uninstrumented one-shot): `EXE FILE.ts` -> emitted JS on
    stdout (startup + read + parse + bind + check + emit + write), CPU time
    and wait4(2) peak RSS. Every trial's raw JS bytes are validated against
    pinned tsc 7.1.2 outside timing.
  - emit-time (opt-in phase timing): `EXE --emit-time FILE.ts REPEATS` on
    fresh checked inputs with independently recomputed checksums at N=1, 3,
    and the measured repeat count (default target 4.0 MiB/trial).
  - emit-repeats (optional uninstrumented repeated): `EXE --emit FILE.ts N`.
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
import bench_checker as bc  # noqa: E402
import bench_parser as bp  # noqa: E402
import combined_workloads as cw  # noqa: E402
import members_workloads as mw  # noqa: E402
import structural_workloads as sw  # noqa: E402

EMITTER_CORPUS_DIR = BENCH_DIR / "emitter-corpus"
VALID_CORPUS_DIR = EMITTER_CORPUS_DIR / "valid"
ERRORS_CORPUS_DIR = EMITTER_CORPUS_DIR / "errors"
MANIFEST_PATH = EMITTER_CORPUS_DIR / "manifest.json"
DEFAULT_WORKLOAD_DIR = sb.REPO_ROOT / "build" / "emitter-harness" / "workloads"
DEFAULT_STRUCTURAL_WORKLOAD_DIR = (
    sb.REPO_ROOT / "build" / "emitter-harness" / "structural-workloads"
)
DEFAULT_COMBINED_WORKLOAD_DIR = DEFAULT_WORKLOAD_DIR.parent / "combined-workloads"
DEFAULT_MEMBERS_WORKLOAD_DIR = DEFAULT_WORKLOAD_DIR.parent / "members-workloads"

# Exact strict flags matching tests/differential.py (bb.TSC_FLAGS without --noEmit).
TSC_EMIT_FLAGS: tuple[str, ...] = tuple(f for f in bb.TSC_FLAGS if f != "--noEmit")

ALL_WORKLOADS = (
    "primitives",
    "functions_calls",
    "arithmetic_chains",
    "comments_mixed",
    "heldout_large",
)

EMIT_DIAG_RE = re.compile(r"^([1-9][0-9]*):([1-9][0-9]*) TS([0-9]+)$")
TSC_LINE_RE = re.compile(r".+\.ts\((\d+),(\d+)\): error (TS\d+): .*")
EMIT_NS_RE = re.compile(rb"^emit_ns ([1-9][0-9]*)\n$")

UNSUPPORTED_SUBSET_SNIPPETS = (
    "declare const indexed: { [key: string]: number }; const xs = { ...indexed };",
    "function f() { return 1;",
    "let n: Date = 2;",
)


def engine_args(
    path: Path,
    mode: str,
    repeats: int = 0,
) -> list[str]:
    if mode == "oneshot":
        return [str(path)]
    if mode == "emit":
        if repeats < 0:
            raise ValueError("--emit requires REPEATS >= 0")
        return ["--emit", str(path), str(repeats)]
    if mode == "emit-time":
        if repeats <= 0:
            raise ValueError("--emit-time requires REPEATS >= 1")
        return ["--emit-time", str(path), str(repeats)]
    raise ValueError(f"unknown invocation mode: {mode!r}")


def compute_js_checksum(js_bytes: bytes, repeats: int = 1) -> tuple[int, int]:
    """Compute (total_js_bytes, wrapping_u64_checksum) over `repeats` passes.

    Checksum starts at 0 once and updates `checksum = (checksum * 31 + byte) & u64_max`
    for each unsigned byte in exact output order continuously across iterations.
    """
    if repeats < 0:
        raise ValueError(f"repeats must be non-negative, got {repeats}")
    n = len(js_bytes)
    if repeats == 0 or n == 0:
        return n * repeats, 0

    mask = sb.MASK64
    single = 0
    for b in js_bytes:
        single = (single * 31 + b) & mask

    if repeats == 1:
        return n, single

    mult = pow(31, n, bb.U64_MOD)
    checksum = 0
    for _ in range(repeats):
        checksum = (checksum * mult + single) & mask
    return n * repeats, checksum


def parse_emit_ns(stderr: bytes, wall_ns: int) -> int:
    """Validate and parse exact `^emit_ns [1-9][0-9]*\\n$` stderr payload."""
    m = EMIT_NS_RE.fullmatch(stderr)
    if not m:
        raise ValueError(
            f"invalid --emit-time stderr (expected '^emit_ns [1-9][0-9]*\\n$'), got {stderr!r}"
        )
    emit_ns = int(m.group(1))
    if emit_ns <= 0 or emit_ns > bb.U64_MAX:
        raise ValueError(f"emit_ns out of positive u64 range: {emit_ns}")
    if emit_ns >= wall_ns:
        raise ValueError(f"emit_ns ({emit_ns}) must be < process wall_ns ({wall_ns})")
    return emit_ns


def parse_emit_diagnostics(stderr: bytes, src_bytes: bytes) -> list[str]:
    """Validate sorted, deduped `line:column TS<code>` LF-terminated diagnostics."""
    if b"\r" in stderr:
        raise ValueError(f"emit diagnostics contain CR byte: {stderr!r}")
    try:
        text = stderr.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"emit diagnostics not valid ASCII: {exc}") from exc
    if not text or not text.endswith("\n"):
        raise ValueError(f"emit diagnostics must be non-empty and LF-terminated: {stderr!r}")

    text_low = text.lower()
    for marker in bp.BAD_REJECT_MARKERS:
        if marker in text_low:
            raise ValueError(f"non-semantic failure marker ({marker!r}) in stderr: {text!r}")

    line_lens = bc.diagnostic_line_lengths(src_bytes)
    lines = text.split("\n")[:-1]
    keys: list[tuple[int, int, int]] = []
    seen: set[tuple[int, int, int]] = set()
    for lineno, line in enumerate(lines, 1):
        m = EMIT_DIAG_RE.match(line)
        if not m:
            raise ValueError(
                f"emit diagnostic line {lineno}: expected 'line:column TS<code>', got {line!r}"
            )
        row = int(m.group(1))
        col = int(m.group(2))
        code = int(m.group(3))
        if row > len(line_lens):
            raise ValueError(
                f"emit diagnostic line {lineno}: line {row} out of range (max {len(line_lens)})"
            )
        if col > line_lens[row - 1] + 1:
            raise ValueError(
                f"emit diagnostic line {lineno}: column {col} out of range for line {row} "
                f"(len={line_lens[row - 1]})"
            )
        key = (row, col, code)
        if key in seen:
            raise ValueError(f"emit diagnostic line {lineno}: duplicate diagnostic {line!r}")
        seen.add(key)
        keys.append(key)

    if keys != sorted(keys):
        raise ValueError(
            f"emit diagnostics are not sorted by (line, column, code): {lines!r}"
        )
    return lines


def first_byte_diff(expected: bytes, actual: bytes) -> str:
    """Describe the exact first differing byte with no normalization."""
    limit = min(len(expected), len(actual))
    idx = 0
    while idx < limit and expected[idx] == actual[idx]:
        idx += 1
    if idx == limit and len(expected) == len(actual):
        return "identical"
    line = expected[:idx].count(b"\n") + 1
    col = idx - expected.rfind(b"\n", 0, idx)
    ctx_start = max(0, idx - 24)
    exp_slice = expected[ctx_start : idx + 32]
    got_slice = actual[ctx_start : idx + 32]
    return (
        f"byte {idx} (line {line}, col {col}, want_len={len(expected)}, got_len={len(actual)}): "
        f"want={exp_slice!r} got={got_slice!r}"
    )


def load_manifest() -> dict[str, Any]:
    if not MANIFEST_PATH.is_file():
        return {"valid": {}, "errors": {}, "fixtures_es2026": {}}
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def run_tsc_emit_isolated(path: Path) -> tuple[int, bytes, list[str], bytes]:
    """Run pinned tsc 7.1.2 --strict in an isolated temp dir and return raw JS bytes."""
    src_abs = path.resolve()
    with tempfile.TemporaryDirectory(prefix="tsrt-tsc-emit-") as iso_dir:
        out_dir = Path(iso_dir)
        res = subprocess.run(
            [str(bb.TSC_BIN), *TSC_EMIT_FLAGS, "--outDir", str(out_dir), str(src_abs)],
            cwd=iso_dir,
            capture_output=True,
        )
        js_path = out_dir / src_abs.with_suffix(".js").name
        js_bytes = js_path.read_bytes() if js_path.is_file() else b""

    keys: list[tuple[int, int, int]] = []
    seen: set[tuple[int, int, int]] = set()
    for line in res.stdout.decode("utf-8", errors="replace").splitlines():
        if keys and line.startswith("  "):
            continue
        m = TSC_LINE_RE.fullmatch(line)
        if not m:
            raise RuntimeError(f"unexpected tsc output for {path.name}: {line!r}")
        row, col, code_s = m.groups()
        key = (int(row), int(col), int(code_s[2:]))
        if key not in seen:
            seen.add(key)
            keys.append(key)
    keys.sort()
    diags = [f"{row}:{col} TS{code}" for row, col, code in keys]

    if not res.stderr and res.returncode in (0, 2):
        if not js_bytes:
            raise RuntimeError(f"tsc produced no JS file for {path.name}")
        if b"\r" in js_bytes or not js_bytes.endswith(b"\n"):
            raise RuntimeError(f"unexpected tsc line endings for {path.name}: {js_bytes[:80]!r}")
    return res.returncode, js_bytes, diags, res.stderr


def generate_workload_bytes(profile: str) -> bytes:
    """Deterministically generate valid ASCII strict-subset emitter workloads.

    Stays strictly inside the shared compiler-mode subset: single initialized
    const/let/var, primitive types/values (simple decimal ints, unescaped ASCII
    strings, booleans), arithmetic/comparisons/unary ops, single-return functions
    (no newline after `return`), forward calls only to explicitly typed callees,
    line/block comments, no libs/imports, and unique global prefixes.
    """
    specs: dict[str, int] = {
        "primitives": 256 * 1024,
        "functions_calls": 256 * 1024,
        "arithmetic_chains": 256 * 1024,
        "comments_mixed": 256 * 1024,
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

        if profile == "primitives":
            text = (
                f"const pr_n_{i}: number = {n1};\n"
                f"let pr_m_{i} = {n2};\n"
                f"var pr_s_{i}: string = \"pr_{i}\";\n"
                f"const pr_b_{i}: boolean = {b};\n"
                f"let pr_nb_{i} = !pr_b_{i};\n"
                f"var pr_neg_{i}: number = -pr_n_{i};\n"
                f"const pr_pos_{i}: number = +pr_m_{i};\n"
                f"let pr_sum_{i} = pr_n_{i} + pr_m_{i};\n"
                f"const pr_cmp_{i}: boolean = pr_sum_{i} >= {n3};\n"
                f"var pr_out_{i}: string = pr_s_{i} + \"=\" + pr_sum_{i} + \":\" + pr_nb_{i} + \":\" + pr_cmp_{i};\n"
            )
        elif profile == "functions_calls":
            text = (
                f"function fc_add_{i}(a: number, b: number): number {{ return a + b; }}\n"
                f"function fc_mul_{i}(a: number, b: number): number {{\n"
                f"    return a * b + {n3};\n"
                f"}}\n"
                f"function fc_cmp_{i}(v: number, lim: number) {{ return (v >= lim) === {b}; }}\n"
                f"function fc_fmt_{i}(\n"
                f"    tag: string,\n"
                f"    n: number,\n"
                f"    ok: boolean,\n"
                f"): string {{\n"
                f"    return tag + n + \"=\" + ok;\n"
                f"}}\n"
                f"const fc_fwd_{i}: number = fc_step_{i}({n1}, {n2});\n"
                f"function fc_step_{i}(x: number, y: number): number {{ return fc_add_{i}(x, y) + {n4}; }}\n"
                f"let fc_v1_{i}: number = fc_mul_{i}(fc_fwd_{i}, fc_add_{i}({n2}, {n3}));\n"
                f"var fc_v2_{i} = fc_cmp_{i}(fc_v1_{i}, {n1});\n"
                f"const fc_out_{i}: string = fc_fmt_{i}(\n"
                f"    \"fc_{i}:\",\n"
                f"    fc_v1_{i},\n"
                f"    fc_v2_{i},\n"
                f");\n"
            )
        elif profile == "arithmetic_chains":
            text = (
                f"const ac_r_{i}: number = ({n1} + {n2}) * 3;\n"
                f"const ac_1_{i}: number = ac_r_{i} + {n3} * {n4} - {n1};\n"
                f"const ac_2_{i} = (ac_1_{i} / 2) + (ac_r_{i} % 17);\n"
                f"const ac_3_{i} = - -ac_2_{i} + +ac_1_{i};\n"
                f"const ac_4_{i} = (ac_1_{i} - -ac_2_{i}) + (ac_3_{i} - +{n4});\n"
                f"const ac_5_{i}: boolean = ac_4_{i} < ac_1_{i};\n"
                f"const ac_6_{i}: boolean = (ac_4_{i} <= ac_r_{i}) !== (ac_2_{i} > {n3});\n"
                f"const ac_7_{i} = (ac_5_{i} == {nb}) === (ac_6_{i} != {b});\n"
                f"const ac_8_{i}: string = \"ac_{i}=\" + ac_4_{i} + \"_\" + ac_7_{i};\n"
            )
        elif profile == "comments_mixed":
            text = (
                f"// cm entry {i}\n"
                f"/* block header {i} */\n"
                f"const /* c */ cm_a_{i}: number = {n1} + /* rhs */ {n2};\n"
                f"/* multi-line\n"
                f" * comment {i}\n"
                f" */\n"
                f"let cm_b_{i}: number = cm_a_{i} * 2; // trailing {i}\n"
                f"/**/var cm_c_{i} = cm_b_{i} - -({n3} + {n4});\n"
                f"function cm_fn_{i}(/* p */ x: number, /* q */ y: number): number {{ /* b */ return x + /* m */ y; }}\n"
                f"const cm_s_{i}: string = \"cm_{i}=\" + cm_fn_{i}(cm_a_{i}, cm_c_{i}); // done\n"
            )
        elif profile == "heldout_large":
            h1 = (i * 53 + 29) % 4093 + 1
            h2 = (i * 41 + 17) % 1021 + 1
            h3 = (i * 23 + 11) % 251 + 1
            h4 = (i * 13 + 7) % 61 + 1
            branch = i % 4
            if branch == 0:
                text = (
                    f"// heldout primitives {i}\n"
                    f"const ho_a_{i}: number = {h1} + {h2} * 2;\n"
                    f"let ho_b_{i} = ho_a_{i} * 3 + {h3};\n"
                    f"var ho_c_{i}: boolean = ho_b_{i} >= {h4};\n"
                    f"const ho_d_{i}: string = \"ho_{i}=\" + ho_b_{i} + \":\" + ho_c_{i};\n"
                )
            elif branch == 1:
                text = (
                    f"/* heldout arithmetic {i} */\n"
                    f"const ho_x0_{i}: number = ({h1} + {h2}) * {h4};\n"
                    f"const ho_x1_{i} = (ho_x0_{i} / 2) + (ho_x0_{i} % 19);\n"
                    f"const ho_x2_{i} = - -ho_x1_{i} - -{h3};\n"
                    f"const ho_x3_{i}: boolean = (ho_x2_{i} !== {h1}) === {b};\n"
                    f"const ho_x4_{i}: string = \"ar_\" + ho_x2_{i} + \"_\" + ho_x3_{i};\n"
                )
            elif branch == 2:
                text = (
                    f"function ho_s_{i}(a: number, b: number): number {{ return (a + b) * {h4}; }}\n"
                    f"function ho_m_{i}(tag: string, v: number): string {{\n"
                    f"    return tag + (v + {h3});\n"
                    f"}}\n"
                    f"const ho_f1_{i} = ho_s_{i}({h1}, {h2}) + {h3};\n"
                    f"let ho_f2_{i}: string = ho_m_{i}(\"f{i}=\", ho_f1_{i});\n"
                )
            else:
                text = (
                    f"/* multi\n * forward {i}\n */\n"
                    f"const ho_fw_{i}: number = ho_cal_{i}({h1}, {h2});\n"
                    f"function ho_cal_{i}(x: number, y: number): number {{ return ho_hlp_{i}(x + y) * 2; }}\n"
                    f"function ho_hlp_{i}(z: number): number {{ return z + {h4}; }}\n"
                    f"function ho_ok_{i}(n: number) {{ return n !== {h3}; }}\n"
                    f"const ho_str_{i}: string = \"fw_\" + ho_fw_{i} + \"=\" + ho_ok_{i}(ho_fw_{i}); // end\n"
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


def resolve_engines(args: argparse.Namespace) -> list[sb.Engine]:
    explicit_any = any(
        (args.tsrs is not None, args.rattle is not None, args.host is not None, bool(args.engine))
    )
    if args.tsrs_only:
        if args.rattle is not None or args.host is not None or args.engine:
            raise SystemExit("error: --tsrs-only cannot be combined with --rattle, --host, or --engine")
        tsrs_path = Path(args.tsrs).expanduser() if args.tsrs else sb.REPO_ROOT / "build" / "tsrs-emit"
        if not tsrs_path.is_file() or not os.access(tsrs_path, os.X_OK):
            raise SystemExit(f"error: engine 'tsrs' not executable: {tsrs_path}")
        resolved = tsrs_path.resolve()
        return [sb.Engine(name="tsrs", path=resolved, sha256=sb.sha256_file(resolved))]

    defaults = [
        ("tsrs", args.tsrs, sb.REPO_ROOT / "build" / "tsrs-emit"),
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
            "error: missing/non-executable emitter engine(s): "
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
) -> list[tuple[Path, str, str]]:
    """Return list of (path, category, tier)."""
    entries: list[tuple[Path, str, str]] = []
    valid_meta = manifest.get("valid", {})
    es2026_meta = manifest.get("fixtures_es2026", {})

    if VALID_CORPUS_DIR.is_dir():
        for p in sorted(VALID_CORPUS_DIR.glob("*.ts")):
            meta = valid_meta.get(p.name, {})
            tier = str(meta.get("tier", "compiler"))
            if args.skip_extended and tier == "extended":
                continue
            entries.append((p, "valid", tier))

    if not args.skip_fixtures and sb.DEFAULT_FIXTURES_DIR.is_dir():
        for p in sorted(sb.DEFAULT_FIXTURES_DIR.glob("*.ts")):
            if p.name.endswith(".errors.ts"):
                continue
            if args.skip_es2026 and p.name in es2026_meta:
                continue
            entries.append((p, "fixture", "compiler"))

    for extra in args.extra_corpus:
        p = Path(extra).expanduser()
        if not p.is_file():
            raise SystemExit(f"error: --extra-corpus file not found: {p}")
        entries.append((p.resolve(), "extra", "extra"))
    return entries


def collect_error_entries(
    args: argparse.Namespace,
    manifest: dict[str, Any],
) -> list[tuple[Path, str, str, list[str] | None, str | None]]:
    """Return list of (path, category, tier, expected_diags_or_none, known_note_or_none)."""
    entries: list[tuple[Path, str, str, list[str] | None, str | None]] = []
    err_meta = manifest.get("errors", {})
    es2026_meta = manifest.get("fixtures_es2026", {})

    if ERRORS_CORPUS_DIR.is_dir():
        for p in sorted(ERRORS_CORPUS_DIR.glob("*.ts")):
            meta = err_meta.get(p.name, {})
            tier = str(meta.get("tier", "compiler"))
            if args.skip_extended and tier == "extended":
                continue
            exp = meta.get("tsc_diags")
            entries.append(
                (
                    p,
                    "error",
                    tier,
                    list(exp) if exp is not None else None,
                    meta.get("known_note"),
                )
            )

    if not args.skip_fixtures and sb.DEFAULT_FIXTURES_DIR.is_dir():
        for p in sorted(sb.DEFAULT_FIXTURES_DIR.glob("*.errors.ts")):
            if args.skip_es2026 and p.name in es2026_meta:
                continue
            entries.append((p, "fixture_error", "compiler", None, None))

    return entries


def verify_with_tsc(
    valid_entries: list[tuple[Path, str, str]],
    error_entries: list[tuple[Path, str, str, list[str] | None, str | None]],
    workloads: list[tuple[str, Path, int, str]],
) -> tuple[bool, list[dict[str, Any]]]:
    ok_tsc, err = bc.ensure_tsc_available()
    if not ok_tsc:
        print(f"[FAIL] {err}")
        return False, []

    total = len(valid_entries) + len(error_entries) + len(workloads)
    print(f"\n=== tsc 7.1.2 Emit Verification ({total} file(s)) ===")
    ok = True
    details: list[dict[str, Any]] = []

    checks: list[tuple[str, Path, int, list[str] | None]] = []
    for p, cat, _tier in valid_entries:
        checks.append((f"{cat}/{p.name}", p, 0, []))
    for p, cat, _tier, exp_diags, _note in error_entries:
        checks.append((f"{cat}/{p.name}", p, 2, exp_diags))
    for wname, wpath, _wsize, _wsha in workloads:
        checks.append((f"workload/{wname}.ts", wpath, 0, []))

    for label, path, want_rc, want_diags in checks:
        try:
            rc, js_bytes, diags, stderr = run_tsc_emit_isolated(path)
        except RuntimeError as exc:
            ok = False
            print(f"[FAIL] {label}: {exc}")
            details.append({"label": label, "ok": False, "error": str(exc)})
            continue

        passed = (
            rc == want_rc
            and not stderr
            and bool(js_bytes)
            and (want_diags is None or diags == want_diags)
            and (want_rc == 0 or bool(diags))
        )
        if not passed:
            ok = False
            print(
                f"[FAIL] {label}: rc={rc} (want {want_rc}) js={len(js_bytes)}B "
                f"diags={diags!r} (want {want_diags!r}) stderr={stderr!r}"
            )
        else:
            desc = "OK" if not diags else f"{len(diags)} diags"
            print(f"[ OK ] {label} ({desc}, js={len(js_bytes)}B)")
        details.append(
            {
                "label": label,
                "ok": passed,
                "rc": rc,
                "js_bytes": len(js_bytes),
                "diags": diags,
                "expected_diags": want_diags,
            }
        )
    return ok, details


def _check_cli_error_case(res: sb.RunResult, label: str) -> str | None:
    if res.exit_code != 1:
        return f"{label}: expected exit=1, got exit={res.exit_code}"
    if res.stdout:
        return f"{label}: expected empty stdout, got {len(res.stdout)} bytes"
    if not res.stderr.strip():
        return f"{label}: expected non-empty stderr"
    if b"emit_ns" in res.stderr:
        return f"{label}: unexpected emit_ns on failed CLI invocation: {res.stderr!r}"
    return None


def _check_emit_time_summary(
    res: sb.RunResult,
    expected: tuple[int, int],
    label: str,
) -> tuple[int | None, str | None]:
    if res.exit_code != 0:
        return None, f"{label}: exit={res.exit_code} stderr={res.stderr.decode(errors='replace').strip()!r}"
    try:
        got = bb.parse_summary_strict(res.stdout)
        emit_ns = parse_emit_ns(res.stderr, res.wall_ns)
    except ValueError as exc:
        return None, f"{label}: {exc}"
    if got != expected:
        return None, f"{label}: stdout mismatch expected={expected} got={got}"
    return emit_ns, None


def run_differential(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    valid_entries: list[tuple[Path, str, str]],
    error_entries: list[tuple[Path, str, str, list[str] | None, str | None]],
    invalid_files: list[Path],
    *,
    emit_time: bool = False,
    conformance_lib: bool = False,
) -> tuple[bool, dict[str, Any]]:
    ok_tsc, err = bc.ensure_tsc_available()
    if not ok_tsc:
        raise SystemExit(f"error: {err}")

    print(
        f"\n=== Emitter Differential Check vs tsc 7.1.2 "
        f"({len(valid_entries)} valid, {len(error_entries)} errors, "
        f"{len(invalid_files)} syntax-invalid, emit_time_smoke={emit_time}) ==="
    )
    run = bc.differential_runner(launcher, conformance_lib)
    ok = True
    valid_details: list[dict[str, Any]] = []

    for path, category, tier in valid_entries:
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        rc, want_js, want_diags, tsc_err = run_tsc_emit_isolated(path)
        if rc != 0 or tsc_err or want_diags:
            ok = False
            msg = f"tsc rc={rc} diags={want_diags!r} stderr={tsc_err!r}"
            print(f"[FAIL] {rel} [tsc]: {msg}")
            valid_details.append({"file": str(rel), "category": category, "tier": tier, "ok": False, "error": msg})
            continue

        exp1 = compute_js_checksum(want_js, 1)
        exp3 = compute_js_checksum(want_js, 3)
        file_ok = True
        rec: dict[str, Any] = {
            "file": str(rel),
            "category": category,
            "tier": tier,
            "js_bytes": len(want_js),
            "checksum_r1": exp1[1],
            "checksum_r3": exp3[1],
            "engines": {},
        }

        for eng in engines:
            eng_err: str | None = None
            for mode, rep, label in (
                ("oneshot", 0, "oneshot"),
                ("emit", 0, "--emit 0"),
            ):
                res = run(eng, engine_args(path, mode, rep))
                if res.exit_code != 0:
                    eng_err = f"{label}: exit={res.exit_code} stderr={res.stderr.decode(errors='replace').strip()!r}"
                    break
                if res.stderr:
                    eng_err = f"{label}: unexpected stderr={res.stderr!r}"
                    break
                if res.stdout != want_js:
                    eng_err = f"{label}: JS mismatch {first_byte_diff(want_js, res.stdout)}"
                    break

            if eng_err is None:
                for rep, exp in ((1, exp1), (3, exp3)):
                    res = run(eng, engine_args(path, "emit", rep))
                    if res.exit_code != 0:
                        eng_err = f"--emit {rep}: exit={res.exit_code} stderr={res.stderr.decode(errors='replace').strip()!r}"
                        break
                    if res.stderr:
                        eng_err = f"--emit {rep}: unexpected stderr={res.stderr!r}"
                        break
                    try:
                        got = bb.parse_summary_strict(res.stdout)
                    except ValueError as exc:
                        eng_err = f"--emit {rep}: {exc}"
                        break
                    if got != exp:
                        eng_err = f"--emit {rep}: checksum mismatch expected={exp} got={got}"
                        break

            if eng_err is None and emit_time:
                for rep, exp in ((1, exp1), (3, exp3)):
                    res = run(eng, engine_args(path, "emit-time", rep))
                    _ns, err_s = _check_emit_time_summary(res, exp, f"--emit-time {rep}")
                    if err_s is not None:
                        eng_err = err_s
                        break

            if eng_err is None:
                rec["engines"][eng.name] = "ok"
            else:
                file_ok = False
                ok = False
                rec["engines"][eng.name] = eng_err
                print(f"[FAIL] {rel} [{eng.name}]: {eng_err}")

        if file_ok:
            print(f"[ OK ] {rel} ({category}/{tier}, js={len(want_js)}B, c1={exp1[1]}, c3={exp3[1]})")
        rec["ok"] = file_ok
        valid_details.append(rec)

    error_details: list[dict[str, Any]] = []
    for path, category, tier, manifest_diags, known_note in error_entries:
        src_bytes = path.read_bytes()
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        rc, want_js, want_diags, tsc_err = run_tsc_emit_isolated(path)
        if rc != 2 or tsc_err or not want_diags:
            ok = False
            msg = f"tsc rc={rc} diags={want_diags!r} stderr={tsc_err!r}"
            print(f"[FAIL] {rel} [tsc]: {msg}")
            error_details.append({"file": str(rel), "category": category, "tier": tier, "ok": False, "error": msg})
            continue
        if manifest_diags is not None and want_diags != manifest_diags:
            ok = False
            msg = f"tsc diags={want_diags!r} != manifest={manifest_diags!r}"
            print(f"[FAIL] {rel} [manifest]: {msg}")
            error_details.append({"file": str(rel), "category": category, "tier": tier, "ok": False, "error": msg})
            continue

        file_ok = True
        rec = {
            "file": str(rel),
            "category": category,
            "tier": tier,
            "js_bytes": len(want_js),
            "diags": want_diags,
            "known_note": known_note,
            "engines": {},
        }

        for eng in engines:
            eng_err = None
            # Emit modes with JS output on semantic error.
            for mode, rep, label in (("oneshot", 0, "oneshot"), ("emit", 0, "--emit 0")):
                res = run(eng, engine_args(path, mode, rep))
                if res.exit_code != 2:
                    eng_err = f"{label}: expected exit=2, got exit={res.exit_code}"
                    break
                if res.stdout != want_js:
                    eng_err = f"{label}: JS mismatch {first_byte_diff(want_js, res.stdout)}"
                    break
                try:
                    diags = parse_emit_diagnostics(res.stderr, src_bytes)
                except ValueError as exc:
                    eng_err = f"{label}: {exc}"
                    break
                if diags != want_diags:
                    eng_err = f"{label}: diag mismatch got={diags!r} want={want_diags!r}"
                    break

            # Positive-repeat modes must return exit 2 with EMPTY stdout, same diagnostics, no emit_ns.
            if eng_err is None:
                rep_modes = [("emit", 1, "--emit 1"), ("emit", 3, "--emit 3")]
                if emit_time:
                    rep_modes.extend(
                        [("emit-time", 1, "--emit-time 1"), ("emit-time", 3, "--emit-time 3")]
                    )
                for mode, rep, label in rep_modes:
                    res = run(eng, engine_args(path, mode, rep))
                    if res.exit_code != 2:
                        eng_err = f"{label}: expected exit=2, got exit={res.exit_code}"
                        break
                    if res.stdout:
                        eng_err = f"{label}: expected empty stdout on N>0 error, got {len(res.stdout)}B"
                        break
                    if b"emit_ns" in res.stderr:
                        eng_err = f"{label}: unexpected emit_ns on semantic error: {res.stderr!r}"
                        break
                    try:
                        diags = parse_emit_diagnostics(res.stderr, src_bytes)
                    except ValueError as exc:
                        eng_err = f"{label}: {exc}"
                        break
                    if diags != want_diags:
                        eng_err = f"{label}: diag mismatch got={diags!r} want={want_diags!r}"
                        break

            if eng_err is None:
                rec["engines"][eng.name] = "ok"
            else:
                file_ok = False
                ok = False
                rec["engines"][eng.name] = eng_err
                note_suffix = f" [KNOWN: {known_note}]" if known_note else ""
                print(f"[FAIL] {rel} [{eng.name}]: {eng_err}{note_suffix}")

        if file_ok:
            print(f"[ OK ] {rel} ({category}/{tier}, js={len(want_js)}B, {len(want_diags)} diags)")
        rec["ok"] = file_ok
        error_details.append(rec)

    invalid_details: list[dict[str, Any]] = []
    for path in invalid_files:
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        file_ok = True
        rec = {"file": str(rel), "engines": {}}
        for eng in engines:
            eng_err = None
            modes = [("oneshot", 0, "oneshot"), ("emit", 0, "--emit 0"), ("emit", 3, "--emit 3")]
            if emit_time:
                modes.append(("emit-time", 3, "--emit-time 3"))
            for mode, rep, mode_label in modes:
                res = run(eng, engine_args(path, mode, rep))
                eng_err = bp.check_controlled_rejection(res, mode_label)
                if eng_err is not None:
                    break
                if b"emit_ns" in res.stderr:
                    eng_err = f"{mode_label}: unexpected emit_ns on syntax error"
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

    # CLI contract checks & unsupported compiler-subset snippets.
    cli_details: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="tsrt-emit-cli-") as tmp_s:
        tmp = Path(tmp_s)
        tiny = tmp / "tiny.ts"
        tiny.write_bytes(b"const x: number = 1;\n")
        not_ts = tmp / "tiny.js"
        not_ts.write_bytes(b"const x = 1;\n")
        missing = tmp / "does_not_exist.ts"
        for eng in engines:
            cases: list[tuple[str, list[str]]] = [
                ("missing_oneshot", [str(missing)]),
                ("missing_emit", ["--emit", str(missing), "1"]),
                ("bad_repeats_alpha", ["--emit", str(tiny), "abc"]),
                ("bad_repeats_neg", ["--emit", str(tiny), "-1"]),
                ("missing_repeats", ["--emit", str(tiny)]),
                ("emit_time_zero", ["--emit-time", str(tiny), "0"]),
                ("bad_flag", ["--not-a-flag", str(tiny), "1"]),
                ("non_ts_oneshot", [str(not_ts)]),
            ]
            if emit_time:
                cases.append(("missing_emit_time", ["--emit-time", str(missing), "1"]))
            eng_ok = True
            eng_errs: list[str] = []
            for label, cmd_args in cases:
                res = run(eng, cmd_args)
                err_s = _check_cli_error_case(res, label)
                if err_s is not None:
                    eng_ok = False
                    ok = False
                    eng_errs.append(err_s)
                    print(f"[FAIL] cli [{eng.name}] {err_s}")
            if eng_ok:
                print(f"[ OK ] cli contract [{eng.name}] ({len(cases)} cases)")
            cli_details.append({"engine": eng.name, "ok": eng_ok, "errors": eng_errs})

        for idx, snippet in enumerate(UNSUPPORTED_SUBSET_SNIPPETS):
            p = tmp / f"unsupported_{idx}.ts"
            p.write_text("const ok = 0;\n" + snippet + "\n", encoding="ascii")
            is_syntax_err = "return 1;" in snippet and "}" not in snippet
            targets = engines if is_syntax_err else [e for e in engines if e.name != "tsrs"]
            if not targets:
                continue
            snip_ok = True
            for eng in targets:
                modes = [("oneshot", 0, "oneshot"), ("emit", 0, "--emit 0"), ("emit", 1, "--emit 1")]
                if emit_time:
                    modes.append(("emit-time", 1, "--emit-time 1"))
                for mode, rep, mode_label in modes:
                    res = run(eng, engine_args(p, mode, rep))
                    err_s = bp.check_controlled_rejection(res, f"unsupported:{snippet} ({mode_label})")
                    if err_s is None and b"emit_ns" in res.stderr:
                        err_s = f"unsupported:{snippet} ({mode_label}): unexpected emit_ns"
                    if err_s is not None:
                        snip_ok = False
                        ok = False
                        print(f"[FAIL] unsupported [{eng.name}] {err_s}")
                        break
            if snip_ok:
                print(f"[ OK ] unsupported rejected: {snippet!r}")
            cli_details.append({"unsupported": snippet, "ok": snip_ok})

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
        "ok": ok,
        "valid": valid_details,
        "errors": error_details,
        "invalid": invalid_details,
        "cli": cli_details,
    }


def summarize_wall_emit(trials: list[dict[str, Any]]) -> dict[str, Any]:
    walls_ms = [t["wall_ms"] for t in trials]
    cpu_ms = [t["cpu_ms"] for t in trials]
    user_ms = [t["user_ms"] for t in trials]
    sys_ms = [t["sys_ms"] for t in trials]
    in_mib_s = [t["in_mib_s"] for t in trials]
    out_mib_s = [t["out_mib_s"] for t in trials]
    ns_per_in_b = [t["ns_per_in_b"] for t in trials]
    ns_per_out_b = [t["ns_per_out_b"] for t in trials]
    rss_kib = [t["maxrss_kib"] for t in trials]
    return {
        "trials": len(trials),
        "median_wall_ms": statistics.median(walls_ms),
        "iqr_wall_ms": sb.iqr(walls_ms),
        "min_wall_ms": min(walls_ms),
        "max_wall_ms": max(walls_ms),
        "median_cpu_ms": statistics.median(cpu_ms),
        "iqr_cpu_ms": sb.iqr(cpu_ms),
        "median_user_ms": statistics.median(user_ms),
        "median_sys_ms": statistics.median(sys_ms),
        "median_in_mib_s": statistics.median(in_mib_s),
        "iqr_in_mib_s": sb.iqr(in_mib_s),
        "median_out_mib_s": statistics.median(out_mib_s),
        "iqr_out_mib_s": sb.iqr(out_mib_s),
        "median_ns_per_in_b": statistics.median(ns_per_in_b),
        "iqr_ns_per_in_b": sb.iqr(ns_per_in_b),
        "median_ns_per_out_b": statistics.median(ns_per_out_b),
        "iqr_ns_per_out_b": sb.iqr(ns_per_out_b),
        "median_rss_kib": statistics.median(rss_kib),
        "iqr_rss_kib": sb.iqr(rss_kib),
        "max_rss_kib": max(rss_kib),
    }


def summarize_emit_time(trials: list[dict[str, Any]]) -> dict[str, Any]:
    emit_ms = [t["emit_ms"] for t in trials]
    in_mib_s = [t["emit_in_mib_s"] for t in trials]
    out_mib_s = [t["emit_out_mib_s"] for t in trials]
    ns_per_in_b = [t["emit_ns_per_in_b"] for t in trials]
    ns_per_out_b = [t["emit_ns_per_out_b"] for t in trials]
    return {
        "trials": len(trials),
        "median_emit_ms": statistics.median(emit_ms),
        "iqr_emit_ms": sb.iqr(emit_ms),
        "min_emit_ms": min(emit_ms),
        "max_emit_ms": max(emit_ms),
        "median_emit_in_mib_s": statistics.median(in_mib_s),
        "iqr_emit_in_mib_s": sb.iqr(in_mib_s),
        "median_emit_out_mib_s": statistics.median(out_mib_s),
        "iqr_emit_out_mib_s": sb.iqr(out_mib_s),
        "median_emit_ns_per_in_b": statistics.median(ns_per_in_b),
        "iqr_emit_ns_per_in_b": sb.iqr(ns_per_in_b),
        "median_emit_ns_per_out_b": statistics.median(ns_per_out_b),
        "iqr_emit_ns_per_out_b": sb.iqr(ns_per_out_b),
    }


def run_benchmark_wall_oneshot(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    ref_engine: sb.Engine,
    workloads: list[tuple[str, Path, int, str]],
    args: argparse.Namespace,
) -> tuple[bool, list[dict[str, Any]]]:
    """Measurement (1): uninstrumented end-to-end single-source `EXE FILE.ts`.

    Includes startup, file reading, parse, bind, check, transform, print, and
    stdout write. Emitted JS bytes are validated byte-for-byte against pinned
    tsc 7.1.2 AFTER every warmup and timed trial (outside timing).
    """
    ok_tsc, err = bc.ensure_tsc_available()
    if not ok_tsc:
        raise SystemExit(f"error: {err}")

    print(
        f"\n=== Emitter Benchmark [uninstrumented one-shot: EXE FILE.ts] "
        f"(warmups={args.warmups}, trials={args.trials}, rss={launcher.rss_source}) ==="
    )
    all_ok = True
    report: list[dict[str, Any]] = []

    for wname, wpath, wsize, wsha in workloads:
        rc, want_js, want_diags, tsc_err = run_tsc_emit_isolated(wpath)
        if rc != 0 or tsc_err or want_diags:
            print(f"[FAIL] workload {wname} [tsc]: rc={rc} diags={want_diags!r} stderr={tsc_err!r}")
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue
        js_size = len(want_js)
        w_ok = True

        # Warmups in rotated order; validate every output byte-for-byte vs tsc outside timing.
        for w in range(args.warmups):
            order = engines[w % len(engines) :] + engines[: w % len(engines)]
            for eng in order:
                res = launcher.run(eng.path, engine_args(wpath, "oneshot"))
                if res.exit_code != 0 or res.stderr or res.stdout != want_js:
                    detail = (
                        f"exit={res.exit_code} stderr={res.stderr!r}"
                        if res.exit_code != 0 or res.stderr
                        else first_byte_diff(want_js, res.stdout)
                    )
                    print(f"[FAIL] workload {wname} warmup {w} [{eng.name}]: {detail}")
                    w_ok = False
                    break
            if not w_ok:
                break
        if not w_ok:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        # Timed trials in rotated order; validate every trial byte-for-byte vs tsc outside timing.
        by_engine: dict[str, list[dict[str, Any]]] = {e.name: [] for e in engines}
        for t in range(args.trials):
            shift = t % len(engines)
            order = engines[shift:] + engines[:shift]
            for eng in order:
                res = launcher.run(eng.path, engine_args(wpath, "oneshot"))
                if res.exit_code != 0 or res.stderr or res.stdout != want_js:
                    detail = (
                        f"exit={res.exit_code} stderr={res.stderr!r}"
                        if res.exit_code != 0 or res.stderr
                        else first_byte_diff(want_js, res.stdout)
                    )
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: {detail}")
                    w_ok = False
                    break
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
                        "in_mib_s": (wsize / sb.MIB) / wall_s if wall_s > 0 else 0.0,
                        "out_mib_s": (js_size / sb.MIB) / wall_s if wall_s > 0 else 0.0,
                        "ns_per_in_b": res.wall_ns / wsize if wsize > 0 else 0.0,
                        "ns_per_out_b": res.wall_ns / js_size if js_size > 0 else 0.0,
                        "maxrss_kib": res.maxrss_kib,
                    }
                )
            if not w_ok:
                break
        if not w_ok:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        summaries = {name: summarize_wall_emit(trials) for name, trials in by_engine.items()}
        ref_wall = summaries[ref_engine.name]["median_wall_ms"]
        print(
            f"\n-- {wname}: in={wsize / sb.MIB:.2f} MiB ({wsize:,} B), "
            f"out_js={js_size / sb.MIB:.2f} MiB ({js_size:,} B), "
            f"js_sha256={hashlib.sha256(want_js).hexdigest()[:12]}, validated=tsc_exact"
        )
        header = (
            f"  {'engine':<10} {'in MiB/s':>9} {'out MiB/s':>10} {'wall ms':>9} {'IQR':>7} "
            f"{'cpu ms':>9} {'RSS MiB':>9} {'ns/inB':>8} {'vs ref':>8}"
        )
        print(header)
        print("  " + "-" * (len(header) - 2))
        for eng in engines:
            s = summaries[eng.name]
            speedup = (ref_wall / s["median_wall_ms"]) if s["median_wall_ms"] > 0 else 0.0
            print(
                f"  {eng.name:<10} {s['median_in_mib_s']:>9.1f} {s['median_out_mib_s']:>10.1f} "
                f"{s['median_wall_ms']:>9.2f} {s['iqr_wall_ms']:>7.2f} "
                f"{s['median_cpu_ms']:>9.2f} {s['median_rss_kib'] / 1024:>9.2f} "
                f"{s['median_ns_per_in_b']:>8.2f} {speedup:>7.2f}x"
            )

        report.append(
            {
                "name": wname,
                "ok": True,
                "mode": "wall_oneshot",
                "path": str(wpath),
                "bytes": wsize,
                "js_bytes": js_size,
                "sha256": wsha,
                "js_sha256": hashlib.sha256(want_js).hexdigest(),
                "summaries": summaries,
                "trials": by_engine,
            }
        )

    return all_ok, report


def run_benchmark_phase(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    ref_engine: sb.Engine,
    workloads: list[tuple[str, Path, int, str]],
    args: argparse.Namespace,
    *,
    emit_time: bool,
) -> tuple[bool, list[dict[str, Any]]]:
    """Measurement (2): `--emit-time` (or optional uninstrumented `--emit`) repeats."""
    ok_tsc, err = bc.ensure_tsc_available()
    if not ok_tsc:
        raise SystemExit(f"error: {err}")

    mode = "emit-time" if emit_time else "emit"
    label = (
        "emit-time (transform+print monotonic ns)"
        if emit_time
        else "emit-repeats (uninstrumented parse+bind+check+emit+checksum)"
    )
    print(
        f"\n=== Emitter Benchmark [{label}] "
        f"(warmups={args.warmups}, trials={args.trials}, target={args.target_mib:.1f} MiB/run, "
        f"rss={launcher.rss_source}) ==="
    )
    all_ok = True
    report: list[dict[str, Any]] = []

    for wname, wpath, wsize, wsha in workloads:
        repeats = (
            args.repeats
            if args.repeats is not None
            else max(1, min(args.max_repeats, round((args.target_mib * sb.MIB) / wsize)))
        )
        rc, want_js, want_diags, tsc_err = run_tsc_emit_isolated(wpath)
        if rc != 0 or tsc_err or want_diags:
            print(f"[FAIL] workload {wname} [tsc]: rc={rc} diags={want_diags!r} stderr={tsc_err!r}")
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        js_size = len(want_js)
        total_in_bytes = wsize * repeats
        exp_r1 = compute_js_checksum(want_js, 1)
        exp_r3 = compute_js_checksum(want_js, 3)
        exp_rep = compute_js_checksum(want_js, repeats)
        w_ok = True

        # Pre-timing exact byte validation via oneshot + independent checksum validation at N=1, 3, repeats.
        for eng in engines:
            oneshot = launcher.run(eng.path, engine_args(wpath, "oneshot"))
            if oneshot.exit_code != 0 or oneshot.stderr or oneshot.stdout != want_js:
                detail = (
                    f"exit={oneshot.exit_code} stderr={oneshot.stderr!r}"
                    if oneshot.exit_code != 0 or oneshot.stderr
                    else first_byte_diff(want_js, oneshot.stdout)
                )
                print(f"[FAIL] workload {wname} pre-check oneshot [{eng.name}]: {detail}")
                w_ok = False
                break
            for rep, exp in ((1, exp_r1), (3, exp_r3), (repeats, exp_rep)):
                res = launcher.run(eng.path, engine_args(wpath, mode, rep))
                if emit_time:
                    _ns, err_s = _check_emit_time_summary(res, exp, f"pre-check r={rep}")
                    if err_s is not None:
                        print(f"[FAIL] workload {wname} [{eng.name}] {err_s}")
                        w_ok = False
                        break
                else:
                    if res.exit_code != 0 or res.stderr:
                        print(
                            f"[FAIL] workload {wname} pre-check r={rep} [{eng.name}]: "
                            f"exit={res.exit_code} stderr={res.stderr!r}"
                        )
                        w_ok = False
                        break
                    try:
                        got = bb.parse_summary_strict(res.stdout)
                    except ValueError as exc:
                        print(f"[FAIL] workload {wname} pre-check r={rep} [{eng.name}]: {exc}")
                        w_ok = False
                        break
                    if got != exp:
                        print(
                            f"[FAIL] workload {wname} pre-check r={rep} [{eng.name}]: "
                            f"expected={exp} got={got}"
                        )
                        w_ok = False
                        break
            if not w_ok:
                break
        if not w_ok:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        # Warmups in rotated order.
        for w in range(args.warmups):
            order = engines[w % len(engines) :] + engines[: w % len(engines)]
            for eng in order:
                res = launcher.run(eng.path, engine_args(wpath, mode, repeats))
                if emit_time:
                    _ns, err_s = _check_emit_time_summary(res, exp_rep, f"warmup {w}")
                    if err_s is not None:
                        print(f"[FAIL] workload {wname} [{eng.name}] {err_s}")
                        w_ok = False
                        break
                else:
                    if res.exit_code != 0 or res.stderr:
                        print(f"[FAIL] workload {wname} warmup {w} [{eng.name}]: exit={res.exit_code} stderr={res.stderr!r}")
                        w_ok = False
                        break
                    try:
                        got = bb.parse_summary_strict(res.stdout)
                    except ValueError as exc:
                        print(f"[FAIL] workload {wname} warmup {w} [{eng.name}]: {exc}")
                        w_ok = False
                        break
                    if got != exp_rep:
                        print(f"[FAIL] workload {wname} warmup {w} [{eng.name}]: checksum mismatch expected={exp_rep} got={got}")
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
                res = launcher.run(eng.path, engine_args(wpath, mode, repeats))
                if emit_time:
                    emit_ns, err_s = _check_emit_time_summary(res, exp_rep, f"trial {t}")
                    if err_s is not None:
                        print(f"[FAIL] workload {wname} [{eng.name}] {err_s}")
                        w_ok = False
                        break
                    assert emit_ns is not None
                    emit_s = emit_ns / 1e9
                    by_engine[eng.name].append(
                        {
                            "trial": t,
                            "order_pos": order.index(eng),
                            "emit_ns": emit_ns,
                            "emit_ms": emit_ns / 1e6,
                            "emit_in_mib_s": (total_in_bytes / sb.MIB) / emit_s,
                            "emit_out_mib_s": (exp_rep[0] / sb.MIB) / emit_s,
                            "emit_ns_per_in_b": emit_ns / total_in_bytes,
                            "emit_ns_per_out_b": emit_ns / exp_rep[0],
                        }
                    )
                else:
                    if res.exit_code != 0 or res.stderr:
                        print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: exit={res.exit_code}")
                        w_ok = False
                        break
                    try:
                        got = bb.parse_summary_strict(res.stdout)
                    except ValueError as exc:
                        print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: {exc}")
                        w_ok = False
                        break
                    if got != exp_rep:
                        print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: checksum mismatch")
                        w_ok = False
                        break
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
                            "in_mib_s": (total_in_bytes / sb.MIB) / wall_s if wall_s > 0 else 0.0,
                            "out_mib_s": (exp_rep[0] / sb.MIB) / wall_s if wall_s > 0 else 0.0,
                            "ns_per_in_b": res.wall_ns / total_in_bytes if total_in_bytes > 0 else 0.0,
                            "ns_per_out_b": res.wall_ns / exp_rep[0] if exp_rep[0] > 0 else 0.0,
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
            f"\n-- {wname}: file={wsize / sb.MIB:.2f} MiB ({wsize:,} B), js={js_size:,} B, "
            f"repeats={repeats}, total_in={total_in_bytes / sb.MIB:.2f} MiB, "
            f"total_js={exp_rep[0]:,} B, checksum={exp_rep[1]}"
        )
        if emit_time:
            summaries = {name: summarize_emit_time(trials) for name, trials in by_engine.items()}
            ref_ms = summaries[ref_engine.name]["median_emit_ms"]
            header = (
                f"  {'engine':<10} {'emit ms':>9} {'IQR':>7} {'in MiB/s':>9} {'IQR':>7} "
                f"{'out MiB/s':>10} {'ns/inB':>8} {'ns/outB':>8} {'vs ref':>8}"
            )
            print(header)
            print("  " + "-" * (len(header) - 2))
            for eng in engines:
                s = summaries[eng.name]
                speedup = (ref_ms / s["median_emit_ms"]) if s["median_emit_ms"] > 0 else 0.0
                print(
                    f"  {eng.name:<10} {s['median_emit_ms']:>9.3f} {s['iqr_emit_ms']:>7.3f} "
                    f"{s['median_emit_in_mib_s']:>9.1f} {s['iqr_emit_in_mib_s']:>7.1f} "
                    f"{s['median_emit_out_mib_s']:>10.1f} {s['median_emit_ns_per_in_b']:>8.2f} "
                    f"{s['median_emit_ns_per_out_b']:>8.2f} {speedup:>7.2f}x"
                )
        else:
            summaries = {name: summarize_wall_emit(trials) for name, trials in by_engine.items()}
            ref_ms = summaries[ref_engine.name]["median_wall_ms"]
            header = (
                f"  {'engine':<10} {'in MiB/s':>9} {'out MiB/s':>10} {'wall ms':>9} {'IQR':>7} "
                f"{'cpu ms':>9} {'RSS MiB':>9} {'vs ref':>8}"
            )
            print(header)
            print("  " + "-" * (len(header) - 2))
            for eng in engines:
                s = summaries[eng.name]
                speedup = (ref_ms / s["median_wall_ms"]) if s["median_wall_ms"] > 0 else 0.0
                print(
                    f"  {eng.name:<10} {s['median_in_mib_s']:>9.1f} {s['median_out_mib_s']:>10.1f} "
                    f"{s['median_wall_ms']:>9.2f} {s['iqr_wall_ms']:>7.2f} "
                    f"{s['median_cpu_ms']:>9.2f} {s['median_rss_kib'] / 1024:>9.2f} {speedup:>7.2f}x"
                )

        report.append(
            {
                "name": wname,
                "ok": True,
                "mode": "emit_time" if emit_time else "emit_repeats",
                "path": str(wpath),
                "bytes": wsize,
                "js_bytes": js_size,
                "sha256": wsha,
                "repeats": repeats,
                "total_in_bytes": total_in_bytes,
                "total_js_bytes": exp_rep[0],
                "checksum": exp_rep[1],
                "summaries": summaries,
                "trials": by_engine,
            }
        )

    return all_ok, report


def run_self_test() -> int:
    """Pure Python unit self-test for flags, checksums, validators, manifest, and workloads."""
    # 1. Exact tsc flags match tests/differential.py.
    expected_flags = (
        "--ignoreConfig", "--strict", "--target", "es2026", "--module", "esnext",
        "--moduleDetection", "legacy", "--newLine", "lf", "--pretty", "false",
        "--skipLibCheck", "--types", "",
    )
    assert TSC_EMIT_FLAGS == expected_flags, f"flag mismatch: {TSC_EMIT_FLAGS!r}"

    # 2. Fast modular JS byte checksum matches naive wrapping u64 loop.
    sample = b'"use strict";\nlet x = 1;\n// c\n'

    def naive(data: bytes, reps: int) -> tuple[int, int]:
        c = 0
        for _ in range(reps):
            for b in data:
                c = (c * 31 + b) & sb.MASK64
        return len(data) * reps, c

    for rep in (0, 1, 3, 17):
        assert compute_js_checksum(sample, rep) == naive(sample, rep)
    assert compute_js_checksum(b"", 5) == (0, 0)

    # 3. --emit-time stderr parser.
    assert parse_emit_ns(b"emit_ns 12345\n", 20000) == 12345
    for bad_et, wall in (
        (b"", 20000),
        (b"emit_ns 0\n", 20000),
        (b"emit_ns 01\n", 20000),
        (b"emit_ns 123", 20000),
        (b"emit_ns 123\r\n", 20000),
        (b"emit_ns 123\nextra\n", 20000),
        (b"emit_ns 20000\n", 20000),
        (b"emit_ns 25000\n", 20000),
        (b"check_ns 1234\n", 20000),
        (f"emit_ns {bb.U64_MAX + 1}\n".encode(), bb.U64_MAX + 100),
    ):
        try:
            parse_emit_ns(bad_et, wall)
            raise AssertionError(f"expected parse_emit_ns to reject {bad_et!r}")
        except ValueError:
            pass

    # 4. Emit diagnostics parser ('line:column TS<code>', sorted, deduped, CRLF bounds).
    src = b"let /* c */ x = 1;\r\n// line\r\nlet   x = 2;\r\n"
    assert parse_emit_diagnostics(b"1:13 TS2451\n3:7 TS2451\n", src) == [
        "1:13 TS2451",
        "3:7 TS2451",
    ]
    for bad_d in (
        b"",
        b"1:13 TS2451",
        b"1:13 TS2451\r\n",
        b"TS2451 1 13\n",
        b"0:1 TS2451\n",
        b"1:0 TS2451\n",
        b"1:13 TS2451\n1:13 TS2451\n",
        b"3:7 TS2451\n1:13 TS2451\n",
        b"99:1 TS2451\n",
        b"1:99 TS2451\n",
        b"panicked 1:1 TS2451\n",
    ):
        try:
            parse_emit_diagnostics(bad_d, src)
            raise AssertionError(f"expected parse_emit_diagnostics to reject {bad_d!r}")
        except ValueError:
            pass

    # 5. Raw byte diff helper.
    assert first_byte_diff(b"abc\n", b"abc\n") == "identical"
    assert "byte 1 (line 1, col 2" in first_byte_diff(b"abc\n", b"axc\n")
    assert "byte 5 (line 2, col 2" in first_byte_diff(b"abc\ndef\n", b"abc\ndxf\n")

    # 6. Manifest files exist and known deleted-comment fixture matches exact bytes.
    manifest = load_manifest()
    for fname in sorted(manifest.get("valid", {})):
        assert (VALID_CORPUS_DIR / fname).is_file(), f"missing valid fixture {fname}"
    for fname in sorted(manifest.get("errors", {})):
        assert (ERRORS_CORPUS_DIR / fname).is_file(), f"missing error fixture {fname}"
    deleted_case = (ERRORS_CORPUS_DIR / "deleted_comment_redecl.errors.ts").read_bytes()
    assert deleted_case == b"let /* c */ x = 1;\n// line\nlet   x = 2;\n", deleted_case

    # 7. Workload generators deterministic, ASCII, LF-only, expected sizes.
    for name in ALL_WORKLOADS:
        w1 = generate_workload_bytes(name)
        w2 = generate_workload_bytes(name)
        min_bytes = 1024 * 1024 if name == "heldout_large" else 256 * 1024
        assert w1 == w2 and len(w1) >= min_bytes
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
        f"workload generators, tsc flags, byte checksums, --emit-time parser, diagnostic parser, manifest)"
    )
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Differential emitter/printer harness and benchmark runner for TsRT/TSRS."
    )
    p.add_argument("--tsrs", help="TSRS reference emitter executable (default: build/tsrs-emit)")
    p.add_argument("--rattle", help="Native Rattle executable (default: build/rts-o3)")
    p.add_argument("--host", help="Host rustc -O executable (default: build/rts-host)")
    p.add_argument(
        "--tsrs-only",
        action="store_true",
        help="Explicitly run only the TSRS reference (required when not comparing >= 2 engines)",
    )
    p.add_argument(
        "--engine",
        action="append",
        default=[],
        help="Additional emitter executable as NAME=PATH (repeatable)",
    )
    p.add_argument("--reference", help="Reference engine name (default: tsrs if present, else first)")
    p.add_argument("--self-test", action="store_true", help="Run pure Python unit self-tests and exit")
    p.add_argument("--diff-only", action="store_true", help="Run emitter differential checks only")
    p.add_argument(
        "--bench-only",
        action="store_true",
        help="Skip corpus diff checks (workloads still validated byte-for-byte vs tsc)",
    )
    p.add_argument(
        "--mode",
        choices=("wall", "emit-time", "emit-repeats", "both"),
        default="wall",
        help=(
            "Benchmark mode: 'wall' (uninstrumented one-shot EXE FILE.ts), "
            "'emit-time' (phase EXE --emit-time FILE.ts REPEATS), "
            "'emit-repeats' (uninstrumented EXE --emit FILE.ts REPEATS), or "
            "'both' (wall then emit-time). Default: wall"
        ),
    )
    p.add_argument(
        "--emit-time",
        action="store_true",
        help="Enable --emit-time smoke checks in --diff-only (and implies emit-time phase when benchmarking if --mode is wall)",
    )
    p.add_argument(
        "--tsc-only",
        action="store_true",
        help="Smoke-test corpus, fixtures, and generated workloads with pinned tsc 7.1.2 only (no engine binaries needed)",
    )
    p.add_argument(
        "--conformance-lib",
        action="store_true",
        help="Use the TSRS iterator library profile for differential checks only",
    )
    p.add_argument("--skip-fixtures", action="store_true", help="Skip tests/fixtures/*.ts in diff check")
    p.add_argument("--skip-es2026", action="store_true", help="Skip ES2026 Error.isError fixtures")
    p.add_argument("--skip-extended", action="store_true", help="Skip tier='extended' corpus fixtures")
    p.add_argument("--skip-invalid", action="store_true", help="Skip bench/parser-corpus/invalid/*.ts")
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
        default=4.0,
        help="Target total input MiB per repeated phase trial (default: 4.0)",
    )
    p.add_argument("--repeats", type=int, help="Override repeat count for repeated phase modes (positive int)")
    p.add_argument("--max-repeats", type=int, default=2048, help="Cap for auto-computed repeats (default: 2048)")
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
    if args.target_mib <= 0:
        raise SystemExit("error: --target-mib must be > 0")

    suite_workloads, default_workload_dir = {
        "legacy": (ALL_WORKLOADS, DEFAULT_WORKLOAD_DIR),
        "structural": (sw.STRUCTURAL_WORKLOADS, DEFAULT_STRUCTURAL_WORKLOAD_DIR),
        "combined": (cw.COMBINED_WORKLOADS, DEFAULT_COMBINED_WORKLOAD_DIR),
        "members": (mw.MEMBERS_WORKLOADS, DEFAULT_MEMBERS_WORKLOAD_DIR),
    }[args.suite]
    gate_workloads = args.suite in ("combined", "members")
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
        "mode": args.mode,
        "flags": {
            "emit_time": bool(args.emit_time),
            "skip_fixtures": bool(args.skip_fixtures),
            "skip_es2026": bool(args.skip_es2026),
            "skip_extended": bool(args.skip_extended),
            "skip_invalid": bool(args.skip_invalid),
        },
        "env": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_model": sb.cpu_model(),
            "repo_head": sb.git_rev(sb.REPO_ROOT),
            "tsrs_head": sb.git_rev(sb.REPO_ROOT / ".tools" / "tsrs"),
            "parent_rss_kib_at_start": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        },
    }

    valid_entries = collect_valid_entries(args, manifest)
    error_entries = collect_error_entries(args, manifest)
    workloads: list[tuple[str, Path, int, str]] = []
    if args.tsc_only or not args.diff_only or gate_workloads:
        wl_dir = (
            Path(args.workload_dir).expanduser()
            if args.workload_dir is not None
            else default_workload_dir
        )
        workloads = ensure_workloads(wl_dir, workload_names, suite=args.suite)

    if args.tsc_only:
        tsc_ok, tsc_details = verify_with_tsc(valid_entries, error_entries, workloads)
        overall_ok = overall_ok and tsc_ok
        json_data["tsc_verification"] = {"ok": tsc_ok, "files": tsc_details}
        json_data["workloads"] = [
            {"name": n, "path": str(p), "bytes": s, "sha256": h} for n, p, s, h in workloads
        ]
        json_data["ok"] = overall_ok
        if args.json_path:
            out_path = Path(args.json_path).expanduser()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(json_data, indent=2) + "\n", encoding="utf-8")
            print(f"\nWrote JSON report to {out_path}")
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

    bench_mode = args.mode
    if bench_mode == "wall" and args.emit_time and not args.diff_only:
        bench_mode = "emit-time"
    emit_time_smoke = bool(args.emit_time or bench_mode in ("emit-time", "both"))

    with tempfile.TemporaryDirectory(prefix="tsrt-emit-bench-") as tmp_s:
        launcher = sb.Launcher(use_shim=not args.no_shim, temp_dir=Path(tmp_s))
        json_data["env"]["rss_source"] = launcher.rss_source
        if launcher.rss_source != "c_wait4_shim":
            print(
                "[note] using Python posix_spawn+wait4 fallback; peak RSS may be floored "
                "by parent Python RSS"
            )

        if not args.bench_only:
            if gate_workloads:
                for name, path, _, _ in workloads:
                    valid_entries.append((path, "workload", args.suite))
                    source = path.read_bytes()
                    if args.suite == "members":
                        mutated, line, col = mw.mutate_tail(name, source)
                    else:
                        mutated, line = cw.mutate_tail(source)
                        col = 7
                    tail = Path(tmp_s) / f"tail_{name}.ts"
                    tail.write_bytes(mutated)
                    error_entries.append((tail, "workload_error", args.suite, [f"{line}:{col} TS2322"], None))
            invalid_files = (
                []
                if args.skip_invalid or not bp.INVALID_CORPUS_DIR.is_dir()
                else sorted(bp.INVALID_CORPUS_DIR.glob("*.ts"))
            )
            diff_ok, diff_report = run_differential(
                launcher,
                engines,
                valid_entries,
                error_entries,
                invalid_files,
                emit_time=emit_time_smoke,
                conformance_lib=args.conformance_lib,
            )
            overall_ok = overall_ok and diff_ok
            json_data["differential"] = diff_report

        if not args.diff_only and (not gate_workloads or overall_ok):
            if bench_mode in ("wall", "both"):
                w_ok, w_rep = run_benchmark_wall_oneshot(launcher, engines, ref_engine, workloads, args)
                overall_ok = overall_ok and w_ok
                json_data["bench_wall_oneshot"] = w_rep
            if bench_mode in ("emit-time", "both"):
                p_ok, p_rep = run_benchmark_phase(
                    launcher, engines, ref_engine, workloads, args, emit_time=True
                )
                overall_ok = overall_ok and p_ok
                json_data["bench_emit_time"] = p_rep
            if bench_mode == "emit-repeats":
                r_ok, r_rep = run_benchmark_phase(
                    launcher, engines, ref_engine, workloads, args, emit_time=False
                )
                overall_ok = overall_ok and r_ok
                json_data["bench_emit_repeats"] = r_rep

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
