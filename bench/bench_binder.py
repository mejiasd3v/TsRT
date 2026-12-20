#!/usr/bin/env python3
"""Differential binder checker and benchmark runner for TsRT/TSRS binders.

Pure Python stdlib. Reuses bench/bench.py's timing, CPU pinning, IQR helper,
and C wait4(2) RSS shim (bench/rusage_shim.c), plus bench/bench_parser.py's
controlled syntax rejection helper without modifying either file.

Modes:
  - Standard (default): measures full parse + bind + owner verification +
    row-checksum loop via wait4(2) wall/CPU time and peak RSS.
      tsrs:        build/tsrs-bind FILE.ts REPEATS
      rattle/host: build/rts-{o3,host} --bind FILE.ts REPEATS
  - Phase timing (--bind-time, opt-in): measures monotonic bind-only
    nanoseconds reported on stderr (`^bind_ns [1-9][0-9]*\\n$`) with identical
    stdout `<total_rows> <checksum>\\n`. Wall/RSS remain owned by the separate
    uninstrumented standard run (no subtraction).
      all engines: EXE --bind-time FILE.ts REPEATS   (REPEATS >= 1)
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
import bench_parser as bp  # noqa: E402

BINDER_CORPUS_DIR = BENCH_DIR / "binder-corpus"
VALID_CORPUS_DIR = BINDER_CORPUS_DIR / "valid"
CHECKER_ONLY_DIR = BINDER_CORPUS_DIR / "checker-only"
CONFLICTS_DIR = BINDER_CORPUS_DIR / "conflicts"
MANIFEST_PATH = BINDER_CORPUS_DIR / "manifest.json"
PARSER_CORPUS_DIR = BENCH_DIR / "parser-corpus"
INVALID_CORPUS_DIR = PARSER_CORPUS_DIR / "invalid"
DEFAULT_WORKLOAD_DIR = sb.REPO_ROOT / "build" / "binder-harness" / "workloads"

TSC_BIN = sb.REPO_ROOT / "tests" / "node_modules" / ".bin" / "tsc"
TSC_FLAGS = (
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
    "--noEmit",
)

ALL_WORKLOADS = (
    "large_table",
    "many_small_scopes",
    "nested_blocks",
    "merged_decls",
    "heldout_large",
)

U64_MOD = 1 << 64
U64_MAX = U64_MOD - 1
NUM_FIELDS = 9

# Raw numeric TSRS SyntaxKind discriminants (commit 9551cbe0ec390411cd563b46068ea008ab336dfb).
KIND_PARAMETER = 170
KIND_BLOCK = 242
KIND_VARIABLE_DECLARATION = 261
KIND_FUNCTION_DECLARATION = 263
KIND_SOURCE_FILE = 307

VALID_DECL_KINDS = frozenset((KIND_PARAMETER, KIND_VARIABLE_DECLARATION, KIND_FUNCTION_DECLARATION))
VALID_SCOPE_KINDS = frozenset((KIND_SOURCE_FILE, KIND_FUNCTION_DECLARATION, KIND_BLOCK))

# TSRS SymbolFlags bits.
SYM_FUNCTION_SCOPED_VAR = 1 << 0
SYM_BLOCK_SCOPED_VAR = 1 << 1
SYM_FUNCTION = 1 << 4
SYM_INTERFACE = 1 << 6
SYM_TYPE_ALIAS = 1 << 19
TYPE_ONLY_FLAGS_MASK = SYM_INTERFACE | SYM_TYPE_ALIAS
VALID_TYPE_ONLY_FLAGS = frozenset((0, SYM_INTERFACE, SYM_TYPE_ALIAS))
VALID_VALUE_FLAGS = frozenset((SYM_FUNCTION_SCOPED_VAR, SYM_BLOCK_SCOPED_VAR, SYM_FUNCTION))
VALID_SYMBOL_FLAGS = frozenset(
    v | t for v in VALID_VALUE_FLAGS for t in VALID_TYPE_ONLY_FLAGS
)

BIND_DIAG_RE = re.compile(r"^TS([0-9]+) ([0-9]+) ([0-9]+)$")
BIND_NS_RE = re.compile(rb"^bind_ns ([1-9][0-9]*)\n$")
UNSIGNED_DEC_RE = re.compile(r"^[0-9]+$")
ROW_FIELDS = tuple[int, int, int, int, int, int, int, int, int]


def engine_args(eng: sb.Engine, path: Path, repeats: int, bind_time: bool = False) -> list[str]:
    if bind_time:
        if repeats <= 0:
            raise ValueError("--bind-time requires REPEATS >= 1")
        return ["--bind-time", str(path), str(repeats)]
    if eng.name == "tsrs":
        return [str(path), str(repeats)]
    return ["--bind", str(path), str(repeats)]


def strip_leading_trivia(src: bytes, start: int, end: int) -> bytes:
    """Skip leading whitespace, U+2028/U+2029, and // or /* ... */ comments."""
    i = start
    while i < end:
        b = src[i]
        if b in (0x20, 0x09, 0x0A, 0x0D, 0x0B, 0x0C):
            i += 1
            continue
        if (
            b == 0xE2
            and i + 2 < end
            and src[i + 1] == 0x80
            and src[i + 2] in (0xA8, 0xA9)
        ):
            i += 3
            continue
        if b == 0x2F and i + 1 < end:
            nxt = src[i + 1]
            if nxt == 0x2F:  # // line comment
                i += 2
                while i < end:
                    cb = src[i]
                    if cb in (0x0A, 0x0D):
                        break
                    if (
                        cb == 0xE2
                        and i + 2 < end
                        and src[i + 1] == 0x80
                        and src[i + 2] in (0xA8, 0xA9)
                    ):
                        break
                    i += 1
                continue
            if nxt == 0x2A:  # /* block comment */
                close = src.find(b"*/", i + 2, end)
                if close == -1:
                    raise ValueError(f"unterminated block comment in name span [{start}..{end}]")
                i = close + 2
                continue
        break
    return src[i:end]


def parse_bind_dump(
    data: bytes,
    src_bytes: bytes,
    *,
    allow_empty: bool = False,
    check_groups: bool = True,
) -> list[ROW_FIELDS]:
    """Parse and structurally validate a 9-field LF-terminated binder dump."""
    file_len = len(src_bytes)
    if b"\r" in data:
        raise ValueError("binder dump contains CR byte (must be LF-terminated)")
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"binder dump is not valid ASCII: {exc}") from exc

    if not text:
        if not allow_empty:
            raise ValueError("binder dump is empty (expected at least one declaration row)")
        return []
    if not text.endswith("\n"):
        raise ValueError("binder dump is missing trailing LF newline")

    rows: list[ROW_FIELDS] = []
    # Group rows by (scope_kind, scope_pos, scope_end, ident_text) for merge verification.
    groups: dict[tuple[int, int, int, bytes], list[tuple[int, int, int, int]]] = {}

    for lineno, line in enumerate(text.split("\n")[:-1], 1):
        parts = line.split(" ")
        if len(parts) != NUM_FIELDS or any(not UNSIGNED_DEC_RE.match(p) for p in parts):
            raise ValueError(
                f"bind dump line {lineno}: expected {NUM_FIELDS} unsigned decimal fields, got {line!r}"
            )
        vals = tuple(int(p) for p in parts)
        if any(v > U64_MAX for v in vals):
            raise ValueError(f"bind dump line {lineno}: field exceeds u64 range: {line!r}")

        (
            decl_kind,
            name_pos,
            name_end,
            scope_kind,
            scope_pos,
            scope_end,
            symbol_flags,
            first_name_pos,
            decl_count,
        ) = vals

        if decl_kind not in VALID_DECL_KINDS:
            raise ValueError(f"bind dump line {lineno}: invalid declaration_kind {decl_kind}")
        if scope_kind not in VALID_SCOPE_KINDS:
            raise ValueError(f"bind dump line {lineno}: invalid scope_kind {scope_kind}")
        if name_pos > name_end or name_end > file_len:
            raise ValueError(
                f"bind dump line {lineno}: invalid name span {name_pos}..{name_end} (file_len={file_len})"
            )
        if scope_pos > scope_end or scope_end > file_len:
            raise ValueError(
                f"bind dump line {lineno}: invalid scope span {scope_pos}..{scope_end} (file_len={file_len})"
            )
        if name_pos < scope_pos or name_end > scope_end:
            raise ValueError(
                f"bind dump line {lineno}: name span {name_pos}..{name_end} outside scope {scope_pos}..{scope_end}"
            )
        type_flags = symbol_flags & TYPE_ONLY_FLAGS_MASK
        value_flags = symbol_flags & ~TYPE_ONLY_FLAGS_MASK
        if symbol_flags not in VALID_SYMBOL_FLAGS or type_flags not in VALID_TYPE_ONLY_FLAGS:
            raise ValueError(f"bind dump line {lineno}: unexpected symbol_flags {symbol_flags}")
        if decl_kind == KIND_FUNCTION_DECLARATION and value_flags != SYM_FUNCTION:
            raise ValueError(
                f"bind dump line {lineno}: FunctionDeclaration expected value flags={SYM_FUNCTION}, got {symbol_flags}"
            )
        if decl_kind == KIND_PARAMETER and value_flags != SYM_FUNCTION_SCOPED_VAR:
            raise ValueError(
                f"bind dump line {lineno}: Parameter expected value flags={SYM_FUNCTION_SCOPED_VAR}, got {symbol_flags}"
            )
        if decl_kind == KIND_VARIABLE_DECLARATION and value_flags not in (
            SYM_FUNCTION_SCOPED_VAR,
            SYM_BLOCK_SCOPED_VAR,
        ):
            raise ValueError(
                f"bind dump line {lineno}: VariableDeclaration unexpected flags={symbol_flags}"
            )
        if first_name_pos > file_len:
            raise ValueError(
                f"bind dump line {lineno}: first_name_pos {first_name_pos} > file_len {file_len}"
            )
        if decl_count < 1:
            raise ValueError(f"bind dump line {lineno}: declaration_count must be >= 1, got {decl_count}")

        ident = strip_leading_trivia(src_bytes, name_pos, name_end)
        if not ident:
            raise ValueError(f"bind dump line {lineno}: empty identifier text at {name_pos}..{name_end}")
        if check_groups:
            key = (scope_kind, scope_pos, scope_end, ident)
            groups.setdefault(key, []).append((name_pos, symbol_flags, first_name_pos, decl_count))

        rows.append(vals)  # type: ignore[arg-type]

    if check_groups:
        for (scope_kind, scope_pos, scope_end, ident), entries in groups.items():
            expected_count = len(entries)
            first_positions = [e[0] for e in entries]
            expected_first = min(first_positions)
            flags_set = {e[1] for e in entries}
            first_set = {e[2] for e in entries}
            count_set = {e[3] for e in entries}
            if len(flags_set) != 1:
                raise ValueError(
                    f"merged group {ident!r} in scope {scope_kind}@{scope_pos}..{scope_end}: "
                    f"inconsistent symbol_flags {sorted(flags_set)}"
                )
            merged_type_flags = next(iter(flags_set)) & TYPE_ONLY_FLAGS_MASK
            if merged_type_flags == 0:
                if first_set != {expected_first}:
                    raise ValueError(
                        f"merged group {ident!r} in scope {scope_kind}@{scope_pos}..{scope_end}: "
                        f"first_name_pos {sorted(first_set)} != {expected_first}"
                    )
                if count_set != {expected_count}:
                    raise ValueError(
                        f"merged group {ident!r} in scope {scope_kind}@{scope_pos}..{scope_end}: "
                        f"declaration_count {sorted(count_set)} != {expected_count}"
                    )
            else:
                if len(first_set) != 1:
                    raise ValueError(
                        f"merged group {ident!r} in scope {scope_kind}@{scope_pos}..{scope_end}: "
                        f"inconsistent first_name_pos {sorted(first_set)}"
                    )
                first_pos = next(iter(first_set))
                if first_pos < scope_pos or first_pos > scope_end or first_pos > expected_first:
                    raise ValueError(
                        f"merged group {ident!r} in scope {scope_kind}@{scope_pos}..{scope_end}: "
                        f"first_name_pos {first_pos} out of valid range [{scope_pos}..{expected_first}]"
                    )
                if len(count_set) != 1:
                    raise ValueError(
                        f"merged group {ident!r} in scope {scope_kind}@{scope_pos}..{scope_end}: "
                        f"inconsistent declaration_count {sorted(count_set)}"
                    )
                decl_count_val = next(iter(count_set))
                if decl_count_val <= expected_count:
                    raise ValueError(
                        f"merged group {ident!r} in scope {scope_kind}@{scope_pos}..{scope_end}: "
                        f"type-merged declaration_count {decl_count_val} must exceed printed value count {expected_count}"
                    )

    return rows


def compute_bind_checksum(rows: list[ROW_FIELDS], repeats: int = 1) -> tuple[int, int]:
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

    mult = pow(31, NUM_FIELDS * len(rows), U64_MOD)
    checksum = 0
    for _ in range(repeats):
        checksum = (checksum * mult + single) & mask
    return len(rows) * repeats, checksum


def parse_summary_strict(data: bytes) -> tuple[int, int]:
    """Parse exact `<total_rows> <checksum>\\n` with unsigned decimal fields."""
    if b"\r" in data or not data.endswith(b"\n"):
        raise ValueError(f"summary must be LF-terminated without CR: {data!r}")
    lines = data.split(b"\n")
    if len(lines) != 2 or lines[1] != b"":
        raise ValueError(f"summary must be exactly one line: {data!r}")
    try:
        text = lines[0].decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"summary is not ASCII: {exc}") from exc
    parts = text.split(" ")
    if len(parts) != 2 or any(not UNSIGNED_DEC_RE.match(p) for p in parts):
        raise ValueError(f"expected '<total_rows> <checksum>', got {text!r}")
    total_rows, checksum = int(parts[0]), int(parts[1])
    if total_rows > U64_MAX or checksum > U64_MAX:
        raise ValueError(f"summary value exceeds u64: {text!r}")
    return total_rows, checksum


def parse_bind_ns(stderr: bytes, wall_ns: int) -> int:
    """Validate and parse exact `^bind_ns [1-9][0-9]*\\n$` stderr payload."""
    m = BIND_NS_RE.fullmatch(stderr)
    if not m:
        raise ValueError(
            f"invalid --bind-time stderr (expected '^bind_ns [1-9][0-9]*\\n$'), got {stderr!r}"
        )
    bind_ns = int(m.group(1))
    if bind_ns <= 0 or bind_ns > U64_MAX:
        raise ValueError(f"bind_ns out of positive u64 range: {bind_ns}")
    if bind_ns >= wall_ns:
        raise ValueError(f"bind_ns ({bind_ns}) must be < process wall_ns ({wall_ns})")
    return bind_ns


def parse_bind_diagnostics(stderr: bytes, file_len: int) -> list[str]:
    """Validate exact `TS<code> <start> <length>` LF-terminated diagnostic lines."""
    if b"\r" in stderr:
        raise ValueError(f"bind diagnostics contain CR byte: {stderr!r}")
    try:
        text = stderr.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"bind diagnostics not valid ASCII: {exc}") from exc
    if not text or not text.endswith("\n"):
        raise ValueError(f"bind diagnostics must be non-empty and LF-terminated: {stderr!r}")

    text_low = text.lower()
    for marker in bp.BAD_REJECT_MARKERS:
        if marker in text_low:
            raise ValueError(f"non-binder failure marker ({marker!r}) in stderr: {text!r}")

    lines = text.split("\n")[:-1]
    for lineno, line in enumerate(lines, 1):
        m = BIND_DIAG_RE.match(line)
        if not m:
            raise ValueError(
                f"bind diagnostic line {lineno}: expected 'TS<code> <start> <length>', got {line!r}"
            )
        start = int(m.group(2))
        length = int(m.group(3))
        if start > file_len or length > file_len or start + length > file_len:
            raise ValueError(
                f"bind diagnostic line {lineno}: span start={start} length={length} out of bounds (file_len={file_len})"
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


def load_manifest() -> dict[str, Any]:
    if not MANIFEST_PATH.is_file():
        return {"valid": {}, "checker_only": {}, "conflicts": {}, "fixture_conflicts": {}}
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def generate_workload_bytes(profile: str) -> bytes:
    """Deterministically generate valid TypeScript binder workloads.

    All workloads stay inside the shared supported parser grammar, contain zero
    invalid duplicate declarations, and pass pinned `tsc 7.1.2 --strict`.
    """
    specs: dict[str, int] = {
        "large_table": 256 * 1024,
        "many_small_scopes": 256 * 1024,
        "nested_blocks": 256 * 1024,
        "merged_decls": 256 * 1024,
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

        if profile == "large_table":
            # Large flat SourceFile symbol table with distinct names, varied prefixes & underscores.
            text = (
                f"const lt_cfg_{i}: number = {n1} + {n2};\n"
                f"let lt_val_{i}: number = lt_cfg_{i} * 2 + {n3};\n"
                f"var lt_acc_{i}: string = \"lt_{i}=\" + lt_val_{i};\n"
                f"const _lt_flag_{i}: boolean = lt_val_{i} >= {n4};\n"
                f"let lt_pair_a_{i}: number = {n2}, lt_pair_b_{i}: number = lt_cfg_{i} - {n4};\n"
                f"const lt_pfx_{i}_end: number = lt_pair_a_{i} + lt_pair_b_{i};\n"
                f"function lt_fn_{i}(lt_p_{i}: number): number {{ return lt_p_{i} + {n3}; }}\n"
                f"lt_fn_{i}(lt_pfx_{i}_end);\n"
                f"lt_acc_{i};\n"
                f"_lt_flag_{i};\n"
            )
        elif profile == "many_small_scopes":
            # Many small FunctionDeclaration scopes with typed parameters and local bindings.
            text = (
                f"function ms_add_{i}(ms_a: number, ms_b: number): number {{\n"
                f"    const ms_sum: number = ms_a + ms_b;\n"
                f"    let ms_adj: number = ms_sum + {n1};\n"
                f"    return ms_adj;\n"
                f"}}\n"
                f"function ms_fmt_{i}(ms_tag: string, ms_n: number, ms_ok: boolean): string {{\n"
                f"    var ms_buf: string = ms_tag + ms_n;\n"
                f"    const ms_res: string = ms_buf + ms_ok;\n"
                f"    return ms_res;\n"
                f"}}\n"
                f"function ms_chk_{i}(ms_v: number): boolean {{\n"
                f"    let ms_lim: number = {n2} * 2, ms_hit: boolean = ms_v >= ms_lim;\n"
                f"    return ms_hit;\n"
                f"}}\n"
                f"ms_fmt_{i}(\"m{i}\", ms_add_{i}({n3}, {n4}), ms_chk_{i}({n1}));\n"
            )
        elif profile == "nested_blocks":
            # Nested lexical Block scopes with shadowing, sibling blocks, and var hoisting.
            text = (
                f"const nb_out_{i}: number = {n1};\n"
                f"function nb_scope_{i}(nb_x: number, nb_y: number): number {{\n"
                f"    let nb_base: number = nb_x + nb_y;\n"
                f"    {{\n"
                f"        const nb_x: number = nb_base * 2;\n"
                f"        let nb_mid: number = nb_x + {n2};\n"
                f"        {{\n"
                f"            const nb_mid: number = nb_x - {n3};\n"
                f"            let nb_leaf: number = nb_mid + nb_out_{i};\n"
                f"            var nb_hoist_{i}: number = nb_leaf + 1;\n"
                f"            nb_leaf;\n"
                f"        }}\n"
                f"        nb_mid;\n"
                f"    }}\n"
                f"    {{\n"
                f"        let nb_x: string = \"sib_{i}\";\n"
                f"        const nb_sib: string = nb_x + nb_hoist_{i};\n"
                f"        nb_sib;\n"
                f"    }}\n"
                f"    return nb_hoist_{i} + nb_x;\n"
                f"}}\n"
                f"nb_scope_{i}({n3}, {n4});\n"
            )
        elif profile == "merged_decls":
            # Valid merged var declarations (SourceFile, FunctionDeclaration, hoisted, param merge).
            # Zero invalid duplicate let/const/function declarations.
            text = (
                f"var md_g_{i}: number = {n1};\n"
                f"var md_g_{i}: number = md_g_{i} + {n2}, md_s_{i}: string = \"v{i}\";\n"
                f"var md_g_{i}: number = md_g_{i} + {n3};\n"
                f"var md_s_{i}: string = md_s_{i} + \"_ok\";\n"
                f"function md_merge_{i}(md_a: number, md_b: string): number {{\n"
                f"    var md_a: number = md_a + {n4};\n"
                f"    {{\n"
                f"        var md_a: number = md_a + md_g_{i};\n"
                f"        var md_b: string = md_b + md_s_{i};\n"
                f"        var md_tmp: number = md_a * 2, md_tmp: number = md_a + 3;\n"
                f"        md_tmp;\n"
                f"    }}\n"
                f"    var md_a: number = md_a - {n2};\n"
                f"    md_b;\n"
                f"    return md_a + md_tmp;\n"
                f"}}\n"
                f"md_merge_{i}({n1}, md_s_{i});\n"
            )
        elif profile == "heldout_large":
            # Independent larger held-out mix with distinct template prefix (ho_).
            h1 = (i * 53 + 29) % 4093 + 1
            h2 = (i * 41 + 17) % 1021 + 1
            h3 = (i * 23 + 11) % 251 + 1
            h4 = (i * 13 + 7) % 61 + 1
            branch = i % 4
            if branch == 0:
                text = (
                    f"// heldout table slice {i}\n"
                    f"const ho_a_{i}: number = {h1} + {h2};\n"
                    f"let ho_b_{i}: number = ho_a_{i} * 2, ho_c_{i}: boolean = ho_a_{i} >= {h3};\n"
                    f"var ho_d_{i}: string = \"ho_{i}:\" + ho_b_{i} + ho_c_{i};\n"
                    f"const _ho_e_{i}: number = ho_b_{i} - {h4};\n"
                    f"ho_d_{i};\n"
                    f"_ho_e_{i};\n"
                )
            elif branch == 1:
                text = (
                    f"/* heldout scoped fn {i} */\n"
                    f"function ho_fn_{i}(alpha: number, beta: number): number {{\n"
                    f"    const inner_k: number = alpha + beta;\n"
                    f"    let inner_m: number = inner_k + {h1};\n"
                    f"    return inner_m - {h4};\n"
                    f"}}\n"
                    f"ho_fn_{i}({h2}, {h3});\n"
                )
            elif branch == 2:
                text = (
                    f"function ho_nest_{i}(p_x: number): number {{\n"
                    f"    {{\n"
                    f"        let p_x: number = {h1};\n"
                    f"        {{\n"
                    f"            const p_x: string = \"d{i}\";\n"
                    f"            var ho_hv_{i}: number = {h2} + {h3};\n"
                    f"            p_x;\n"
                    f"        }}\n"
                    f"        p_x;\n"
                    f"    }}\n"
                    f"    return ho_hv_{i} + p_x;\n"
                    f"}}\n"
                    f"ho_nest_{i}({h4});\n"
                )
            else:
                text = (
                    f"var ho_mv_{i}: number = {h1};\n"
                    f"var ho_mv_{i}: number = ho_mv_{i} + {h2};\n"
                    f"function ho_mf_{i}(q_val: number, q_tag: string): string {{\n"
                    f"    var q_val: number = q_val + ho_mv_{i};\n"
                    f"    {{\n"
                    f"        var q_val: number = q_val * 2;\n"
                    f"        var q_tag: string = q_tag + q_val;\n"
                    f"    }}\n"
                    f"    return q_tag;\n"
                    f"}}\n"
                    f"ho_mf_{i}({h3}, \"h{i}=\");\n"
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


def verify_with_tsc(files: list[tuple[str, Path, list[str]]]) -> tuple[bool, list[dict[str, Any]]]:
    """Run pinned tsc 7.1.2 --strict on (label, path, expected_codes) entries."""
    if not TSC_BIN.is_file():
        print(f"[FAIL] pinned tsc not found at {TSC_BIN} (run: cd tests && nub ci)")
        return False, []
    ver = subprocess.check_output([str(TSC_BIN), "--version"]).strip()
    if ver != b"Version 7.1.2":
        print(f"[FAIL] expected TypeScript 7.1.2, got {ver!r}")
        return False, []

    print(f"\n=== tsc 7.1.2 Verification ({len(files)} file(s)) ===")
    ok = True
    details: list[dict[str, Any]] = []
    for label, path, expected_codes in files:
        res = subprocess.run([str(TSC_BIN), *TSC_FLAGS, str(path)], capture_output=True, text=True)
        got_codes = sorted(set(re.findall(r": error (TS\d+):", res.stdout)))
        exp_sorted = sorted(expected_codes)
        want_rc = 2 if exp_sorted else 0
        passed = res.returncode == want_rc and not res.stderr and got_codes == exp_sorted
        if not passed:
            ok = False
            print(
                f"[FAIL] {label}: tsc rc={res.returncode} (want {want_rc}) "
                f"codes={got_codes} (want {exp_sorted})"
            )
            if res.stderr:
                print(f"       stderr={res.stderr.strip()!r}")
        else:
            desc = "OK" if not exp_sorted else ",".join(exp_sorted)
            print(f"[ OK ] {label} ({desc})")
        details.append(
            {
                "label": label,
                "ok": passed,
                "rc": res.returncode,
                "codes": got_codes,
                "expected_codes": exp_sorted,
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
        tsrs_path = Path(args.tsrs).expanduser() if args.tsrs else sb.REPO_ROOT / "build" / "tsrs-bind"
        if not tsrs_path.is_file() or not os.access(tsrs_path, os.X_OK):
            raise SystemExit(f"error: engine 'tsrs' not executable: {tsrs_path}")
        resolved = tsrs_path.resolve()
        return [sb.Engine(name="tsrs", path=resolved, sha256=sb.sha256_file(resolved))]

    defaults = [
        ("tsrs", args.tsrs, sb.REPO_ROOT / "build" / "tsrs-bind"),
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
            "error: missing/non-executable binder engine(s): "
            + ", ".join(missing)
            + " (pass --tsrs-only for a TSRS-only baseline, or explicit engine flags)"
        )
    if len(engines) < 2:
        raise SystemExit(
            "error: comparison requires at least 2 engines (pass --tsrs-only for a TSRS-only baseline)"
        )
    return engines


def collect_valid_entries(args: argparse.Namespace, manifest: dict[str, Any]) -> list[tuple[Path, str, bool]]:
    """Return list of (path, category, allow_empty_rows)."""
    entries: list[tuple[Path, str, bool]] = []
    valid_meta = manifest.get("valid", {})
    checker_meta = manifest.get("checker_only", {})
    fixture_conflicts = manifest.get("fixture_conflicts", {})

    if VALID_CORPUS_DIR.is_dir():
        for p in sorted(VALID_CORPUS_DIR.glob("*.ts")):
            allow_empty = bool(valid_meta.get(p.name, {}).get("allow_empty_rows", False))
            entries.append((p, "valid", allow_empty))

    if not args.skip_checker_only and CHECKER_ONLY_DIR.is_dir():
        for p in sorted(CHECKER_ONLY_DIR.glob("*.ts")):
            allow_empty = bool(checker_meta.get(p.name, {}).get("allow_empty_rows", False))
            entries.append((p, "checker_only", allow_empty))

    if not args.skip_fixtures and sb.DEFAULT_FIXTURES_DIR.is_dir():
        for p in sorted(sb.DEFAULT_FIXTURES_DIR.glob("*.ts")):
            if p.name in fixture_conflicts:
                continue
            entries.append((p, "fixture", False))

    if not args.skip_parser_corpus and PARSER_CORPUS_DIR.is_dir():
        for p in sorted(PARSER_CORPUS_DIR.glob("*.ts")):
            allow_empty = p.name in ("empty.ts", "comments_only.ts")
            entries.append((p, "parser_corpus", allow_empty))

    for extra in args.extra_corpus:
        p = Path(extra).expanduser()
        if not p.is_file():
            raise SystemExit(f"error: --extra-corpus file not found: {p}")
        entries.append((p.resolve(), "extra", False))
    return entries


def collect_conflict_entries(
    args: argparse.Namespace,
    manifest: dict[str, Any],
) -> list[tuple[Path, list[str] | None]]:
    """Return list of (path, expected_binder_diags) for all expected binder conflicts."""
    entries: list[tuple[Path, list[str] | None]] = []
    conflict_meta = manifest.get("conflicts", {})
    fixture_conflicts = manifest.get("fixture_conflicts", {})

    if not args.skip_conflicts and CONFLICTS_DIR.is_dir():
        for p in sorted(CONFLICTS_DIR.glob("*.ts")):
            exp = conflict_meta.get(p.name, {}).get("binder_diags")
            entries.append((p, list(exp) if exp is not None else None))

    if not args.skip_fixtures and fixture_conflicts:
        for fname in sorted(fixture_conflicts):
            p = sb.DEFAULT_FIXTURES_DIR / fname
            if not p.is_file():
                raise SystemExit(f"error: manifest fixture_conflicts entry not found: {p}")
            exp = fixture_conflicts[fname].get("binder_diags")
            if exp is None:
                raise SystemExit(f"error: manifest fixture_conflicts.{fname} missing binder_diags")
            entries.append((p, list(exp)))
    return entries


def check_bind_time_run(
    launcher: sb.Launcher,
    eng: sb.Engine,
    path: Path,
    repeats: int,
    expected: tuple[int, int],
) -> tuple[sb.RunResult, int]:
    res = launcher.run(eng.path, engine_args(eng, path, repeats, bind_time=True))
    if res.exit_code != 0:
        raise RuntimeError(
            f"--bind-time exit={res.exit_code} stderr={res.stderr.decode(errors='replace').strip()!r}"
        )
    got = parse_summary_strict(res.stdout)
    if got != expected:
        raise RuntimeError(f"--bind-time stdout mismatch: expected={expected} got={got}")
    bind_ns = parse_bind_ns(res.stderr, res.wall_ns)
    return res, bind_ns


def run_differential(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    ref_engine: sb.Engine,
    valid_entries: list[tuple[Path, str, bool]],
    conflict_entries: list[tuple[Path, list[str] | None]],
    invalid_files: list[Path],
    *,
    check_bind_time: bool = False,
) -> tuple[bool, dict[str, Any]]:
    print(
        f"\n=== Binder Differential Check ({len(valid_entries)} valid/checker-only, "
        f"{len(conflict_entries)} conflicts, {len(invalid_files)} syntax-invalid, "
        f"reference={ref_engine.name}, bind_time_smoke={check_bind_time}) ==="
    )
    ok = True
    valid_details: list[dict[str, Any]] = []

    for path, category, allow_empty in valid_entries:
        src_bytes = path.read_bytes()
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        ref_res = launcher.run(ref_engine.path, engine_args(ref_engine, path, 0))
        if ref_res.exit_code != 0 or ref_res.stderr:
            err = ref_res.stderr.decode(errors="replace").strip()
            print(
                f"[FAIL] {rel}: {ref_engine.name} dump exit={ref_res.exit_code} "
                f"stderr={err!r}"
            )
            ok = False
            valid_details.append({"file": str(rel), "category": category, "ok": False, "error": err})
            continue

        try:
            ref_rows = parse_bind_dump(ref_res.stdout, src_bytes, allow_empty=allow_empty)
        except ValueError as exc:
            print(f"[FAIL] {rel}: invalid bind dump from {ref_engine.name}: {exc}")
            ok = False
            valid_details.append({"file": str(rel), "category": category, "ok": False, "error": str(exc)})
            continue

        exp1 = compute_bind_checksum(ref_rows, 1)
        exp3 = compute_bind_checksum(ref_rows, 3)

        file_ok = True
        file_rec: dict[str, Any] = {
            "file": str(rel),
            "category": category,
            "bytes": len(src_bytes),
            "rows": len(ref_rows),
            "checksum_r1": exp1[1],
            "checksum_r3": exp3[1],
            "engines": {},
        }

        for eng in engines:
            eng_err: str | None = None
            if eng.name != ref_engine.name:
                dump_res = launcher.run(eng.path, engine_args(eng, path, 0))
                if dump_res.exit_code != 0:
                    eng_err = f"dump exit={dump_res.exit_code}: {dump_res.stderr.decode(errors='replace').strip()}"
                elif dump_res.stderr:
                    eng_err = f"dump unexpected stderr: {dump_res.stderr.decode(errors='replace').strip()!r}"
                elif dump_res.stdout != ref_res.stdout:
                    eng_err = f"dump mismatch ({first_dump_diff(ref_res.stdout, dump_res.stdout, src_bytes)})"

            if eng_err is None:
                for rep, exp in ((1, exp1), (3, exp3)):
                    chk_res = launcher.run(eng.path, engine_args(eng, path, rep))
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
                        got = parse_summary_strict(chk_res.stdout)
                    except ValueError as exc:
                        eng_err = f"repeats={rep} bad output: {exc}"
                        break
                    if got != exp:
                        eng_err = f"repeats={rep} checksum mismatch: expected={exp} got={got}"
                        break

            if eng_err is None and check_bind_time:
                for rep, exp in ((1, exp1), (3, exp3)):
                    try:
                        check_bind_time_run(launcher, eng, path, rep, exp)
                    except (RuntimeError, ValueError) as exc:
                        eng_err = f"bind-time r={rep}: {exc}"
                        break

            if eng_err is None:
                file_rec["engines"][eng.name] = "ok"
            else:
                file_ok = False
                ok = False
                file_rec["engines"][eng.name] = eng_err
                print(f"[FAIL] {rel} [{eng.name}]: {eng_err}")

        if file_ok:
            print(f"[ OK ] {rel} ({category}, {len(ref_rows)} rows, c1={exp1[1]}, c3={exp3[1]})")
        file_rec["ok"] = file_ok
        valid_details.append(file_rec)

    conflict_details: list[dict[str, Any]] = []
    for path, exp_diags in conflict_entries:
        src_bytes = path.read_bytes()
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        file_ok = True
        rec: dict[str, Any] = {"file": str(rel), "bytes": len(src_bytes), "engines": {}}
        ref_diags: list[str] | None = None

        # Run reference first so comparison order is deterministic.
        ordered_engines = [ref_engine] + [e for e in engines if e.name != ref_engine.name]
        for eng in ordered_engines:
            eng_err: str | None = None
            eng_diags: list[str] | None = None
            modes = [(0, "dump"), (3, "repeats=3")]
            if check_bind_time:
                modes.append((3, "bind-time=3"))
            for rep, label in modes:
                bt = label.startswith("bind-time")
                res = launcher.run(eng.path, engine_args(eng, path, rep, bind_time=bt))
                if res.exit_code != 1:
                    eng_err = f"{label}: expected exit=1, got exit={res.exit_code}"
                    break
                if res.stdout:
                    eng_err = f"{label}: expected empty stdout, got {len(res.stdout)} bytes"
                    break
                try:
                    diags = parse_bind_diagnostics(res.stderr, len(src_bytes))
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
                    if exp_diags is not None and eng_diags != exp_diags:
                        eng_err = f"manifest mismatch: expected={exp_diags!r} got={eng_diags!r}"
                elif ref_diags is not None and eng_diags != ref_diags:
                    eng_err = f"diagnostic mismatch vs {ref_engine.name}: ref={ref_diags!r} got={eng_diags!r}"

            if eng_err is not None:
                file_ok = False
                ok = False
                rec["engines"][eng.name] = eng_err
                print(f"[FAIL] {rel} [{eng.name}]: {eng_err}")
            else:
                rec["engines"][eng.name] = eng_diags

        if file_ok:
            print(f"[ OK ] {rel} (conflict: {ref_diags})")
        rec["ok"] = file_ok
        conflict_details.append(rec)

    invalid_details: list[dict[str, Any]] = []
    for path in invalid_files:
        rel = path.relative_to(sb.REPO_ROOT) if path.is_relative_to(sb.REPO_ROOT) else path
        file_ok = True
        rec = {"file": str(rel), "engines": {}}
        for eng in engines:
            eng_err: str | None = None
            modes = [(0, "dump"), (3, "repeats=3")]
            if check_bind_time:
                modes.append((3, "bind-time=3"))
            for rep, mode_label in modes:
                bt = mode_label.startswith("bind-time")
                res = launcher.run(eng.path, engine_args(eng, path, rep, bind_time=bt))
                eng_err = bp.check_controlled_rejection(res, mode_label)
                if eng_err is not None:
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

    v_pass = sum(1 for d in valid_details if d["ok"])
    c_pass = sum(1 for d in conflict_details if d["ok"])
    i_pass = sum(1 for d in invalid_details if d["ok"])
    print(
        f"Differential summary: {'PASS' if ok else 'FAIL'} "
        f"(valid/checker {v_pass}/{len(valid_details)}, "
        f"conflicts {c_pass}/{len(conflict_details)}, "
        f"syntax-invalid {i_pass}/{len(invalid_details)})"
    )
    return ok, {
        "reference": ref_engine.name,
        "ok": ok,
        "valid": valid_details,
        "conflicts": conflict_details,
        "invalid": invalid_details,
    }


def summarize_wall(trials: list[dict[str, Any]]) -> dict[str, Any]:
    walls_ms = [t["wall_ms"] for t in trials]
    cpu_ms = [t["cpu_ms"] for t in trials]
    user_ms = [t["user_ms"] for t in trials]
    sys_ms = [t["sys_ms"] for t in trials]
    mib_s = [t["mib_s"] for t in trials]
    mrow_s = [t["mrow_s"] for t in trials]
    ns_per_b = [t["ns_per_b"] for t in trials]
    ns_per_row = [t["ns_per_row"] for t in trials]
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
        "median_mrow_s": statistics.median(mrow_s),
        "iqr_mrow_s": sb.iqr(mrow_s),
        "median_ns_per_b": statistics.median(ns_per_b),
        "iqr_ns_per_b": sb.iqr(ns_per_b),
        "median_ns_per_row": statistics.median(ns_per_row),
        "iqr_ns_per_row": sb.iqr(ns_per_row),
        "median_rss_kib": statistics.median(rss_kib),
        "iqr_rss_kib": sb.iqr(rss_kib),
        "max_rss_kib": max(rss_kib),
    }


def summarize_bind_time(trials: list[dict[str, Any]]) -> dict[str, Any]:
    bind_ms = [t["bind_ms"] for t in trials]
    mib_s = [t["bind_mib_s"] for t in trials]
    mrow_s = [t["bind_mrow_s"] for t in trials]
    ns_per_b = [t["bind_ns_per_b"] for t in trials]
    ns_per_row = [t["bind_ns_per_row"] for t in trials]
    return {
        "trials": len(trials),
        "median_bind_ms": statistics.median(bind_ms),
        "iqr_bind_ms": sb.iqr(bind_ms),
        "min_bind_ms": min(bind_ms),
        "max_bind_ms": max(bind_ms),
        "median_bind_mib_s": statistics.median(mib_s),
        "iqr_bind_mib_s": sb.iqr(mib_s),
        "min_bind_mib_s": min(mib_s),
        "max_bind_mib_s": max(mib_s),
        "median_bind_mrow_s": statistics.median(mrow_s),
        "iqr_bind_mrow_s": sb.iqr(mrow_s),
        "median_bind_ns_per_b": statistics.median(ns_per_b),
        "iqr_bind_ns_per_b": sb.iqr(ns_per_b),
        "median_bind_ns_per_row": statistics.median(ns_per_row),
        "iqr_bind_ns_per_row": sb.iqr(ns_per_row),
    }


def calibrate_repeats(
    launcher: sb.Launcher,
    engines: list[sb.Engine],
    wpath: Path,
    base_repeats: int,
    min_wall_ms: float,
    max_repeats: int,
    bind_time: bool,
) -> int:
    """Scale repeats upward if the fastest engine finishes below `min_wall_ms`."""
    repeats = base_repeats
    for _ in range(4):
        fastest_ms = float("inf")
        for eng in engines:
            res = launcher.run(eng.path, engine_args(eng, wpath, repeats, bind_time=bind_time))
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
    bind_time = bool(args.bind_time)
    mode_label = "bind-time (bind-only monotonic ns)" if bind_time else "full wall (parse+bind+checksum)"
    print(
        f"\n=== Binder Benchmark [{mode_label}] "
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
                    launcher, engines, wpath, repeats, args.min_wall_ms, args.max_repeats, bind_time
                )

        src_bytes = wpath.read_bytes()
        w_ok = True
        dump_verified = False
        expected_r1: tuple[int, int] | None = None
        expected_r3: tuple[int, int] | None = None
        expected_rep: tuple[int, int] | None = None

        # Pre-timing exact 9-field bind dump comparison (non-empty required).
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
                rows = parse_bind_dump(ref_dump.stdout, src_bytes, allow_empty=False)
            except ValueError as exc:
                print(f"[FAIL] workload {wname} invalid dump [{ref_engine.name}]: {exc}")
                all_ok = False
                report.append({"name": wname, "ok": False, "bytes": wsize, "sha256": wsha})
                continue
            expected_r1 = compute_bind_checksum(rows, 1)
            expected_r3 = compute_bind_checksum(rows, 3)
            expected_rep = compute_bind_checksum(rows, repeats)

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
        for rep_chk, exp_ref_name in ((1, "r1"), (3, "r3")):
            exp_chk = expected_r1 if rep_chk == 1 else expected_r3
            for eng in engines:
                rr = launcher.run(eng.path, engine_args(eng, wpath, rep_chk, bind_time=bind_time))
                if rr.exit_code != 0:
                    print(
                        f"[FAIL] workload {wname} pre-check r={rep_chk} [{eng.name}]: "
                        f"exit={rr.exit_code} {rr.stderr.decode(errors='replace').strip()!r}"
                    )
                    w_ok = False
                    break
                try:
                    got = parse_summary_strict(rr.stdout)
                    if bind_time:
                        parse_bind_ns(rr.stderr, rr.wall_ns)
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
            rr = launcher.run(eng.path, engine_args(eng, wpath, repeats, bind_time=bind_time))
            if rr.exit_code != 0:
                print(
                    f"[FAIL] workload {wname} pre-check r={repeats} [{eng.name}]: "
                    f"exit={rr.exit_code} {rr.stderr.decode(errors='replace').strip()!r}"
                )
                w_ok = False
                break
            try:
                got = parse_summary_strict(rr.stdout)
                if bind_time:
                    parse_bind_ns(rr.stderr, rr.wall_ns)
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
                res = launcher.run(eng.path, engine_args(eng, wpath, repeats, bind_time=bind_time))
                if res.exit_code != 0:
                    print(f"[FAIL] workload {wname} warmup [{eng.name}]: exit={res.exit_code}")
                    w_ok = False
                    break
                try:
                    got = parse_summary_strict(res.stdout)
                    if bind_time:
                        parse_bind_ns(res.stderr, res.wall_ns)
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
                res = launcher.run(eng.path, engine_args(eng, wpath, repeats, bind_time=bind_time))
                if res.exit_code != 0:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: exit={res.exit_code}")
                    w_ok = False
                    break
                try:
                    got = parse_summary_strict(res.stdout)
                    bind_ns = parse_bind_ns(res.stderr, res.wall_ns) if bind_time else None
                    if not bind_time and res.stderr:
                        raise ValueError(f"unexpected stderr: {res.stderr!r}")
                except ValueError as exc:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: {exc}")
                    w_ok = False
                    break
                if got != expected_rep:
                    print(f"[FAIL] workload {wname} trial {t} [{eng.name}]: checksum mismatch")
                    w_ok = False
                    break

                if bind_time:
                    assert bind_ns is not None
                    bind_s = bind_ns / 1e9
                    by_engine[eng.name].append(
                        {
                            "trial": t,
                            "order_pos": order.index(eng),
                            "bind_ns": bind_ns,
                            "bind_ms": bind_ns / 1e6,
                            "bind_mib_s": (total_bytes / sb.MIB) / bind_s,
                            "bind_mrow_s": (got[0] / 1e6) / bind_s,
                            "bind_ns_per_b": bind_ns / total_bytes,
                            "bind_ns_per_row": bind_ns / got[0],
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
        if bind_time:
            summaries = {name: summarize_bind_time(trials) for name, trials in by_engine.items()}
            ref_ms = summaries[ref_engine.name]["median_bind_ms"]
            header = (
                f"  {'engine':<10} {'bind ms':>9} {'IQR':>7} {'Mrow/s':>8} {'IQR':>6} "
                f"{'MiB/s':>9} {'ns/B':>7} {'ns/row':>8} {'vs ref':>8}"
            )
            print(header)
            print("  " + "-" * (len(header) - 2))
            for eng in engines:
                s = summaries[eng.name]
                speedup = (ref_ms / s["median_bind_ms"]) if s["median_bind_ms"] > 0 else 0.0
                print(
                    f"  {eng.name:<10} {s['median_bind_ms']:>9.2f} {s['iqr_bind_ms']:>7.2f} "
                    f"{s['median_bind_mrow_s']:>8.2f} {s['iqr_bind_mrow_s']:>6.2f} "
                    f"{s['median_bind_mib_s']:>9.1f} {s['median_bind_ns_per_b']:>7.2f} "
                    f"{s['median_bind_ns_per_row']:>8.1f} {speedup:>7.2f}x"
                )
        else:
            summaries = {name: summarize_wall(trials) for name, trials in by_engine.items()}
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
                "mode": "bind_time" if bind_time else "wall",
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
    """Pure unit self-test for validators, checksum math, diagnostics, and generators."""
    # 1. Dump validation + independent checksum (fast modular vs naive loop).
    src = b"var x: number = 1;\nvar x: number = 2;\n"
    dump = (
        b"261 4 5 307 0 38 1 4 2\n"
        b"261 23 24 307 0 38 1 4 2\n"
    )
    rows = parse_bind_dump(dump, src)
    assert len(rows) == 2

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
        assert compute_bind_checksum(rows, rep) == naive_checksum(rows, rep)

    # 2. Reject invalid dumps.
    bad_dumps = [
        (b"", False),
        (b"261 4 5 307 0 38 1 4 2", False),  # missing trailing LF
        (b"261 4 5 307 0 38 1 4 2\r\n", False),  # CR
        (b"261 4 5 307 0 38 1 4\n", False),  # 8 fields
        (b"261 -4 5 307 0 38 1 4 2\n", False),  # negative
        (b"999 4 5 307 0 38 1 4 2\n", False),  # bad decl kind
        (b"261 4 5 999 0 38 1 4 2\n", False),  # bad scope kind
        (b"261 4 5 307 0 38 1 4 2\n", False),  # wrong group count (1 row claims 2)
        (b"261 4 5 307 0 38 1 23 2\n261 23 24 307 0 38 1 23 2\n", False),  # wrong first_name_pos
        (b"261 4 5 307 0 38 2 4 2\n261 23 24 307 0 38 1 4 2\n", False),  # inconsistent flags
    ]
    for bad, allow_empty in bad_dumps:
        try:
            parse_bind_dump(bad, src, allow_empty=allow_empty)
            raise AssertionError(f"expected parse_bind_dump to reject {bad!r}")
        except ValueError:
            pass
    assert parse_bind_dump(b"", b"", allow_empty=True) == []

    # 2b. Legitimate value+type merged rows (both declaration orders) and invalid combos.
    valid_type_merges = [
        # const then type
        (b"const x = 1;\ntype x = number;\n", b"261 5 7 307 0 30 524290 5 2\n"),
        # type then const (first_name_pos precedes printed value row)
        (b"type x = number;\nconst x = 1;\n", b"261 22 24 307 0 30 524290 4 2\n"),
        # var then interface
        (b"var x = 1;\ninterface x { a: number; }\n", b"261 3 5 307 0 38 65 3 2\n"),
        # interface then var
        (b"interface x { a: number; }\nvar x = 1;\n", b"261 30 32 307 0 38 65 9 2\n"),
        # function then interface / interface then function
        (b"function f() { return 1; }\ninterface f { a: number; }\n", b"263 8 10 307 0 54 80 8 2\n"),
        (b"interface f { a: number; }\nfunction f() { return 1; }\n", b"263 35 37 307 0 54 80 35 2\n"),
        # function then type / type then function
        (b"function f() { return 1; }\ntype f = number;\n", b"263 8 10 307 0 44 524304 8 2\n"),
        (b"type f = number;\nfunction f() { return 1; }\n", b"263 25 27 307 0 44 524304 25 2\n"),
        # parameter merged with local type or interface
        (b"function f(x: number) { type x = string; }\n", b"263 8 10 307 0 43 16 8 1\n170 11 12 263 0 42 524289 11 2\n"),
        (b"function f(x: number) { var x = 1; interface x { a: number; } }\n", b"263 8 10 307 0 64 16 8 1\n170 11 12 263 0 63 65 11 3\n261 27 29 263 0 63 65 11 3\n"),
        # merged var + interface (count 3 > 2 printed rows)
        (b"var x = 1;\nvar x = 2;\ninterface x { a: number; }\n", b"261 3 5 307 0 49 65 3 3\n261 14 16 307 0 49 65 3 3\n"),
    ]
    for merge_src, merge_dump in valid_type_merges:
        parse_bind_dump(merge_dump, merge_src)

    bad_type_merges = [
        # TypeAlias | Interface together (bogus combined type flags)
        (b"const x = 1;\ntype x = number;\n", b"261 5 7 307 0 30 524354 5 2\n"),
        # Interface or TypeAlias without value bit
        (b"const x = 1;\ntype x = number;\n", b"261 5 7 307 0 30 64 5 2\n"),
        (b"const x = 1;\ntype x = number;\n", b"261 5 7 307 0 30 524288 5 2\n"),
        # Wrong value flag for declaration kind + valid type flag
        (b"function f() { return 1; }\ntype f = number;\n", b"263 8 10 307 0 44 524290 8 2\n"),
        (b"function f(x: number) { type x = string; }\n", b"263 8 10 307 0 43 16 8 1\n170 11 12 263 0 42 524290 11 2\n"),
        # Unknown extra bit
        (b"const x = 1;\ntype x = number;\n", b"261 5 7 307 0 30 1572866 5 2\n"),
        # Incorrect count: type-merged symbol claims only printed count (1 instead of 2)
        (b"const x = 1;\ntype x = number;\n", b"261 5 7 307 0 30 524290 5 1\n"),
        # Incorrect count on 2 printed var rows + interface (claims 2 instead of 3)
        (b"var x = 1;\nvar x = 2;\ninterface x { a: number; }\n", b"261 3 5 307 0 49 65 3 2\n261 14 16 307 0 49 65 3 2\n"),
        # first_name_pos after first printed value row
        (b"const x = 1;\ntype x = number;\n", b"261 5 7 307 0 30 524290 10 2\n"),
        # first_name_pos outside scope
        (b"function f(x: number) { type x = string; }\n", b"263 8 10 307 0 43 16 8 1\n170 11 12 263 5 42 524289 2 2\n"),
        # Non-type-merged row cannot claim extra count
        (b"const x = 1;\n", b"261 5 7 307 0 13 2 5 2\n"),
    ]
    for merge_src, merge_dump in bad_type_merges:
        try:
            parse_bind_dump(merge_dump, merge_src)
            raise AssertionError(f"expected parse_bind_dump to reject {merge_dump!r}")
        except ValueError:
            pass

    # 3. Summary strict parser.
    assert parse_summary_strict(b"123 456\n") == (123, 456)
    for bad_s in (b"123 456", b"123 456\r\n", b"123 456\n789\n", b"-1 2\n", b"1  2\n", b"1\n"):
        try:
            parse_summary_strict(bad_s)
            raise AssertionError(f"expected parse_summary_strict to reject {bad_s!r}")
        except ValueError:
            pass

    # 4. --bind-time stderr parser.
    assert parse_bind_ns(b"bind_ns 12345\n", 20000) == 12345
    for bad_bt, wall in (
        (b"", 20000),
        (b"bind_ns 0\n", 20000),
        (b"bind_ns 01\n", 20000),
        (b"bind_ns 123", 20000),
        (b"bind_ns 123\r\n", 20000),
        (b"bind_ns 123\nextra\n", 20000),
        (b"bind_ns 20000\n", 20000),
        (b"bind_ns 25000\n", 20000),
        (b"bind_ns -5\n", 20000),
        (b"bind_ns abc\n", 20000),
        (f"bind_ns {U64_MAX + 1}\n".encode(), U64_MAX + 100),
    ):
        try:
            parse_bind_ns(bad_bt, wall)
            raise AssertionError(f"expected parse_bind_ns to reject {bad_bt!r} (wall={wall})")
        except ValueError:
            pass

    # 5. Bind diagnostic parser.
    assert parse_bind_diagnostics(b"TS2300 23 1\nTS2300 4 1\n", 38) == ["TS2300 23 1", "TS2300 4 1"]
    for bad_d in (b"", b"TS2300 4 1", b"TS2300 4 1\r\n", b"TS2300 35 10\n", b"panicked TS2300 4 1\n"):
        try:
            parse_bind_diagnostics(bad_d, 38)
            raise AssertionError(f"expected parse_bind_diagnostics to reject {bad_d!r}")
        except ValueError:
            pass

    # 6. Trivia stripping.
    trivia_src = b"/* block */ // line\n  foo"
    assert strip_leading_trivia(trivia_src, 0, len(trivia_src)) == b"foo"

    # 7. Workload generation determinism and non-emptiness.
    for name in ALL_WORKLOADS:
        w1 = generate_workload_bytes(name)
        w2 = generate_workload_bytes(name)
        assert w1 == w2 and len(w1) >= 256 * 1024
        assert b"\r" not in w1

    print(f"Self-test PASS ({len(ALL_WORKLOADS)} workload generators, validators, checksums, --bind-time parser)")
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Differential binder checker and benchmark runner for TsRT/TSRS binders."
    )
    p.add_argument("--tsrs", help="TSRS reference binder executable (default: build/tsrs-bind)")
    p.add_argument("--rattle", help="Native Rattle binder executable (default: build/rts-o3)")
    p.add_argument("--host", help="Host rustc -O binder executable (default: build/rts-host)")
    p.add_argument(
        "--tsrs-only",
        action="store_true",
        help="Explicitly run only the TSRS reference (required when not comparing >= 2 engines)",
    )
    p.add_argument(
        "--engine",
        action="append",
        default=[],
        help="Additional binder executable as NAME=PATH (repeatable)",
    )
    p.add_argument("--reference", help="Reference engine name (default: tsrs if present, else first)")
    p.add_argument("--self-test", action="store_true", help="Run pure Python unit self-tests and exit")
    p.add_argument("--diff-only", action="store_true", help="Run binder differential checks only")
    p.add_argument(
        "--bench-only",
        action="store_true",
        help="Skip corpus diff checks (workload dumps/checksums still verified before timing)",
    )
    p.add_argument(
        "--bind-time",
        action="store_true",
        help="Opt-in phase timing via EXE --bind-time FILE.ts REPEATS (stderr bind_ns)",
    )
    p.add_argument(
        "--verify-tsc",
        action="store_true",
        help="Verify corpus manifest and generated workloads with pinned tsc 7.1.2 --strict",
    )
    p.add_argument("--skip-fixtures", action="store_true", help="Skip tests/fixtures/*.ts in diff check")
    p.add_argument("--skip-parser-corpus", action="store_true", help="Skip bench/parser-corpus/*.ts")
    p.add_argument("--skip-checker-only", action="store_true", help="Skip bench/binder-corpus/checker-only/*.ts")
    p.add_argument("--skip-conflicts", action="store_true", help="Skip bench/binder-corpus/conflicts/*.ts")
    p.add_argument("--skip-invalid", action="store_true", help="Skip bench/parser-corpus/invalid/*.ts")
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
        help="Max workload file size (MiB) for pre-timing full bind dump comparison (default: 4.0)",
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

    workload_names = [w.strip() for w in args.workloads.split(",") if w.strip()]
    unknown = [w for w in workload_names if w not in ALL_WORKLOADS]
    if unknown:
        raise SystemExit(f"error: unknown workload(s): {unknown}; valid: {list(ALL_WORKLOADS)}")

    manifest = load_manifest()
    overall_ok = True
    json_data: dict[str, Any] = {
        "mode": "bind_time" if args.bind_time else "bind",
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
    if not args.diff_only or args.verify_tsc:
        workloads = ensure_workloads(Path(args.workload_dir).expanduser(), workload_names)

    if args.verify_tsc:
        tsc_items: list[tuple[str, Path, list[str]]] = []
        for group, dirname in (
            ("valid", VALID_CORPUS_DIR),
            ("checker_only", CHECKER_ONLY_DIR),
            ("conflicts", CONFLICTS_DIR),
            ("fixture_conflicts", sb.DEFAULT_FIXTURES_DIR),
        ):
            if group == "fixture_conflicts" and args.skip_fixtures:
                continue
            for fname, meta in sorted(manifest.get(group, {}).items()):
                tsc_items.append((f"{group}/{fname}", dirname / fname, list(meta.get("tsc_codes", []))))
        for wname, wpath, _wsize, _wsha in workloads:
            tsc_items.append((f"workload/{wname}.ts", wpath, []))
        tsc_ok, tsc_details = verify_with_tsc(tsc_items)
        overall_ok = overall_ok and tsc_ok
        json_data["tsc_verification"] = {"ok": tsc_ok, "files": tsc_details}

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

    print(f"Environment: {platform.platform()} | cpu={sb.cpu_model()} | pinned_cpu={pinned_cpu}")
    for eng in engines:
        print(f"Engine: {eng.name:<8} -> {eng.path} (sha256={eng.sha256[:12]})")

    with tempfile.TemporaryDirectory(prefix="tsrt-bind-bench-") as tmp_s:
        launcher = sb.Launcher(use_shim=not args.no_shim, temp_dir=Path(tmp_s))
        json_data["env"]["rss_source"] = launcher.rss_source
        if launcher.rss_source != "c_wait4_shim":
            print(
                "[note] using Python posix_spawn+wait4 fallback; peak RSS may be floored "
                "by parent Python RSS"
            )

        if not args.bench_only:
            valid_entries = collect_valid_entries(args, manifest)
            conflict_entries = collect_conflict_entries(args, manifest)
            invalid_files = (
                []
                if args.skip_invalid or not INVALID_CORPUS_DIR.is_dir()
                else sorted(INVALID_CORPUS_DIR.glob("*.ts"))
            )
            diff_ok, diff_report = run_differential(
                launcher,
                engines,
                ref_engine,
                valid_entries,
                conflict_entries,
                invalid_files,
                check_bind_time=args.bind_time,
            )
            overall_ok = overall_ok and diff_ok
            json_data["differential"] = diff_report

        if not args.diff_only:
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
