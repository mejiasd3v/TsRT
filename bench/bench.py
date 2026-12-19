#!/usr/bin/env python3
"""Differential checker and benchmark runner for TsRT, host, and TSRS scanners.

Pure Python stdlib. Uses a tiny C wait4(2) shim (bench/rusage_shim.c) when a C
compiler is available so peak RSS reflects the target executable instead of
inheriting Python's parent high-water RSS.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MASK64 = (1 << 64) - 1
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CORPUS_DIR = REPO_ROOT / "bench" / "corpus"
DEFAULT_FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"
DEFAULT_WORKLOAD_DIR = REPO_ROOT / "build" / "bench-workloads"
SHIM_SOURCE = REPO_ROOT / "bench" / "rusage_shim.c"
MIB = 1024 * 1024

ALL_WORKLOADS = (
    "small",
    "medium",
    "large",
    "comment_heavy",
    "identifier_keyword",
    "crlf",
)


@dataclass(frozen=True)
class Engine:
    name: str
    path: Path
    sha256: str


@dataclass(frozen=True)
class RunResult:
    exit_code: int
    stdout: bytes
    stderr: bytes
    wall_ns: int
    user_us: int
    sys_us: int
    maxrss_kib: int


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def parse_dump(data: bytes, file_len: int) -> list[tuple[int, int, int]]:
    tokens: list[tuple[int, int, int]] = []
    text = data.decode("ascii")
    if not text:
        return tokens
    prev_start = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        parts = line.split(" ")
        if len(parts) != 3:
            raise ValueError(f"dump line {lineno}: expected 3 fields, got {line!r}")
        try:
            kind, start, end = (int(p) for p in parts)
        except ValueError as exc:
            raise ValueError(f"dump line {lineno}: non-integer field in {line!r}") from exc
        if kind < 0 or start < 0 or end < start or end > file_len:
            raise ValueError(
                f"dump line {lineno}: invalid range kind={kind} start={start} end={end} "
                f"(file_len={file_len})"
            )
        if start < prev_start:
            raise ValueError(
                f"dump line {lineno}: non-monotonic token start {start} < {prev_start}"
            )
        prev_start = start
        tokens.append((kind, start, end))
    return tokens


def compute_checksum(tokens: list[tuple[int, int, int]], repeats: int = 1) -> tuple[int, int]:
    checksum = 0
    total = 0
    for _ in range(repeats):
        for kind, start, end in tokens:
            checksum = (checksum * 31 + kind) & MASK64
            checksum = (checksum * 31 + start) & MASK64
            checksum = (checksum * 31 + end) & MASK64
            total += 1
    return total, checksum


def parse_summary_line(data: bytes) -> tuple[int, int]:
    text = data.decode("ascii").strip()
    parts = text.split()
    if len(parts) != 2:
        raise ValueError(f"expected '<tokens> <checksum>', got {text!r}")
    return int(parts[0]), int(parts[1])


def first_dump_diff(ref_bytes: bytes, got_bytes: bytes, src_bytes: bytes) -> str:
    ref_lines = ref_bytes.decode("utf-8", errors="replace").splitlines()
    got_lines = got_bytes.decode("utf-8", errors="replace").splitlines()
    limit = min(len(ref_lines), len(got_lines))
    for idx in range(limit):
        if ref_lines[idx] != got_lines[idx]:
            snippet = ""
            parts = ref_lines[idx].split()
            if len(parts) == 3 and all(p.isdigit() for p in parts):
                s, e = int(parts[1]), int(parts[2])
                snippet = f" src={src_bytes[s:e]!r}"
            return (
                f"line {idx + 1}: ref={ref_lines[idx]!r} got={got_lines[idx]!r}{snippet}"
            )
    return f"line count differs: ref={len(ref_lines)} got={len(got_lines)}"


class Launcher:
    def __init__(self, use_shim: bool, temp_dir: Path) -> None:
        self.shim_path: Path | None = None
        self.temp_dir = temp_dir
        self.rss_source = "python_wait4_parent_floor_possible"

        if use_shim and SHIM_SOURCE.is_file():
            cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
            if cc:
                shim_bin = temp_dir / "bench-rusage"
                try:
                    subprocess.check_call(
                        [cc, "-O2", "-Wall", "-Wextra", str(SHIM_SOURCE), "-o", str(shim_bin)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.PIPE,
                    )
                    self.shim_path = shim_bin
                    self.rss_source = "c_wait4_shim"
                except subprocess.CalledProcessError as exc:
                    print(
                        f"warning: failed to compile rusage shim ({exc}); "
                        "falling back to Python posix_spawn+wait4",
                        file=sys.stderr,
                    )

    def run(self, exe: Path, args: list[str]) -> RunResult:
        if self.shim_path is not None:
            return self._run_with_shim(exe, args)
        return self._run_python_wait4(exe, args)

    def _run_with_shim(self, exe: Path, args: list[str]) -> RunResult:
        assert self.shim_path is not None
        metrics_path = self.temp_dir / "metrics.txt"
        out_path = self.temp_dir / "stdout.bin"
        err_path = self.temp_dir / "stderr.bin"
        cmd = [
            str(self.shim_path),
            str(metrics_path),
            str(out_path),
            str(err_path),
            str(exe),
            *args,
        ]
        subprocess.check_call(cmd)
        metrics: dict[str, int] = {}
        for line in metrics_path.read_text(encoding="ascii").splitlines():
            key, val = line.split("=", 1)
            metrics[key] = int(val)
        maxrss_kib = metrics["maxrss_kib"]
        if sys.platform == "darwin":
            maxrss_kib //= 1024
        return RunResult(
            exit_code=metrics["exit"],
            stdout=out_path.read_bytes(),
            stderr=err_path.read_bytes(),
            wall_ns=metrics["wall_ns"],
            user_us=metrics["user_us"],
            sys_us=metrics["sys_us"],
            maxrss_kib=maxrss_kib,
        )

    def _run_python_wait4(self, exe: Path, args: list[str]) -> RunResult:
        with tempfile.TemporaryFile() as out_f, tempfile.TemporaryFile() as err_f:
            file_actions = [
                (os.POSIX_SPAWN_DUP2, out_f.fileno(), 1),
                (os.POSIX_SPAWN_DUP2, err_f.fileno(), 2),
            ]
            t0 = time.monotonic_ns()
            pid = os.posix_spawn(
                str(exe),
                [str(exe), *args],
                os.environ,
                file_actions=file_actions,
            )
            _, status, ru = os.wait4(pid, 0)
            t1 = time.monotonic_ns()
            out_f.seek(0)
            err_f.seek(0)
            maxrss_kib = ru.ru_maxrss
            if sys.platform == "darwin":
                maxrss_kib //= 1024
            return RunResult(
                exit_code=os.waitstatus_to_exitcode(status),
                stdout=out_f.read(),
                stderr=err_f.read(),
                wall_ns=t1 - t0,
                user_us=int(round(ru.ru_utime * 1_000_000)),
                sys_us=int(round(ru.ru_stime * 1_000_000)),
                maxrss_kib=maxrss_kib,
            )


def generate_workload_bytes(kind: str) -> bytes:
    """Deterministically generate representative ASCII TypeScript workloads."""
    mixed_blocks = [
        (
            "export interface MetricItem{i} {{\n"
            "    readonly name: string;\n"
            "    count: number;\n"
            "    active?: boolean;\n"
            "}}\n"
            "// Compute adjusted metric score for batch {i}\n"
            "export function scoreBatch{i}(item: MetricItem{i}, scale: number): number {{\n"
            "    const base = item.count * scale + {n1} - {n2} / 2;\n"
            "    const label = \"batch_{i}_\" + item.name;\n"
            "    if (item.active === true && base >= {n3}) {{\n"
            "        /* clamp upper bound */\n"
            "        return label.length > 0 ? base : 0;\n"
            "    }}\n"
            "    return base <= 0 ? 0 : base % 997;\n"
            "}}\n"
        ),
        (
            "export class BufferWindow{i} {{\n"
            "    private offset: number = {n1};\n"
            "    protected limit: number = {n2};\n"
            "    public push(delta: number, flag: boolean): boolean {{\n"
            "        const next = this.offset + delta;\n"
            "        this.offset = next < this.limit ? next : this.limit;\n"
            "        return flag && this.offset !== 0 && next >= {n3};\n"
            "    }}\n"
            "}}\n"
        ),
        (
            "const cfg{i} = {{\n"
            "    id: {n1},\n"
            "    ratio: {n4}.{n5},\n"
            "    tag: 'node-{i}',\n"
            "    ok: {bool_lit},\n"
            "}};\n"
            "let acc{i}: number = (cfg{i}.id << 2) ^ ({n2} >> 1);\n"
            "acc{i} += cfg{i}.ok ? 10 : 20;\n"
        ),
    ]

    comment_block = (
        "// Single-line comment describing parser state transition #{i} with symbols += -= ===\n"
        "// Another trivia line with identifiers fooBar{i}, bazQux{i}, and numbers {n1} {n2}\n"
        "/* Multi-line block comment for section {i}:\n"
        " * Tracks line breaks, indentation, operators (<<, >>, >>>, <=, >=, !==),\n"
        " * and nested punctuation markers without triggering rescans.\n"
        " */\n"
        "const item{i} = {n1} + {n2}; // inline trailing comment #{i}\n"
    )

    ident_kw_block = (
        "export async function handler{i}(alpha{i}: number, beta{i}: string, gamma{i}: boolean): Promise<number> {{\n"
        "    const result{i} = alpha{i} + beta{i}.length;\n"
        "    if (gamma{i} && result{i} >= {n1} || result{i} <= {n2}) {{\n"
        "        for (let idx{i} = 0; idx{i} < {n3}; idx{i}++) {{\n"
        "            switch (idx{i} % 3) {{\n"
        "                case 0: continue;\n"
        "                case 1: break;\n"
        "                default: return result{i} + idx{i};\n"
        "            }}\n"
        "        }}\n"
        "    }}\n"
        "    try {{ return await Promise.resolve(result{i}); }} catch (err{i}) {{ return err{i} ? 1 : 0; }}\n"
        "}}\n"
    )

    specs: dict[str, tuple[int, str, str]] = {
        "small": (64 * 1024, "mixed", "\n"),
        "medium": (1 * MIB, "mixed", "\n"),
        "large": (8 * MIB, "mixed", "\n"),
        "comment_heavy": (2 * MIB, "comment", "\n"),
        "identifier_keyword": (2 * MIB, "ident", "\n"),
        "crlf": (2 * MIB, "mixed", "\r\n"),
    }
    target_bytes, style, eol = specs[kind]

    chunks: list[bytes] = []
    total = 0
    i = 0
    while total < target_bytes:
        n1 = (i * 37 + 13) % 10000 + 1
        n2 = (i * 19 + 7) % 500 + 1
        n3 = (i * 11 + 3) % 128 + 1
        n4 = (i * 7 + 1) % 97
        n5 = (i * 23 + 5) % 999
        bool_lit = "true" if i % 2 == 0 else "false"
        if style == "comment":
            text = comment_block.format(i=i, n1=n1, n2=n2)
        elif style == "ident":
            text = ident_kw_block.format(i=i, n1=n1, n2=n2, n3=n3)
        else:
            tmpl = mixed_blocks[i % len(mixed_blocks)]
            text = tmpl.format(i=i, n1=n1, n2=n2, n3=n3, n4=n4, n5=n5, bool_lit=bool_lit)
        if eol != "\n":
            text = text.replace("\n", eol)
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
        if not path.is_file() or sha256_file(path) != digest:
            tmp = path.with_suffix(".ts.tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
        result.append((name, path, len(data), digest))
    return result


def resolve_engines(args: argparse.Namespace) -> list[Engine]:
    explicit_any = any(
        (args.tsrs is not None, args.rattle is not None, args.host is not None, bool(args.engine))
    )
    if args.tsrs_only:
        if args.rattle is not None or args.host is not None or args.engine:
            raise SystemExit("error: --tsrs-only cannot be combined with --rattle, --host, or --engine")
        tsrs_path = Path(args.tsrs).expanduser() if args.tsrs else REPO_ROOT / "build" / "tsrs-scan"
        if not tsrs_path.is_file() or not os.access(tsrs_path, os.X_OK):
            raise SystemExit(f"error: engine 'tsrs' not executable: {tsrs_path}")
        resolved = tsrs_path.resolve()
        return [Engine(name="tsrs", path=resolved, sha256=sha256_file(resolved))]

    defaults = [
        ("tsrs", args.tsrs, REPO_ROOT / "build" / "tsrs-scan"),
        ("rattle", args.rattle, REPO_ROOT / "build" / "rts"),
        ("host", args.host, REPO_ROOT / "build" / "rts-host"),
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

    engines: list[Engine] = []
    missing: list[str] = []
    seen_names: set[str] = set()
    for name, path in requested:
        if name in seen_names:
            raise SystemExit(f"error: duplicate engine name {name!r}")
        seen_names.add(name)
        if not path.is_file() or not os.access(path, os.X_OK):
            missing.append(f"{name}={path}")
            continue
        resolved = path.resolve()
        engines.append(Engine(name=name, path=resolved, sha256=sha256_file(resolved)))

    if missing:
        raise SystemExit(
            "error: missing/non-executable comparison engine(s): "
            + ", ".join(missing)
            + " (pass --tsrs-only for an explicit TSRS-only baseline, or pass explicit engine flags)"
        )
    if len(engines) < 2:
        raise SystemExit(
            "error: comparison requires at least 2 engines (pass --tsrs-only for a TSRS-only baseline)"
        )
    return engines


def pin_cpu(cpu_spec: str) -> int | None:
    if cpu_spec.lower() == "none":
        return None
    if not hasattr(os, "sched_getaffinity") or not hasattr(os, "sched_setaffinity"):
        print("[pin] sched_setaffinity unavailable; running unpinned")
        return None
    try:
        available = sorted(os.sched_getaffinity(0))
        if not available:
            return None
        if cpu_spec.lower() == "auto":
            # Prefer a non-0 CPU when multiple are available to avoid common IRQ/timer noise.
            target = available[1] if len(available) > 1 and available[0] == 0 else available[0]
        else:
            target = int(cpu_spec)
            if target not in available:
                raise SystemExit(f"error: CPU {target} not in allowed affinity set {available}")
        os.sched_setaffinity(0, {target})
        return target
    except (OSError, PermissionError) as exc:
        print(f"[pin] warning: failed to pin CPU ({exc}); running unpinned", file=sys.stderr)
        return None


def collect_diff_files(args: argparse.Namespace) -> list[Path]:
    files: list[Path] = []
    if not args.skip_fixtures and DEFAULT_FIXTURES_DIR.is_dir():
        files.extend(sorted(DEFAULT_FIXTURES_DIR.glob("*.ts")))
    if DEFAULT_CORPUS_DIR.is_dir():
        files.extend(sorted(DEFAULT_CORPUS_DIR.glob("*.ts")))
    for extra in args.extra_corpus:
        p = Path(extra).expanduser()
        if not p.is_file():
            raise SystemExit(f"error: --extra-corpus file not found: {p}")
        files.append(p.resolve())
    return files


def run_differential(
    launcher: Launcher,
    engines: list[Engine],
    ref_engine: Engine,
    files: list[Path],
) -> tuple[bool, dict[str, Any]]:
    print(f"\n=== Differential Check ({len(files)} files, reference={ref_engine.name}) ===")
    ok = True
    details: list[dict[str, Any]] = []

    for path in files:
        src_bytes = path.read_bytes()
        rel = path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path
        ref_res = launcher.run(ref_engine.path, [str(path), "0"])
        if ref_res.exit_code != 0:
            print(f"[FAIL] {rel}: {ref_engine.name} dump exit={ref_res.exit_code} stderr={ref_res.stderr.decode(errors='replace').strip()}")
            ok = False
            details.append({"file": str(rel), "ok": False, "error": f"{ref_engine.name} dump failed"})
            continue

        try:
            ref_tokens = parse_dump(ref_res.stdout, len(src_bytes))
        except ValueError as exc:
            print(f"[FAIL] {rel}: invalid dump from {ref_engine.name}: {exc}")
            ok = False
            details.append({"file": str(rel), "ok": False, "error": str(exc)})
            continue

        exp1 = compute_checksum(ref_tokens, 1)
        exp3 = compute_checksum(ref_tokens, 3)

        file_ok = True
        file_rec: dict[str, Any] = {
            "file": str(rel),
            "bytes": len(src_bytes),
            "tokens": len(ref_tokens),
            "checksum_r1": exp1[1],
            "checksum_r3": exp3[1],
            "engines": {},
        }

        for eng in engines:
            eng_err: str | None = None
            if eng.name != ref_engine.name:
                dump_res = launcher.run(eng.path, [str(path), "0"])
                if dump_res.exit_code != 0:
                    eng_err = f"dump exit={dump_res.exit_code}: {dump_res.stderr.decode(errors='replace').strip()}"
                elif dump_res.stdout != ref_res.stdout:
                    eng_err = f"dump mismatch ({first_dump_diff(ref_res.stdout, dump_res.stdout, src_bytes)})"

            if eng_err is None:
                for rep, exp in ((1, exp1), (3, exp3)):
                    chk_res = launcher.run(eng.path, [str(path), str(rep)])
                    if chk_res.exit_code != 0:
                        eng_err = f"repeats={rep} exit={chk_res.exit_code}: {chk_res.stderr.decode(errors='replace').strip()}"
                        break
                    try:
                        got = parse_summary_line(chk_res.stdout)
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
            print(f"[ OK ] {rel} ({len(ref_tokens)} tokens, c1={exp1[1]}, c3={exp3[1]})")
        file_rec["ok"] = file_ok
        details.append(file_rec)

    print(f"Differential summary: {'PASS' if ok else 'FAIL'} ({sum(1 for d in details if d['ok'])}/{len(details)})")
    return ok, {"reference": ref_engine.name, "ok": ok, "files": details}


def run_arena_check(
    launcher: Launcher,
    engines: list[Engine],
    arena_file: Path,
    repeats_list: tuple[int, ...] = (1, 100, 1000),
) -> tuple[bool, dict[str, Any]]:
    print(f"\n=== Repeated-Scan Arena Safety Check ({arena_file.name}, rss={launcher.rss_source}) ===")
    src_bytes = arena_file.read_bytes()
    ok = True
    results: dict[str, Any] = {}

    # Compute ground-truth checksums from first engine's dump.
    ref_dump = launcher.run(engines[0].path, [str(arena_file), "0"])
    if ref_dump.exit_code != 0:
        print(f"[FAIL] arena check dump failed: {ref_dump.stderr.decode(errors='replace').strip()}")
        return False, {"ok": False}
    tokens = parse_dump(ref_dump.stdout, len(src_bytes))

    for eng in engines:
        entries: list[dict[str, Any]] = []
        eng_ok = True
        for rep in repeats_list:
            expected = compute_checksum(tokens, rep)
            res = launcher.run(eng.path, [str(arena_file), str(rep)])
            if res.exit_code != 0:
                eng_ok = False
                ok = False
                print(f"[FAIL] {eng.name} repeats={rep} exit={res.exit_code}")
                break
            got = parse_summary_line(res.stdout)
            if got != expected:
                eng_ok = False
                ok = False
                print(f"[FAIL] {eng.name} repeats={rep} expected={expected} got={got}")
                break
            entries.append(
                {
                    "repeats": rep,
                    "tokens": got[0],
                    "checksum": got[1],
                    "maxrss_kib": res.maxrss_kib,
                    "wall_ms": res.wall_ns / 1e6,
                }
            )
        if eng_ok:
            summary = "  ".join(
                f"r={e['repeats']}: {e['maxrss_kib']} KiB ({e['wall_ms']:.2f} ms)"
                for e in entries
            )
            delta = entries[-1]["maxrss_kib"] - entries[0]["maxrss_kib"]
            print(f"[ OK ] {eng.name}: {summary}  delta={delta:+d} KiB")
        results[eng.name] = {"ok": eng_ok, "runs": entries}
    return ok, {"ok": ok, "file": str(arena_file), "engines": results}


def iqr(values: list[float]) -> float:
    if len(values) < 4:
        return max(values) - min(values)
    qs = statistics.quantiles(values, n=4)
    return qs[2] - qs[0]


def summarize(trials: list[dict[str, Any]]) -> dict[str, Any]:
    walls_ms = [t["wall_ms"] for t in trials]
    cpu_ms = [t["cpu_ms"] for t in trials]
    user_ms = [t["user_ms"] for t in trials]
    sys_ms = [t["sys_ms"] for t in trials]
    mib_s = [t["mib_s"] for t in trials]
    mtok_s = [t["mtok_s"] for t in trials]
    rss_kib = [t["maxrss_kib"] for t in trials]
    return {
        "trials": len(trials),
        "median_wall_ms": statistics.median(walls_ms),
        "min_wall_ms": min(walls_ms),
        "max_wall_ms": max(walls_ms),
        "median_cpu_ms": statistics.median(cpu_ms),
        "median_user_ms": statistics.median(user_ms),
        "median_sys_ms": statistics.median(sys_ms),
        "median_mib_s": statistics.median(mib_s),
        "min_mib_s": min(mib_s),
        "max_mib_s": max(mib_s),
        "iqr_mib_s": iqr(mib_s),
        "median_mtok_s": statistics.median(mtok_s),
        "median_rss_kib": statistics.median(rss_kib),
        "max_rss_kib": max(rss_kib),
    }


def run_benchmarks(
    launcher: Launcher,
    engines: list[Engine],
    ref_engine: Engine,
    workloads: list[tuple[str, Path, int, str]],
    args: argparse.Namespace,
) -> tuple[bool, list[dict[str, Any]]]:
    print(
        f"\n=== Benchmark (warmups={args.warmups}, trials={args.trials}, "
        f"target={args.target_mib:.1f} MiB/run, rss={launcher.rss_source}) ==="
    )
    all_ok = True
    report: list[dict[str, Any]] = []

    for wname, wpath, wsize, wsha in workloads:
        if args.repeats is not None:
            repeats = args.repeats
        else:
            repeats = max(
                1,
                min(args.max_repeats, round((args.target_mib * MIB) / wsize)),
            )

        # Pre-timing checksum verification on REPEATS=1 across all engines.
        ref_r1: tuple[int, int] | None = None
        w_ok = True
        for eng in engines:
            r1 = launcher.run(eng.path, [str(wpath), "1"])
            if r1.exit_code != 0:
                print(
                    f"[FAIL] workload {wname} pre-check [{eng.name}]: exit={r1.exit_code} "
                    f"{r1.stderr.decode(errors='replace').strip()}"
                )
                w_ok = False
                break
            got = parse_summary_line(r1.stdout)
            if ref_r1 is None:
                ref_r1 = got
            elif got != ref_r1:
                print(
                    f"[FAIL] workload {wname} checksum mismatch [{eng.name}]: "
                    f"expected={ref_r1} got={got}"
                )
                w_ok = False
                break

        if not w_ok or ref_r1 is None:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        single_tokens, single_checksum = ref_r1
        # Verify REPEATS=1 against REPEATS=0 dump for workloads <= ~2.5 MiB.
        dump_verified = False
        if wsize <= int(2.5 * MIB):
            dump_res = launcher.run(ref_engine.path, [str(wpath), "0"])
            if dump_res.exit_code != 0:
                print(f"[FAIL] workload {wname} dump verification failed for {ref_engine.name}")
                all_ok = False
                continue
            tokens = parse_dump(dump_res.stdout, wsize)
            exp_r1 = compute_checksum(tokens, 1)
            if exp_r1 != ref_r1:
                print(
                    f"[FAIL] workload {wname} dump vs r=1 mismatch for {ref_engine.name}: "
                    f"dump={exp_r1} r1={ref_r1}"
                )
                all_ok = False
                continue
            dump_verified = True

        total_bytes = wsize * repeats
        expected_total_tokens = single_tokens * repeats
        expected_cumulative: tuple[int, int] | None = None

        # Warmups in alternating order.
        for w in range(args.warmups):
            order = engines[w % len(engines) :] + engines[: w % len(engines)]
            for eng in order:
                res = launcher.run(eng.path, [str(wpath), str(repeats)])
                if res.exit_code != 0:
                    print(f"[FAIL] workload {wname} warmup [{eng.name}]: exit={res.exit_code}")
                    w_ok = False
                    break
                got = parse_summary_line(res.stdout)
                if got[0] != expected_total_tokens:
                    print(
                        f"[FAIL] workload {wname} warmup [{eng.name}]: "
                        f"token count {got[0]} != {expected_total_tokens}"
                    )
                    w_ok = False
                    break
                if expected_cumulative is None:
                    expected_cumulative = got
                elif got != expected_cumulative:
                    print(
                        f"[FAIL] workload {wname} warmup [{eng.name}]: "
                        f"cumulative checksum mismatch expected={expected_cumulative} got={got}"
                    )
                    w_ok = False
                    break
            if not w_ok:
                break

        if not w_ok:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        # Timed trials in alternating/rotated order.
        by_engine: dict[str, list[dict[str, Any]]] = {e.name: [] for e in engines}
        for t in range(args.trials):
            shift = t % len(engines)
            order = engines[shift:] + engines[:shift]
            for eng in order:
                res = launcher.run(eng.path, [str(wpath), str(repeats)])
                if res.exit_code != 0:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: exit={res.exit_code}")
                    w_ok = False
                    break
                got = parse_summary_line(res.stdout)
                if got[0] != expected_total_tokens:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: token count mismatch")
                    w_ok = False
                    break
                if expected_cumulative is None:
                    expected_cumulative = got
                elif got != expected_cumulative:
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
                        "mib_s": (total_bytes / MIB) / wall_s if wall_s > 0 else 0.0,
                        "mtok_s": (got[0] / 1e6) / wall_s if wall_s > 0 else 0.0,
                        "maxrss_kib": res.maxrss_kib,
                    }
                )
            if not w_ok:
                break

        if not w_ok or expected_cumulative is None:
            all_ok = False
            report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
            continue

        summaries = {name: summarize(trials) for name, trials in by_engine.items()}
        ref_mib_s = summaries[ref_engine.name]["median_mib_s"]

        print(
            f"\n-- {wname}: file={wsize / MIB:.2f} MiB, tokens/pass={single_tokens:,}, "
            f"repeats={repeats}, total={total_bytes / MIB:.1f} MiB, "
            f"dump_verified={dump_verified}, checksum={expected_cumulative[1]}"
        )
        header = (
            f"  {'engine':<10} {'MiB/s (med)':>12} {'IQR':>8} {'Mtok/s':>9} "
            f"{'wall ms':>9} {'cpu ms':>9} {'u/s ms':>12} {'RSS MiB':>9} {'vs ref':>8}"
        )
        print(header)
        print("  " + "-" * (len(header) - 2))
        for eng in engines:
            s = summaries[eng.name]
            ratio = (s["median_mib_s"] / ref_mib_s) if ref_mib_s > 0 else 0.0
            print(
                f"  {eng.name:<10} {s['median_mib_s']:>12.1f} {s['iqr_mib_s']:>8.1f} "
                f"{s['median_mtok_s']:>9.2f} {s['median_wall_ms']:>9.2f} "
                f"{s['median_cpu_ms']:>9.2f} "
                f"{s['median_user_ms']:>5.1f}/{s['median_sys_ms']:<6.1f} "
                f"{s['median_rss_kib'] / 1024:>9.2f} {ratio:>7.2f}x"
            )

        report.append(
            {
                "name": wname,
                "ok": True,
                "path": str(wpath),
                "bytes": wsize,
                "sha256": wsha,
                "tokens_per_pass": single_tokens,
                "repeats": repeats,
                "total_bytes": total_bytes,
                "total_tokens": expected_cumulative[0],
                "checksum": expected_cumulative[1],
                "dump_verified": dump_verified,
                "summaries": summaries,
                "trials": by_engine,
            }
        )

    return all_ok, report


def git_rev(repo: Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def cpu_model() -> str | None:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or None


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Differential dump/checksum checker and benchmark runner for TsRT/TSRS scanners."
    )
    p.add_argument("--tsrs", help="Path to TSRS reference scanner executable (default: build/tsrs-scan)")
    p.add_argument("--rattle", help="Path to native Rattle stage 0 executable (default: build/rts)")
    p.add_argument("--host", help="Path to host rustc -O control executable (default: build/rts-host)")
    p.add_argument(
        "--tsrs-only",
        action="store_true",
        help="Explicitly run only the TSRS reference (required when not comparing >= 2 engines)",
    )
    p.add_argument(
        "--engine",
        action="append",
        default=[],
        help="Additional scanner executable as NAME=PATH (repeatable)",
    )
    p.add_argument("--reference", help="Reference engine name (default: tsrs if present, else first)")
    p.add_argument("--diff-only", action="store_true", help="Run differential checks only")
    p.add_argument(
        "--bench-only",
        action="store_true",
        help="Skip fixture/corpus dumps (workload checksums are still verified before timing)",
    )
    p.add_argument(
        "--arena-check",
        action="store_true",
        help="Run repeated-scan RSS stability check on bench/corpus/arena_alloc.ts",
    )
    p.add_argument("--skip-fixtures", action="store_true", help="Skip tests/fixtures/*.ts in diff check")
    p.add_argument("--extra-corpus", action="append", default=[], help="Extra .ts file for diff check")
    p.add_argument(
        "--workloads",
        default=",".join(ALL_WORKLOADS),
        help=f"Comma-separated workloads (default: {','.join(ALL_WORKLOADS)})",
    )
    p.add_argument("--workload-dir", default=str(DEFAULT_WORKLOAD_DIR), help="Directory for generated workloads")
    p.add_argument(
        "--target-mib",
        type=float,
        default=128.0,
        help="Target total MiB scanned per process run to amortize startup (default: 128.0)",
    )
    p.add_argument("--repeats", type=int, help="Override repeat count for all workloads (positive int)")
    p.add_argument("--max-repeats", type=int, default=4096, help="Cap for auto-computed repeats (default: 4096)")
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
    args = build_parser().parse_args()
    if args.diff_only and args.bench_only:
        raise SystemExit("error: --diff-only and --bench-only are mutually exclusive")
    if args.repeats is not None and args.repeats <= 0:
        raise SystemExit("error: --repeats must be a positive integer")
    if args.warmups < 0 or args.trials <= 0:
        raise SystemExit("error: --warmups must be >= 0 and --trials must be > 0")
    if args.target_mib <= 0:
        raise SystemExit("error: --target-mib must be > 0")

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

    pinned_cpu = pin_cpu(args.cpu)
    print(f"Environment: {platform.platform()} | cpu={cpu_model()} | pinned_cpu={pinned_cpu}")
    for eng in engines:
        print(f"Engine: {eng.name:<8} -> {eng.path} (sha256={eng.sha256[:12]})")

    overall_ok = True
    json_data: dict[str, Any] = {
        "env": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_model": cpu_model(),
            "pinned_cpu": pinned_cpu,
            "repo_head": git_rev(REPO_ROOT),
            "tsrs_head": git_rev(REPO_ROOT / ".tools" / "tsrs"),
            "parent_rss_kib_at_start": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        },
        "engines": [
            {"name": e.name, "path": str(e.path), "sha256": e.sha256} for e in engines
        ],
        "reference": ref_engine.name,
    }

    with tempfile.TemporaryDirectory(prefix="tsrt-bench-") as tmp_s:
        launcher = Launcher(use_shim=not args.no_shim, temp_dir=Path(tmp_s))
        json_data["env"]["rss_source"] = launcher.rss_source
        if launcher.rss_source != "c_wait4_shim":
            print(
                "[note] using Python posix_spawn+wait4 fallback; peak RSS may be floored "
                "by parent Python RSS"
            )

        if not args.bench_only:
            files = collect_diff_files(args)
            diff_ok, diff_report = run_differential(launcher, engines, ref_engine, files)
            overall_ok = overall_ok and diff_ok
            json_data["differential"] = diff_report

        if args.arena_check:
            arena_file = DEFAULT_CORPUS_DIR / "arena_alloc.ts"
            if not arena_file.is_file():
                print(f"[FAIL] missing arena check fixture: {arena_file}")
                overall_ok = False
            else:
                arena_ok, arena_report = run_arena_check(launcher, engines, arena_file)
                overall_ok = overall_ok and arena_ok
                json_data["arena_check"] = arena_report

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
