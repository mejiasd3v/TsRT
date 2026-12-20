#!/usr/bin/env python3
"""Differential AST checker and benchmark runner for TsRT/TSRS parsers.

Pure Python stdlib. Reuses bench/bench.py's timing, CPU pinning, summary, and
C wait4(2) RSS shim (bench/rusage_shim.c) without modifying the scanner bench.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import statistics
import sys
import tempfile
from pathlib import Path
from typing import Any

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

import bench as sb  # noqa: E402

PARSER_CORPUS_DIR = BENCH_DIR / "parser-corpus"
INVALID_CORPUS_DIR = PARSER_CORPUS_DIR / "invalid"
DEFAULT_WORKLOAD_DIR = sb.REPO_ROOT / "build" / "bench-parser-workloads"

ALL_WORKLOADS = (
    "statements",
    "expressions",
    "functions_calls",
    "mixed_comments",
    "heldout_large",
)

U64_MOD = 1 << 64


def parse_ast_dump(data: bytes, file_len: int) -> list[tuple[int, int, int, int]]:
    """Parse and structurally validate a preorder `kind pos end depth` AST dump."""
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"AST dump is not valid ASCII: {exc}") from exc
    if not text:
        raise ValueError("AST dump is empty (expected at least SourceFile root)")

    nodes: list[tuple[int, int, int, int]] = []
    prev_depth = -1
    for lineno, line in enumerate(text.splitlines(), 1):
        parts = line.split(" ")
        if len(parts) != 4 or any(not p.isdigit() for p in parts):
            raise ValueError(
                f"AST dump line {lineno}: expected 4 decimal fields 'kind pos end depth', got {line!r}"
            )
        kind, pos, end, depth = (int(p) for p in parts)
        if pos < 0 or end < pos or end > file_len:
            raise ValueError(
                f"AST dump line {lineno}: invalid byte range pos={pos} end={end} (file_len={file_len})"
            )
        if lineno == 1:
            if depth != 0:
                raise ValueError(f"AST dump line 1: root depth must be 0, got {depth}")
        else:
            if depth < 1 or depth > prev_depth + 1:
                raise ValueError(
                    f"AST dump line {lineno}: invalid preorder depth {depth} after {prev_depth}"
                )
        prev_depth = depth
        nodes.append((kind, pos, end, depth))
    return nodes


def compute_ast_checksum(
    nodes: list[tuple[int, int, int, int]], repeats: int = 1
) -> tuple[int, int]:
    """Compute (total_nodes, u64_checksum) across `repeats` passes in O(len(nodes))."""
    mask = sb.MASK64
    single = 0
    for kind, pos, end, depth in nodes:
        single = (single * 31 + kind) & mask
        single = (single * 31 + pos) & mask
        single = (single * 31 + end) & mask
        single = (single * 31 + depth) & mask

    if repeats == 1:
        return len(nodes), single

    mult = pow(31, 4 * len(nodes), U64_MOD)
    checksum = 0
    for _ in range(repeats):
        checksum = (checksum * mult + single) & mask
    return len(nodes) * repeats, checksum


BAD_REJECT_MARKERS = (
    "panicked",
    "thread '",
    "stack backtrace",
    "usage:",
    "cannot read",
    "failed to read",
    "invalid repeats",
)


def check_controlled_rejection(res: sb.RunResult, mode_label: str) -> str | None:
    """Return an error string unless the engine performed a controlled syntax rejection."""
    if res.exit_code == 0:
        return f"{mode_label}: unexpected exit=0 (accepted malformed syntax)"
    if res.exit_code != 1:
        return f"{mode_label}: expected exit=1, got exit={res.exit_code}"
    if res.stdout:
        return f"{mode_label}: expected empty stdout on rejection, got {len(res.stdout)} bytes"
    diag = res.stderr.decode("utf-8", errors="replace").strip()
    if not diag:
        return f"{mode_label}: expected non-empty stderr diagnostic on rejection"
    diag_low = diag.lower()
    for marker in BAD_REJECT_MARKERS:
        if marker in diag_low:
            return f"{mode_label}: non-syntax failure ({marker!r}) in stderr: {diag!r}"
    return None


def first_dump_diff(ref_bytes: bytes, got_bytes: bytes, src_bytes: bytes) -> str:
    ref_lines = ref_bytes.decode("utf-8", errors="replace").splitlines()
    got_lines = got_bytes.decode("utf-8", errors="replace").splitlines()
    limit = min(len(ref_lines), len(got_lines))
    for idx in range(limit):
        if ref_lines[idx] != got_lines[idx]:
            snippet = ""
            parts = ref_lines[idx].split(" ")
            if len(parts) == 4 and all(p.isdigit() for p in parts):
                s, e = int(parts[1]), int(parts[2])
                if 0 <= s <= e <= len(src_bytes) and e - s <= 80:
                    snippet = f" src={src_bytes[s:e]!r}"
            return f"line {idx + 1}: ref={ref_lines[idx]!r} got={got_lines[idx]!r}{snippet}"
    return f"line count differs: ref={len(ref_lines)} got={len(got_lines)}"


def generate_workload_bytes(profile: str) -> bytes:
    """Deterministically generate valid TypeScript workloads in the shared subset.

    Uses only initialized const/let/var, number/string/boolean annotations,
    named functions with single return and typed params, binary arithmetic,
    comparisons, literal concatenation, unary ops, parentheses, calls, and
    comments. Every generated global/function identifier is unique.
    """
    specs: dict[str, int] = {
        "statements": 256 * 1024,
        "expressions": 256 * 1024,
        "functions_calls": 256 * 1024,
        "mixed_comments": 256 * 1024,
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

        if profile == "statements":
            text = (
                f"const st_a_{i}: number = {n1} + {n2} * 3 - {n3} / 2;\n"
                f"let st_b_{i}: number = (st_a_{i} + {n4}) % 97 + -1;\n"
                f"var st_c_{i}: boolean = st_b_{i} >= {n3};\n"
                f"const st_d_{i}: boolean = st_a_{i} !== {n2};\n"
                f"let st_e_{i}: string = \"st_{i}=\" + st_b_{i};\n"
                f"var st_f_{i}: string = st_e_{i} + \"_ok\";\n"
                f"const st_g_{i} = st_c_{i} === !{nb};\n"
                f"const st_h_{i}: boolean = st_g_{i} === st_d_{i};\n"
                f"st_b_{i} + {n4};\n"
            )
        elif profile == "expressions":
            text = (
                f"const ex_n_{i}: number = (({n1} + {n2}) * ({n3} - 4) + {n4} * 2) / (3 + 1);\n"
                f"const ex_m_{i}: number = -(ex_n_{i} + {n2}) * -2 + (({n3} + 5) % 11) - +1;\n"
                f"const ex_p_{i}: boolean = (ex_n_{i} * 2 + 1) >= (ex_m_{i} - {n4} * 3);\n"
                f"const ex_q_{i}: boolean = ((ex_n_{i} - {n1}) < ({n2} + {n3})) === (ex_p_{i} !== {nb});\n"
                f"const ex_s_{i}: string = \"ex_{i}=\" + (ex_n_{i} + ex_m_{i}) + \"_p=\" + ex_p_{i};\n"
                f"(ex_n_{i} + {n3}) * ({n4} + 2) >= (ex_m_{i} + 1);\n"
            )
        elif profile == "functions_calls":
            text = (
                f"const fc_fwd_{i}: number = fc_mix_{i}({n1}, {n2}, {n3});\n"
                f"function fc_id_{i}(x: number): number {{ return x; }}\n"
                f"function fc_add_{i}(a: number, b: number): number {{ return a + b; }}\n"
                f"function fc_mix_{i}(a: number, b: number, c: number): number {{\n"
                f"    return (a + b) * c - a;\n"
                f"}}\n"
                f"function fc_chk_{i}(v: number, lim: number, ok: boolean): boolean {{\n"
                f"    return (v >= lim) === ok;\n"
                f"}}\n"
                f"function fc_fmt_{i}(tag: string, v: number): string {{ return tag + v; }}\n"
                f"const fc_r1_{i}: number = fc_add_{i}(fc_id_{i}(fc_fwd_{i}), fc_mix_{i}({n2}, {n3}, {n4}));\n"
                f"const fc_r2_{i}: boolean = fc_chk_{i}(fc_r1_{i}, {n1}, {b});\n"
                f"const fc_r3_{i}: string = fc_fmt_{i}(\"fc_{i}=\", fc_add_{i}(fc_r1_{i}, fc_id_{i}({n4})));\n"
            )
        elif profile == "mixed_comments":
            text = (
                f"// Module chunk {i}: mixed declarations, functions, and trivia\n"
                f"const mc_lim_{i}: number = ({n1} + {n2}) * 2 /* scale factor */ - {n3};\n"
                f"/* helper computes adjusted score */\n"
                f"function mc_score_{i}(base: number, bonus: number): number {{\n"
                f"    // single return expression\n"
                f"    return (base + /* offset */ bonus) * 3 - {n4}\n"
                f"}}\n"
                f"function mc_ok_{i}(val: number, hi: number): boolean {{ return val >= hi; }}\n"
                f"let mc_val_{i}: number = mc_score_{i}(mc_lim_{i}, {n2}) // ASI\n"
                f"var mc_flag_{i}: boolean = mc_ok_{i}(mc_val_{i}, {n1})\n"
                f"const mc_msg_{i}: string = \"mc_{i}:\" + mc_val_{i} + \"=\" + mc_flag_{i};\n"
            )
        elif profile == "heldout_large":
            h1 = (i * 53 + 29) % 4093 + 1
            h2 = (i * 41 + 17) % 1021 + 1
            h3 = (i * 23 + 11) % 251 + 1
            h4 = (i * 13 + 7) % 61 + 1
            if i % 3 == 0:
                text = (
                    f"// heldout record {i}\n"
                    f"const ho_seed_{i}: number = ho_eval_{i}({h1}, {h2}, {h3});\n"
                    f"function ho_eval_{i}(alpha: number, beta: number, gamma: number): number {{\n"
                    f"    return ((alpha + beta) * gamma - alpha / 2) + (beta % {h4});\n"
                    f"}}\n"
                    f"function ho_pass_{i}(score: number, floor: number): boolean {{\n"
                    f"    return (score >= floor) !== false;\n"
                    f"}}\n"
                    f"let ho_res_{i}: boolean = ho_pass_{i}(ho_seed_{i}, {h2});\n"
                    f"var ho_lbl_{i}: string = \"ho_\" + ho_seed_{i} + \"_\" + ho_res_{i};\n"
                )
            elif i % 3 == 1:
                text = (
                    f"/* heldout expr group {i} */\n"
                    f"const ho_x_{i}: number = ({h1} - {h2}) * ({h3} + 3) + -({h4} + 1);\n"
                    f"let ho_y_{i}: number = ho_x_{i} / 2 + ({h2} * {h4} - {h3});\n"
                    f"var ho_z_{i}: boolean = !(ho_y_{i} <= {h1}) === (ho_x_{i} >= {h3});\n"
                    f"const ho_t_{i}: string = \"g{i}=\" + ho_y_{i} + \"!\" + ho_z_{i};\n"
                    f"ho_x_{i} + ho_y_{i};\n"
                )
            else:
                text = (
                    f"function ho_wrap_{i}(p: number): number {{ return p * 2 + 1; }}\n"
                    f"function ho_join_{i}(k: string, v: number, ok: boolean): string {{\n"
                    f"    return k + v + \"=\" + ok\n"
                    f"}}\n"
                    f"const ho_w_{i}: number = ho_wrap_{i}(ho_wrap_{i}({h3}) + {h4})\n"
                    f"const ho_b_{i}: boolean = (ho_w_{i} > {h2}) === ((ho_w_{i} % 2) === 0)\n"
                    f"const ho_j_{i}: string = ho_join_{i}(\"w{i}:\", ho_w_{i}, ho_b_{i});\n"
                )
        else:
            raise ValueError(f"unknown profile: {profile}")

        raw = text.encode("ascii")
        chunks.append(raw)
        total += len(raw)
        i += 1

    return b"".join(chunks)


def ensure_workloads(workload_dir: Path, names: list[str]) -> list[tuple[str, Path, int, str]]:
    workload_dir.mkdir(parents=True, exist_ok=True)
    result: list[tuple[str, Path, int, str]] = []
    for name in names:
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
        tsrs_path = Path(args.tsrs).expanduser() if args.tsrs else sb.REPO_ROOT / "build" / "tsrs-parse"
        if not tsrs_path.is_file() or not os.access(tsrs_path, os.X_OK):
            raise SystemExit(f"error: engine 'tsrs' not executable: {tsrs_path}")
        resolved = tsrs_path.resolve()
        return [sb.Engine(name="tsrs", path=resolved, sha256=sb.sha256_file(resolved))]

    defaults = [
        ("tsrs", args.tsrs, sb.REPO_ROOT / "build" / "tsrs-parse"),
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
            "error: missing/non-executable parser engine(s): "
            + ", ".join(missing)
            + " (pass --tsrs-only for a TSRS-only baseline, or explicit engine flags)"
        )
    if len(engines) < 2:
        raise SystemExit(
            "error: comparison requires at least 2 engines (pass --tsrs-only for a TSRS-only baseline)"
        )
    return engines


def collect_valid_files(args: argparse.Namespace) -> list[Path]:
    files: list[Path] = []
    if not args.skip_fixtures and sb.DEFAULT_FIXTURES_DIR.is_dir():
        files.extend(sorted(sb.DEFAULT_FIXTURES_DIR.glob("*.ts")))
    if PARSER_CORPUS_DIR.is_dir():
        files.extend(sorted(PARSER_CORPUS_DIR.glob("*.ts")))
    for extra in args.extra_corpus:
        p = Path(extra).expanduser()
        if not p.is_file():
            raise SystemExit(f"error: --extra-corpus file not found: {p}")
        files.append(p.resolve())
    return files


def run_differential(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    ref_engine: sb.Engine,
    valid_files: list[Path],
    invalid_files: list[Path],
) -> tuple[bool, dict[str, Any]]:
    print(
        f"\n=== AST Differential Check ({len(valid_files)} valid, "
        f"{len(invalid_files)} invalid, reference={ref_engine.name}) ==="
    )
    ok = True
    valid_details: list[dict[str, Any]] = []

    for path in valid_files:
        src_bytes = path.read_bytes()
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        ref_res = launcher.run(ref_engine.path, ["--parse", str(path), "0"])
        if ref_res.exit_code != 0:
            err = ref_res.stderr.decode(errors="replace").strip()
            print(f"[FAIL] {rel}: {ref_engine.name} dump exit={ref_res.exit_code} stderr={err}")
            ok = False
            valid_details.append({"file": str(rel), "ok": False, "error": f"{ref_engine.name} dump failed"})
            continue

        try:
            ref_nodes = parse_ast_dump(ref_res.stdout, len(src_bytes))
        except ValueError as exc:
            print(f"[FAIL] {rel}: invalid AST dump from {ref_engine.name}: {exc}")
            ok = False
            valid_details.append({"file": str(rel), "ok": False, "error": str(exc)})
            continue

        exp1 = compute_ast_checksum(ref_nodes, 1)
        exp3 = compute_ast_checksum(ref_nodes, 3)

        file_ok = True
        file_rec: dict[str, Any] = {
            "file": str(rel),
            "bytes": len(src_bytes),
            "nodes": len(ref_nodes),
            "checksum_r1": exp1[1],
            "checksum_r3": exp3[1],
            "engines": {},
        }

        for eng in engines:
            eng_err: str | None = None
            if eng.name != ref_engine.name:
                dump_res = launcher.run(eng.path, ["--parse", str(path), "0"])
                if dump_res.exit_code != 0:
                    eng_err = f"dump exit={dump_res.exit_code}: {dump_res.stderr.decode(errors='replace').strip()}"
                elif dump_res.stdout != ref_res.stdout:
                    eng_err = f"dump mismatch ({first_dump_diff(ref_res.stdout, dump_res.stdout, src_bytes)})"

            if eng_err is None:
                for rep, exp in ((1, exp1), (3, exp3)):
                    chk_res = launcher.run(eng.path, ["--parse", str(path), str(rep)])
                    if chk_res.exit_code != 0:
                        eng_err = f"repeats={rep} exit={chk_res.exit_code}: {chk_res.stderr.decode(errors='replace').strip()}"
                        break
                    try:
                        got = sb.parse_summary_line(chk_res.stdout)
                    except ValueError as exc:
                        eng_err = f"repeats={rep} bad output: {exc}"
                        break
                    if got != exp:
                        eng_err = f"repeats={rep} checksum mismatch: expected={exp} got={got}"
                        break

            if eng_err is None:
                file_rec["engines"][eng.name] = "ok"
            else:
                file_ok = False
                ok = False
                file_rec["engines"][eng.name] = eng_err
                print(f"[FAIL] {rel} [{eng.name}]: {eng_err}")

        if file_ok:
            print(f"[ OK ] {rel} ({len(ref_nodes)} nodes, c1={exp1[1]}, c3={exp3[1]})")
        file_rec["ok"] = file_ok
        valid_details.append(file_rec)

    invalid_details: list[dict[str, Any]] = []
    for path in invalid_files:
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        file_ok = True
        rec: dict[str, Any] = {"file": str(rel), "engines": {}}
        for eng in engines:
            eng_err: str | None = None
            for rep, mode_label in ((0, "dump"), (3, "repeats=3")):
                res = launcher.run(eng.path, ["--parse", str(path), str(rep)])
                eng_err = check_controlled_rejection(res, mode_label)
                if eng_err is not None:
                    break
            if eng_err is not None:
                file_ok = False
                ok = False
                rec["engines"][eng.name] = eng_err
                print(f"[FAIL] {rel} [{eng.name}]: {eng_err}")
            else:
                rec["engines"][eng.name] = "rejected (exit=1, dump+r3)"
        if file_ok:
            print(f"[ OK ] {rel} (rejected by all engines)")
        rec["ok"] = file_ok
        invalid_details.append(rec)

    v_pass = sum(1 for d in valid_details if d["ok"])
    i_pass = sum(1 for d in invalid_details if d["ok"])
    print(
        f"Differential summary: {'PASS' if ok else 'FAIL'} "
        f"(valid {v_pass}/{len(valid_details)}, invalid {i_pass}/{len(invalid_details)})"
    )
    return ok, {
        "reference": ref_engine.name,
        "ok": ok,
        "valid": valid_details,
        "invalid": invalid_details,
    }


def summarize(trials: list[dict[str, Any]]) -> dict[str, Any]:
    walls_ms = [t["wall_ms"] for t in trials]
    cpu_ms = [t["cpu_ms"] for t in trials]
    user_ms = [t["user_ms"] for t in trials]
    sys_ms = [t["sys_ms"] for t in trials]
    mib_s = [t["mib_s"] for t in trials]
    mnode_s = [t["mnode_s"] for t in trials]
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
        "median_mib_s": statistics.median(mib_s),
        "iqr_mib_s": sb.iqr(mib_s),
        "min_mib_s": min(mib_s),
        "max_mib_s": max(mib_s),
        "median_mnode_s": statistics.median(mnode_s),
        "iqr_mnode_s": sb.iqr(mnode_s),
        "median_rss_kib": statistics.median(rss_kib),
        "iqr_rss_kib": sb.iqr(rss_kib),
        "max_rss_kib": max(rss_kib),
    }


def run_benchmarks(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    ref_engine: sb.Engine,
    workloads: list[tuple[str, Path, int, str]],
    args: argparse.Namespace,
) -> tuple[bool, list[dict[str, Any]]]:
    print(
        f"\n=== Parser Benchmark (warmups={args.warmups}, trials={args.trials}, "
        f"target={args.target_mib:.1f} MiB/run, rss={launcher.rss_source}) ==="
    )
    all_ok = True
    report: list[dict[str, Any]] = []
    dump_limit_bytes = int(args.verify_dump_max_mib * sb.MIB)

    for wname, wpath, wsize, wsha in workloads:
        if args.repeats is not None:
            repeats = args.repeats
        else:
            repeats = max(1, min(args.max_repeats, round((args.target_mib * sb.MIB) / wsize)))

        src_bytes = wpath.read_bytes()
        w_ok = True
        dump_verified = False
        expected_r1: tuple[int, int] | None = None
        expected_rep: tuple[int, int] | None = None

        # Pre-timing exact AST dump comparison across all engines.
        if wsize <= dump_limit_bytes:
            ref_dump = launcher.run(ref_engine.path, ["--parse", str(wpath), "0"])
            if ref_dump.exit_code != 0:
                print(
                    f"[FAIL] workload {wname} dump [{ref_engine.name}]: exit={ref_dump.exit_code} "
                    f"{ref_dump.stderr.decode(errors='replace').strip()}"
                )
                all_ok = False
                report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
                continue
            try:
                nodes = parse_ast_dump(ref_dump.stdout, wsize)
            except ValueError as exc:
                print(f"[FAIL] workload {wname} invalid dump [{ref_engine.name}]: {exc}")
                all_ok = False
                report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
                continue
            expected_r1 = compute_ast_checksum(nodes, 1)
            expected_rep = compute_ast_checksum(nodes, repeats)
            for eng in engines:
                if eng.name == ref_engine.name:
                    continue
                dres = launcher.run(eng.path, ["--parse", str(wpath), "0"])
                if dres.exit_code != 0:
                    print(
                        f"[FAIL] workload {wname} dump [{eng.name}]: exit={dres.exit_code} "
                        f"{dres.stderr.decode(errors='replace').strip()}"
                    )
                    w_ok = False
                    break
                if dres.stdout != ref_dump.stdout:
                    print(
                        f"[FAIL] workload {wname} AST dump mismatch [{eng.name}]: "
                        f"{first_dump_diff(ref_dump.stdout, dres.stdout, src_bytes)}"
                    )
                    w_ok = False
                    break
            if not w_ok:
                all_ok = False
                report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
                continue
            dump_verified = True

        # Pre-timing REPEATS=1 verification across all engines.
        for eng in engines:
            r1 = launcher.run(eng.path, ["--parse", str(wpath), "1"])
            if r1.exit_code != 0:
                print(
                    f"[FAIL] workload {wname} pre-check [{eng.name}]: exit={r1.exit_code} "
                    f"{r1.stderr.decode(errors='replace').strip()}"
                )
                w_ok = False
                break
            try:
                got = sb.parse_summary_line(r1.stdout)
            except ValueError as exc:
                print(f"[FAIL] workload {wname} pre-check [{eng.name}]: {exc}")
                w_ok = False
                break
            if expected_r1 is None:
                expected_r1 = got
            elif got != expected_r1:
                print(
                    f"[FAIL] workload {wname} r=1 mismatch [{eng.name}]: "
                    f"expected={expected_r1} got={got}"
                )
                w_ok = False
                break

        if not w_ok or expected_r1 is None:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        single_nodes, _single_checksum = expected_r1
        total_bytes = wsize * repeats
        expected_total_nodes = single_nodes * repeats

        # Pre-timing repeated-mode verification across all engines before warmups/trials.
        for eng in engines:
            rr = launcher.run(eng.path, ["--parse", str(wpath), str(repeats)])
            if rr.exit_code != 0:
                print(
                    f"[FAIL] workload {wname} pre-check repeats={repeats} [{eng.name}]: "
                    f"exit={rr.exit_code} {rr.stderr.decode(errors='replace').strip()}"
                )
                w_ok = False
                break
            try:
                got = sb.parse_summary_line(rr.stdout)
            except ValueError as exc:
                print(f"[FAIL] workload {wname} pre-check repeats={repeats} [{eng.name}]: {exc}")
                w_ok = False
                break
            if got[0] != expected_total_nodes:
                print(
                    f"[FAIL] workload {wname} pre-check repeats={repeats} [{eng.name}]: "
                    f"node count {got[0]} != {expected_total_nodes}"
                )
                w_ok = False
                break
            if expected_rep is None:
                expected_rep = got
            elif got != expected_rep:
                print(
                    f"[FAIL] workload {wname} pre-check repeats={repeats} [{eng.name}]: "
                    f"checksum mismatch expected={expected_rep} got={got}"
                )
                w_ok = False
                break

        if not w_ok or expected_rep is None:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        # Warmups in rotating order.
        for w in range(args.warmups):
            order = engines[w % len(engines) :] + engines[: w % len(engines)]
            for eng in order:
                res = launcher.run(eng.path, ["--parse", str(wpath), str(repeats)])
                if res.exit_code != 0:
                    print(f"[FAIL] workload {wname} warmup [{eng.name}]: exit={res.exit_code}")
                    w_ok = False
                    break
                try:
                    got = sb.parse_summary_line(res.stdout)
                except ValueError as exc:
                    print(f"[FAIL] workload {wname} warmup [{eng.name}]: {exc}")
                    w_ok = False
                    break
                if got[0] != expected_total_nodes:
                    print(
                        f"[FAIL] workload {wname} warmup [{eng.name}]: "
                        f"node count {got[0]} != {expected_total_nodes}"
                    )
                    w_ok = False
                    break
                if expected_rep is None:
                    expected_rep = got
                elif got != expected_rep:
                    print(
                        f"[FAIL] workload {wname} warmup [{eng.name}]: "
                        f"checksum mismatch expected={expected_rep} got={got}"
                    )
                    w_ok = False
                    break
            if not w_ok:
                break

        if not w_ok:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        # Timed trials in rotating order.
        by_engine: dict[str, list[dict[str, Any]]] = {e.name: [] for e in engines}
        for t in range(args.trials):
            shift = t % len(engines)
            order = engines[shift:] + engines[:shift]
            for eng in order:
                res = launcher.run(eng.path, ["--parse", str(wpath), str(repeats)])
                if res.exit_code != 0:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: exit={res.exit_code}")
                    w_ok = False
                    break
                try:
                    got = sb.parse_summary_line(res.stdout)
                except ValueError as exc:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: {exc}")
                    w_ok = False
                    break
                if got[0] != expected_total_nodes:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: node count mismatch")
                    w_ok = False
                    break
                if expected_rep is None:
                    expected_rep = got
                elif got != expected_rep:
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
                        "wall_ms": wall_s * 1e3,
                        "user_ms": user_ms,
                        "sys_ms": sys_ms,
                        "cpu_ms": user_ms + sys_ms,
                        "mib_s": (total_bytes / sb.MIB) / wall_s if wall_s > 0 else 0.0,
                        "mnode_s": (got[0] / 1e6) / wall_s if wall_s > 0 else 0.0,
                        "maxrss_kib": res.maxrss_kib,
                    }
                )
            if not w_ok:
                break

        if not w_ok or expected_rep is None:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        summaries = {name: summarize(trials) for name, trials in by_engine.items()}
        ref_mib_s = summaries[ref_engine.name]["median_mib_s"]

        print(
            f"\n-- {wname}: file={wsize / sb.MIB:.2f} MiB, nodes/pass={single_nodes:,}, "
            f"repeats={repeats}, total={total_bytes / sb.MIB:.1f} MiB, "
            f"dump_verified={dump_verified}, checksum={expected_rep[1]}"
        )
        header = (
            f"  {'engine':<10} {'MiB/s (med)':>12} {'IQR':>7} {'Mnode/s':>9} "
            f"{'wall ms':>9} {'IQR':>7} {'cpu ms':>9} {'RSS MiB':>9} {'vs ref':>8}"
        )
        print(header)
        print("  " + "-" * (len(header) - 2))
        for eng in engines:
            s = summaries[eng.name]
            ratio = (s["median_mib_s"] / ref_mib_s) if ref_mib_s > 0 else 0.0
            print(
                f"  {eng.name:<10} {s['median_mib_s']:>12.1f} {s['iqr_mib_s']:>7.1f} "
                f"{s['median_mnode_s']:>9.2f} {s['median_wall_ms']:>9.2f} "
                f"{s['iqr_wall_ms']:>7.2f} {s['median_cpu_ms']:>9.2f} "
                f"{s['median_rss_kib'] / 1024:>9.2f} {ratio:>7.2f}x"
            )

        report.append(
            {
                "name": wname,
                "ok": True,
                "path": str(wpath),
                "bytes": wsize,
                "sha256": wsha,
                "nodes_per_pass": single_nodes,
                "repeats": repeats,
                "total_bytes": total_bytes,
                "total_nodes": expected_rep[0],
                "checksum": expected_rep[1],
                "dump_verified": dump_verified,
                "summaries": summaries,
                "trials": by_engine,
            }
        )

    return all_ok, report


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Differential AST checker and benchmark runner for TsRT/TSRS parsers."
    )
    p.add_argument("--tsrs", help="TSRS reference parser executable (default: build/tsrs-parse)")
    p.add_argument("--rattle", help="Native Rattle parser executable (default: build/rts-o3)")
    p.add_argument("--host", help="Host rustc -O parser executable (default: build/rts-host)")
    p.add_argument(
        "--tsrs-only",
        action="store_true",
        help="Explicitly run only the TSRS reference (required when not comparing >= 2 engines)",
    )
    p.add_argument(
        "--engine",
        action="append",
        default=[],
        help="Additional parser executable as NAME=PATH (repeatable)",
    )
    p.add_argument("--reference", help="Reference engine name (default: tsrs if present, else first)")
    p.add_argument("--diff-only", action="store_true", help="Run AST differential checks only")
    p.add_argument(
        "--bench-only",
        action="store_true",
        help="Skip fixture/corpus diff checks (workload AST dumps/checksums still verified before timing)",
    )
    p.add_argument("--skip-fixtures", action="store_true", help="Skip tests/fixtures/*.ts in diff check")
    p.add_argument("--skip-invalid", action="store_true", help="Skip bench/parser-corpus/invalid/*.ts checks")
    p.add_argument("--extra-corpus", action="append", default=[], help="Extra valid .ts file for diff check")
    p.add_argument(
        "--workloads",
        default=",".join(ALL_WORKLOADS),
        help=f"Comma-separated workload profiles (default: {','.join(ALL_WORKLOADS)})",
    )
    p.add_argument("--workload-dir", default=str(DEFAULT_WORKLOAD_DIR), help="Directory for generated workloads")
    p.add_argument(
        "--target-mib",
        type=float,
        default=16.0,
        help="Target total MiB parsed per process run to amortize startup (default: 16.0)",
    )
    p.add_argument("--repeats", type=int, help="Override repeat count for all workloads (positive int)")
    p.add_argument("--max-repeats", type=int, default=2048, help="Cap for auto-computed repeats (default: 2048)")
    p.add_argument(
        "--verify-dump-max-mib",
        type=float,
        default=4.0,
        help="Max workload file size (MiB) for pre-timing full AST dump comparison (default: 4.0)",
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


def main() -> int:
    args = build_arg_parser().parse_args()
    if args.diff_only and args.bench_only:
        raise SystemExit("error: --diff-only and --bench-only are mutually exclusive")
    if args.repeats is not None and args.repeats <= 0:
        raise SystemExit("error: --repeats must be a positive integer")
    if args.warmups < 0 or args.trials <= 0:
        raise SystemExit("error: --warmups must be >= 0 and --trials must be > 0")
    if args.target_mib <= 0 or args.verify_dump_max_mib < 0:
        raise SystemExit("error: --target-mib must be > 0 and --verify-dump-max-mib must be >= 0")

    workload_names = [w.strip() for w in args.workloads.split(",") if w.strip()]
    unknown = [w for w in workload_names if w not in ALL_WORKLOADS]
    if unknown:
        raise SystemExit(f"error: unknown workload(s): {unknown}; valid: {list(ALL_WORKLOADS)}")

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
    print(f"Environment: {platform.platform()} | cpu={sb.cpu_model()} | pinned_cpu={pinned_cpu}")
    for eng in engines:
        print(f"Engine: {eng.name:<8} -> {eng.path} (sha256={eng.sha256[:12]})")

    overall_ok = True
    json_data: dict[str, Any] = {
        "mode": "parse",
        "env": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_model": sb.cpu_model(),
            "pinned_cpu": pinned_cpu,
            "repo_head": sb.git_rev(sb.REPO_ROOT),
            "tsrs_head": sb.git_rev(sb.REPO_ROOT / ".tools" / "tsrs"),
            "parent_rss_kib_at_start": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        },
        "engines": [{"name": e.name, "path": str(e.path), "sha256": e.sha256} for e in engines],
        "reference": ref_engine.name,
    }

    with tempfile.TemporaryDirectory(prefix="tsrt-parse-bench-") as tmp_s:
        launcher = sb.Launcher(use_shim=not args.no_shim, temp_dir=Path(tmp_s))
        json_data["env"]["rss_source"] = launcher.rss_source
        if launcher.rss_source != "c_wait4_shim":
            print(
                "[note] using Python posix_spawn+wait4 fallback; peak RSS may be floored "
                "by parent Python RSS"
            )

        if not args.bench_only:
            valid_files = collect_valid_files(args)
            invalid_files = (
                [] if args.skip_invalid or not INVALID_CORPUS_DIR.is_dir()
                else sorted(INVALID_CORPUS_DIR.glob("*.ts"))
            )
            diff_ok, diff_report = run_differential(
                launcher, engines, ref_engine, valid_files, invalid_files
            )
            overall_ok = overall_ok and diff_ok
            json_data["differential"] = diff_report

        if not args.diff_only:
            workloads = ensure_workloads(Path(args.workload_dir).expanduser(), workload_names)
            bench_ok, bench_report = run_benchmarks(
                launcher, engines, ref_engine, workloads, args
            )
            overall_ok = overall_ok and bench_ok
            json_data["benchmarks"] = bench_report

    json_data["ok"] = overall_ok
    if args.json_path:
        out_path = Path(args.json_path).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(json_data, indent=2) + "\n", encoding="utf-8")
        print(f"\nWrote JSON report to {out_path}")

    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
