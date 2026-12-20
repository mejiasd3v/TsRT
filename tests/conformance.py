#!/usr/bin/env python3
"""Reproducible compatibility report against pinned TypeScript 7.1.2 conformance sources.

Pure Python stdlib. Reuses helpers from bench/bench_emitter.py and
bench/bench_checker.py. Never executes upstream scripts or emitted JS: each
eligible .ts file is compiled in isolation by live pinned `tsc 7.1.2` and the
target TsRT binary with per-file timeouts.

Results are explicitly **strict ES2026 comparisons on upstream sources**
(using tests/differential.py's exact flags), NOT upstream baseline-test pass
rates. Incompatible directives, multi-file units, and unsupported syntax are
always counted and displayed explicitly rather than silently dropped.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
BENCH_DIR = REPO_ROOT / "bench"
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

import bench_checker as bc  # noqa: E402
import bench_emitter as be  # noqa: E402
import bench_parser as bp  # noqa: E402

UPSTREAM_REPO = "https://github.com/microsoft/TypeScript.git"
UPSTREAM_TAG = "v7.1.2"
UPSTREAM_COMMIT = "715a8bf8d11b6ffac48be74167ea8caefa09e7a7"
CONFORMANCE_SUBPATH = Path("tsc/testdata/tests/cases/conformance")

DEFAULT_UPSTREAM_DIR = REPO_ROOT / "build" / "emitter-harness" / "conformance" / "ts-ref"
DEFAULT_OUT_DIR = REPO_ROOT / "build" / "emitter-harness" / "conformance"
DEFAULT_STRUCTURAL_UPSTREAM_DIR = REPO_ROOT / "build" / "coverage" / "conformance" / "ts-ref"
DEFAULT_STRUCTURAL_OUT_DIR = REPO_ROOT / "build" / "coverage" / "conformance"
DEFAULT_COMBINED_OUT_DIR = REPO_ROOT / "build" / "next" / "conformance"
DEFAULT_COMBINED_UPSTREAM_DIR = DEFAULT_COMBINED_OUT_DIR / "ts-ref"
DEFAULT_MEMBERS_OUT_DIR = REPO_ROOT / "build" / "members" / "conformance"
DEFAULT_MEMBERS_UPSTREAM_DIR = DEFAULT_MEMBERS_OUT_DIR / "ts-ref"
DEFAULT_COMPILER = REPO_ROOT / "build" / "rts-o3"

# Deterministic emitter-relevant sparse checkout patterns (non-cone).
FEATURE_PATTERNS: tuple[str, ...] = (
    "/tsc/testdata/tests/cases/conformance/simpleTest.ts",
    "/tsc/testdata/tests/cases/conformance/statements/VariableStatements/",
    "/tsc/testdata/tests/cases/conformance/statements/returnStatements/",
    "/tsc/testdata/tests/cases/conformance/expressions/binaryOperators/additionOperator/",
    "/tsc/testdata/tests/cases/conformance/expressions/binaryOperators/arithmeticOperator/",
    "/tsc/testdata/tests/cases/conformance/expressions/binaryOperators/comparisonOperator/",
    "/tsc/testdata/tests/cases/conformance/expressions/unaryOperators/logicalNotOperator/",
    "/tsc/testdata/tests/cases/conformance/expressions/unaryOperators/negateOperator/",
    "/tsc/testdata/tests/cases/conformance/expressions/unaryOperators/plusOperator/",
    "/tsc/testdata/tests/cases/conformance/expressions/unaryOperators/bitwiseNotOperator/",
    "/tsc/testdata/tests/cases/conformance/functions/",
    "/tsc/testdata/tests/cases/conformance/types/primitives/",
    "/tsc/testdata/tests/cases/conformance/directives/",
    "/tsc/testdata/tests/cases/conformance/es2026/",
    "/tsc/testdata/tests/cases/conformance/scanner/",
)

# Opt-in structural coverage slice (interfaces, objects, arrays, aliases, access).
STRUCTURAL_PATTERNS: tuple[str, ...] = (
    "/tsc/testdata/tests/cases/conformance/interfaces/interfaceDeclarations/",
    "/tsc/testdata/tests/cases/conformance/expressions/arrayLiterals/",
    "/tsc/testdata/tests/cases/conformance/expressions/objectLiterals/",
    "/tsc/testdata/tests/cases/conformance/expressions/elementAccess/",
    "/tsc/testdata/tests/cases/conformance/expressions/propertyAccess/",
    "/tsc/testdata/tests/cases/conformance/types/objectTypeLiteral/propertySignatures/",
    "/tsc/testdata/tests/cases/conformance/types/objectTypeLiteral/objectTypeLiteralSyntax.ts",
    "/tsc/testdata/tests/cases/conformance/types/objectTypeLiteral/objectTypeLiteralSyntax2.ts",
    "/tsc/testdata/tests/cases/conformance/types/typeAliases/",
)

# Select complete upstream files by feature before running either compiler.
# The existing directive classifier determines eligibility for strict ES2026.
COMBINED_PATTERNS: tuple[str, ...] = tuple(
    f"/{CONFORMANCE_SUBPATH.as_posix()}/{case}"
    for case in (
        # Union members, discrimination, and array literal inference.
        "types/union/discriminatedUnionTypes1.ts",
        "types/union/unionTypeFromArrayLiteral.ts",
        "types/union/unionTypeMembers.ts",
        "types/union/unionTypeReduction.ts",
        # Optional interface and inline members, and member compatibility.
        "types/members/typesWithOptionalProperty.ts",
        "types/objectTypeLiteral/methodSignatures/objectTypesWithOptionalProperties.ts",
        "types/typeRelationships/comparable/optionalProperties01.ts",
        "expressions/binaryOperators/comparisonOperator/comparisonOperatorWithSubtypeObjectOnOptionalProperty.ts",
        # Branch refinement by typeof, null, and undefined.
        "expressions/typeGuards/nullOrUndefinedTypeGuardIsOrderIndependent.ts",
        "expressions/typeGuards/typeGuardOfFormTypeOfPrimitiveSubtype.ts",
        "expressions/typeGuards/typeGuardTypeOfUndefined.ts",
        "expressions/typeGuards/typeGuardsInIfStatement.ts",
        # Generic calls, inference, nested type arguments, and type aliases.
        "types/typeParameters/typeArgumentLists/callGenericFunctionWithIncorrectNumberOfTypeArguments.ts",
        "types/typeParameters/typeArgumentLists/callGenericFunctionWithZeroTypeArguments.ts",
        "types/typeRelationships/typeInference/genericCallWithObjectLiteralArgs.ts",
        "parser/ecmascript5/Generics/parserGenericsInVariableDeclaration1.ts",
        "types/typeAliases/genericTypeAliases.ts",
    )
)

# Complete conformance and compiler regression sources selected by feature.
MEMBERS_PATTERNS: tuple[str, ...] = tuple(
    f"/{CONFORMANCE_SUBPATH.parent.as_posix()}/{case}"
    for case in (
        # Contextual tuples, element access and fixed lengths.
        "conformance/types/tuple/contextualTypeWithTuple.ts",
        "conformance/types/tuple/indexerWithTuple.ts",
        "conformance/types/tuple/strictTupleLength.ts",
        "compiler/tupleTypeInference.ts",
        # Method signatures, optionality and calls.
        "conformance/types/objectTypeLiteral/methodSignatures/functionLiterals.ts",
        "conformance/types/objectTypeLiteral/methodSignatures/methodSignaturesWithOverloads.ts",
        "conformance/types/typeRelationships/typeInference/genericCallToOverloadedMethodWithOverloadedArguments.ts",
        "conformance/types/namedTypes/optionalMethods.ts",
        # Generic interface bases, including specialized and recursive bases.
        "conformance/interfaces/interfaceDeclarations/interfaceThatInheritsFromItself.ts",
        "conformance/types/typeAliases/genericTypeAliases.ts",
        "conformance/types/typeParameters/recurringTypeParamForContainerOfBase01.ts",
        "compiler/nonConflictingRecursiveBaseTypeMembers.ts",
        "compiler/recursiveInheritanceGeneric.ts",
        "compiler/inheritedGenericCallSignature.ts",
    )
)

SUITES: dict[str, tuple[tuple[str, ...], Path, Path]] = {
    "default": (FEATURE_PATTERNS, DEFAULT_UPSTREAM_DIR, DEFAULT_OUT_DIR),
    "structural": (STRUCTURAL_PATTERNS, DEFAULT_STRUCTURAL_UPSTREAM_DIR, DEFAULT_STRUCTURAL_OUT_DIR),
    "combined": (COMBINED_PATTERNS, DEFAULT_COMBINED_UPSTREAM_DIR, DEFAULT_COMBINED_OUT_DIR),
    "members": (MEMBERS_PATTERNS, DEFAULT_MEMBERS_UPSTREAM_DIR, DEFAULT_MEMBERS_OUT_DIR),
}

OPT_RE = re.compile(r"^//\s*@([0-9A-Za-z_]+)\s*:\s*(.*)$", re.MULTILINE)
REF_RE = re.compile(r"///\s*<\s*reference\b|require\s*\(", re.IGNORECASE)
MOD_RE = re.compile(r"^\s*(import|export)\b", re.MULTILINE)
UNSUPPORTED_MSG_RE = re.compile(r"^[1-9][0-9]*:[1-9][0-9]* unsupported: .+")
FEATURE_LABELS: dict[str, str] = {
    "simpleTest.ts": "Simple expression",
    "directives": "Comment directives",
    "es2026": "ES2026 library features",
    "expressions/binaryOperators/additionOperator": "Binary +",
    "expressions/binaryOperators/arithmeticOperator": "Binary arithmetic",
    "expressions/binaryOperators/comparisonOperator": "Binary comparison",
    "expressions/unaryOperators/bitwiseNotOperator": "Unary ~",
    "expressions/unaryOperators/logicalNotOperator": "Unary !",
    "expressions/unaryOperators/negateOperator": "Unary -",
    "expressions/unaryOperators/plusOperator": "Unary +",
    "functions": "Functions",
    "scanner": "Scanner (root)",
    "scanner/ecmascript3": "Scanner (ES3 literals)",
    "scanner/ecmascript5": "Scanner (ES5 tokens)",
    "statements/VariableStatements": "Variable statements",
    "statements/VariableStatements/usingDeclarations": "using declarations",
    "statements/returnStatements": "Return statements",
    "types/primitives/boolean": "Primitive: boolean",
    "types/primitives/enum": "Primitive: enum",
    "types/primitives/null": "Primitive: null",
    "types/primitives/number": "Primitive: number",
    "types/primitives/string": "Primitive: string",
    "types/primitives/stringLiteral": "Primitive: string literal",
    "types/primitives/undefined": "Primitive: undefined",
    "types/primitives/void": "Primitive: void",
    "interfaces/interfaceDeclarations": "Interface declarations",
    "expressions/typeGuards": "Type guards",
    "expressions/arrayLiterals": "Array literals",
    "expressions/objectLiterals": "Object literals",
    "expressions/elementAccess": "Element access",
    "expressions/propertyAccess": "Property access",
    "types/objectTypeLiteral": "Object type literal syntax",
    "types/objectTypeLiteral/propertySignatures": "Property signatures",
    "types/objectTypeLiteral/methodSignatures": "Optional object members and methods",
    "types/members": "Type members",
    "types/union": "Union types",
    "types/typeAliases": "Type aliases",
    "types/typeParameters/typeArgumentLists": "Generic call arguments",
    "types/typeRelationships/comparable": "Optional member compatibility",
    "types/typeRelationships/typeInference": "Generic inference",
    "parser/ecmascript5/Generics": "Generic type references",
}
RETARGET_OK = frozenset(("es2015", "es2022", "esnext", "es2026"))
INCOMPAT_OPTS = frozenset(
    (
        "noemit",
        "declaration",
        "allowjs",
        "checkjs",
        "experimentaldecorators",
        "importhelpers",
        "allowunreachablecode",
        "nounusedlocals",
        "nounusedparameters",
        "preserveconstenums",
        "isolatedmodules",
        "alwaysstrict",
        "module",
        "moduleresolution",
        "moduledetection",
        "jsx",
        "emitdecoratormetadata",
        "strictnullchecks",
        "noimplicitany",
        "noimplicitthis",
        "useunknownincatchvariables",
        "usedefineforclassfields",
    )
)


@dataclass(frozen=True)
class CaseMeta:
    relpath: str
    path: Path
    group: str
    size_bytes: int
    sha256: str
    directives: dict[str, str]
    status: str  # "eligible" or incompatible_* / non_ts / encoding_*
    directive_class: str  # "zero_directives", "target_only_retargeted", or status


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def feature_group(relpath: str) -> str:
    parts = relpath.split("/")
    if len(parts) == 1:
        return parts[0]
    dirs = parts[:-1]
    return "/".join(dirs[:3])


def fetch_upstream(upstream_dir: Path, patterns: tuple[str, ...] = FEATURE_PATTERNS) -> None:
    """Shallow blob-filtered non-cone sparse checkout of pinned TypeScript 7.1.2."""
    if upstream_dir.exists() and (upstream_dir / ".git").is_dir():
        head = subprocess.check_output(
            ["git", "-C", str(upstream_dir), "rev-parse", "HEAD"], text=True
        ).strip()
        if head == UPSTREAM_COMMIT:
            return
        raise SystemExit(
            f"error: existing upstream checkout at {upstream_dir} is at {head}, "
            f"expected {UPSTREAM_COMMIT}"
        )
    upstream_dir.mkdir(parents=True, exist_ok=True)
    cmds = [
        ["git", "-C", str(upstream_dir), "init", "-q"],
        ["git", "-C", str(upstream_dir), "remote", "add", "origin", UPSTREAM_REPO],
        ["git", "-C", str(upstream_dir), "config", "core.sparseCheckout", "true"],
        ["git", "-C", str(upstream_dir), "config", "core.sparseCheckoutCone", "false"],
        [
            "git",
            "-C",
            str(upstream_dir),
            "sparse-checkout",
            "set",
            "--no-cone",
            *patterns,
        ],
        [
            "git",
            "-C",
            str(upstream_dir),
            "fetch",
            "--depth",
            "1",
            "--filter=blob:none",
            "origin",
            UPSTREAM_COMMIT,
        ],
        ["git", "-C", str(upstream_dir), "checkout", "--detach", "FETCH_HEAD"],
    ]
    for cmd in cmds:
        subprocess.check_call(cmd)


def classify_case(path: Path, conformance_root: Path, *, strict_no_directives: bool) -> CaseMeta:
    rel = path.relative_to(conformance_root).as_posix()
    group = feature_group(rel)
    raw = path.read_bytes()
    digest = sha256_bytes(raw)
    if path.suffix != ".ts":
        return CaseMeta(rel, path, group, len(raw), digest, {}, f"non_ts_{path.suffix.lstrip('.') or 'none'}", "non_ts")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return CaseMeta(rel, path, group, len(raw), digest, {}, "incompatible_utf16", "incompatible_utf16")
    payload = raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        return CaseMeta(rel, path, group, len(raw), digest, {}, "incompatible_invalid_utf8", "incompatible_invalid_utf8")

    directives: dict[str, str] = {}
    for m in OPT_RE.finditer(text):
        key = m.group(1).lower()
        val = m.group(2).strip().lower()
        directives[key] = val

    if "filename" in directives or "symlink" in directives:
        return CaseMeta(rel, path, group, len(raw), digest, directives, "incompatible_multifile", "incompatible_multifile")
    if REF_RE.search(text):
        return CaseMeta(rel, path, group, len(raw), digest, directives, "incompatible_ref_or_require", "incompatible_ref_or_require")
    if MOD_RE.search(text):
        return CaseMeta(rel, path, group, len(raw), digest, directives, "incompatible_module_syntax", "incompatible_module_syntax")

    if not directives:
        return CaseMeta(rel, path, group, len(raw), digest, directives, "eligible", "zero_directives")

    if strict_no_directives:
        return CaseMeta(rel, path, group, len(raw), digest, directives, "incompatible_directive", "incompatible_directive")
    if directives.get("strict") == "false":
        return CaseMeta(rel, path, group, len(raw), digest, directives, "incompatible_strict_false", "incompatible_strict_false")
    if any(k in INCOMPAT_OPTS for k in directives):
        return CaseMeta(rel, path, group, len(raw), digest, directives, "incompatible_emit_or_checker_opt", "incompatible_emit_or_checker_opt")
    if "lib" in directives:
        return CaseMeta(rel, path, group, len(raw), digest, directives, "incompatible_custom_lib", "incompatible_custom_lib")
    if set(directives.keys()) == {"target"} and directives["target"] in RETARGET_OK:
        return CaseMeta(rel, path, group, len(raw), digest, directives, "eligible", "target_only_retargeted")
    return CaseMeta(rel, path, group, len(raw), digest, directives, "incompatible_other_directive", "incompatible_other_directive")


def select_eligible_cases(eligible: list[CaseMeta], max_eligible: int) -> tuple[list[CaseMeta], list[CaseMeta]]:
    """Deterministically select up to `max_eligible` cases round-robin across groups.

    Always keeps `zero_directives` cases first, then rotates evenly across
    sorted feature groups without ever looking at compiler outcomes.
    """
    if max_eligible <= 0 or len(eligible) <= max_eligible:
        return sorted(eligible, key=lambda c: (c.directive_class != "zero_directives", c.group, c.relpath)), []

    zero = sorted((c for c in eligible if c.directive_class == "zero_directives"), key=lambda c: c.relpath)
    selected: list[CaseMeta] = zero[:max_eligible]
    overflow: list[CaseMeta] = zero[max_eligible:]

    by_group: dict[str, list[CaseMeta]] = defaultdict(list)
    for c in eligible:
        if c.directive_class != "zero_directives":
            by_group[c.group].append(c)
    for g in by_group:
        by_group[g].sort(key=lambda c: c.relpath)

    groups = sorted(by_group)
    idx = 0
    while len(selected) < max_eligible and any(by_group[g] for g in groups):
        g = groups[idx % len(groups)]
        if by_group[g]:
            selected.append(by_group[g].pop(0))
        idx += 1

    for g in groups:
        overflow.extend(by_group[g])
    return selected, sorted(overflow, key=lambda c: c.relpath)


def run_one_case(compiler: Path, case: CaseMeta, timeout_s: float) -> dict[str, Any]:
    """Compile one isolated upstream .ts input with tsc 7.1.2 and TsRT."""
    raw = case.path.read_bytes()
    with tempfile.TemporaryDirectory(prefix="tsrt-conf-") as iso_s:
        iso = Path(iso_s)
        src_path = iso / case.path.name
        src_path.write_bytes(raw)
        out_dir = iso / "out"
        out_dir.mkdir()

        # 1. Live pinned tsc 7.1.2 oracle (exact tests/differential.py flags).
        try:
            tsc_res = subprocess.run(
                [str(be.bb.TSC_BIN), *be.TSC_EMIT_FLAGS, "--outDir", str(out_dir), str(src_path)],
                cwd=iso,
                capture_output=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired:
            return {
                "file": case.relpath,
                "group": case.group,
                "directive_class": case.directive_class,
                "directives": case.directives,
                "outcome": "timeout_tsc",
            }

        js_path = out_dir / src_path.with_suffix(".js").name
        want_js = js_path.read_bytes() if js_path.is_file() else b""
        keys: list[tuple[int, int, int]] = []
        seen: set[tuple[int, int, int]] = set()
        tsc_parse_err: str | None = None
        for line in tsc_res.stdout.decode("utf-8", errors="replace").splitlines():
            if keys and line.startswith("  "):
                continue
            m = be.TSC_LINE_RE.fullmatch(line)
            if not m:
                tsc_parse_err = f"unexpected tsc line: {line!r}"
                break
            row, col, code_s = m.groups()
            key = (int(row), int(col), int(code_s[2:]))
            if key not in seen:
                seen.add(key)
                keys.append(key)
        keys.sort()
        want_diags = [f"{row}:{col} TS{code}" for row, col, code in keys]

        if tsc_parse_err or tsc_res.stderr or tsc_res.returncode not in (0, 2) or not want_js:
            return {
                "file": case.relpath,
                "group": case.group,
                "directive_class": case.directive_class,
                "directives": case.directives,
                "outcome": "tsc_error",
                "detail": tsc_parse_err or f"rc={tsc_res.returncode} js={len(want_js)}B stderr={tsc_res.stderr.decode(errors='replace').strip()!r}",
            }

        # 2. Target TsRT binary in isolated cwd.
        try:
            got_res = subprocess.run(
                [str(compiler), str(src_path)],
                cwd=iso,
                capture_output=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired:
            return {
                "file": case.relpath,
                "group": case.group,
                "directive_class": case.directive_class,
                "directives": case.directives,
                "outcome": "timeout_tsrt",
                "tsc_rc": tsc_res.returncode,
                "tsc_diags": want_diags,
            }

    base: dict[str, Any] = {
        "file": case.relpath,
        "group": case.group,
        "directive_class": case.directive_class,
        "directives": case.directives,
        "size_bytes": case.size_bytes,
        "sha256": case.sha256[:12],
        "tsc_rc": tsc_res.returncode,
        "tsrt_rc": got_res.returncode,
        "tsc_js_bytes": len(want_js),
        "tsrt_js_bytes": len(got_res.stdout),
        "tsc_diags": want_diags,
    }

    if got_res.returncode < 0:
        base["outcome"] = "crash_or_invalid_exit"
        base["detail"] = f"signal={-got_res.returncode}"
        return base

    if got_res.returncode == 1:
        err_text = got_res.stderr.decode("utf-8", errors="replace").strip()
        first_line = err_text.splitlines()[0] if err_text else ""
        err_low = err_text.lower()
        has_bad_marker = any(marker in err_low for marker in bp.BAD_REJECT_MARKERS)
        if not got_res.stdout and first_line and not has_bad_marker and UNSUPPORTED_MSG_RE.match(first_line):
            base["outcome"] = "unsupported_exit1"
            base["detail"] = first_line[:160]
        elif not got_res.stdout and err_text:
            base["outcome"] = "exit1_non_unsupported"
            base["detail"] = first_line[:160]
        else:
            base["outcome"] = "crash_or_invalid_exit"
            base["detail"] = f"exit=1 stdout={len(got_res.stdout)}B stderr={err_text[:120]!r}"
        return base

    diffs: list[str] = []
    if got_res.returncode != tsc_res.returncode:
        diffs.append("exit_diff")
    if got_res.stdout != want_js:
        diffs.append("js_diff")
        base["js_diff"] = be.first_byte_diff(want_js, got_res.stdout)

    got_diags: list[str] = []
    diag_err: str | None = None
    if got_res.stderr:
        try:
            got_diags = be.parse_emit_diagnostics(got_res.stderr, raw)
        except ValueError as exc:
            diag_err = str(exc)
    if diag_err is not None or got_diags != want_diags:
        diffs.append("diag_diff")
        base["tsrt_diags"] = got_diags
        if diag_err is not None:
            base["diag_error"] = diag_err

    base["outcome"] = "pass" if not diffs else "+".join(diffs)
    return base


def render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Upstream TypeScript 7.1.2 Strict ES2026 Comparison Report")
    lines.append("")
    lines.append(
        "> **Scope note**: These are **strict ES2026 comparisons on pinned upstream "
        "TypeScript 7.1.2 sources** (using `tests/differential.py` flags), **NOT** "
        "upstream baseline-test pass rates and **NOT** an overall TypeScript "
        "compatibility claim. Unchanged (`zero_directives`) and retargeted "
        "(`target_only_retargeted`) cases are reported separately."
    )
    lines.append("")
    lines.append(f"- Upstream: `microsoft/TypeScript` `{report['upstream']['tag']}` (`{report['upstream']['commit']}`)")
    if report.get("suite") and report["suite"] != "default":
        lines.append(f"- Suite: `{report['suite']}`")
    upstream_root = report["upstream"].get("root", CONFORMANCE_SUBPATH.as_posix())
    lines.append(f"- Upstream root: `{upstream_root}`")
    lines.append(f"- Compiler: `{report['compiler']['path']}` (`sha256={report['compiler']['sha256']}`)")
    lines.append(f"- Repo HEAD: `{report['repo_head']}`")
    lines.append(f"- Flags: `{' '.join(report['flags'])}`")
    lines.append(f"- Selection: `max_eligible={report['max_eligible']}`, `strict_no_directives={report['strict_no_directives']}`, `timeout_s={report['timeout_s']}`")
    lines.append("- JS execution: none (inputs compiled only; emitted JS is never executed)")
    lines.append("")

    t = report["totals"]
    lines.append("## Totals")
    lines.append("")
    lines.append(
        f"- Scanned upstream files: **{t['scanned']}** "
        f"(eligible: **{t['eligible_total']}**, run: **{t['run']}**, "
        f"capped not run: **{t['capped_not_run']}**, excluded/incompatible: **{t['incompatible']}**)"
    )
    lines.append(
        "- Excluded/incompatible breakdown: "
        + ", ".join(f"`{k}`={v}" for k, v in sorted(t["by_incompatible_reason"].items()))
    )
    lines.append("")
    lines.append("## Outcomes by Directive Class (kept separate)")
    lines.append("")
    lines.append("| Directive class | Run | `pass` | `unsupported_exit1` | Diffs | `exit1_non_unsupported` | Other |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for dcls in ("zero_directives", "target_only_retargeted"):
        oc = t["by_directive_class_outcomes"].get(dcls, {})
        total_d = sum(oc.values())
        diffs = sum(v for k, v in oc.items() if "diff" in k)
        non_u = oc.get("exit1_non_unsupported", 0)
        other = total_d - oc.get("pass", 0) - oc.get("unsupported_exit1", 0) - diffs - non_u
        lines.append(
            f"| `{dcls}` | {total_d} | {oc.get('pass', 0)} | {oc.get('unsupported_exit1', 0)} | "
            f"{diffs} | {non_u} | {other} |"
        )
    lines.append("")

    lines.append("## Results by Feature Group")
    lines.append("")
    lines.append("| Feature | Upstream path | Scanned | Excluded | Run | `pass` | `unsupported_exit1` | Diffs | Non-unsup/Other |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for grp, gs in sorted(report["by_group"].items()):
        label = FEATURE_LABELS.get(grp, grp)
        diffs = sum(v for k, v in gs["outcomes"].items() if "diff" in k)
        other = gs["run"] - gs["outcomes"].get("pass", 0) - gs["outcomes"].get("unsupported_exit1", 0) - diffs
        lines.append(
            f"| {label} | `{grp}` | {gs['scanned']} | {gs['incompatible']} | {gs['run']} | "
            f"{gs['outcomes'].get('pass', 0)} | {gs['outcomes'].get('unsupported_exit1', 0)} | "
            f"{diffs} | {other} |"
        )
    lines.append("")

    hard_fails = [r for r in report["results"] if r["outcome"] not in ("pass", "unsupported_exit1")]
    if hard_fails:
        lines.append("## Semantic / Emit / Exit / Non-Unsupported Failures")
        lines.append("")
        lines.append("| File | Directive class | Outcome | Detail |")
        lines.append("| --- | --- | --- | --- |")
        for r in hard_fails:
            detail = r.get("detail") or r.get("js_diff") or r.get("diag_error") or (
                f"tsc={r.get('tsc_diags')} tsrt={r.get('tsrt_diags')}" if "diag_diff" in r["outcome"] else ""
            )
            detail_clean = str(detail).replace("|", "\\|")[:160]
            lines.append(f"| `{r['file']}` | `{r['directive_class']}` | `{r['outcome']}` | {detail_clean} |")
        lines.append("")

    unsup = [r for r in report["results"] if r["outcome"] == "unsupported_exit1"]
    if unsup:
        lines.append(f"## Explicit `unsupported_exit1` Rejections ({len(unsup)})")
        lines.append("")
        lines.append("| File | Directive class | Diagnostic |")
        lines.append("| --- | --- | --- |")
        for r in unsup:
            detail_clean = str(r.get("detail", "")).replace("|", "\\|")[:120]
            lines.append(f"| `{r['file']}` | `{r['directive_class']}` | {detail_clean} |")
        lines.append("")

    passes = [r for r in report["results"] if r["outcome"] == "pass"]
    if passes:
        lines.append(f"## Matching Cases (`pass`, {len(passes)})")
        lines.append("")
        for r in passes:
            lines.append(
                f"- `{r['file']}` (`{r['directive_class']}`, rc={r['tsc_rc']}, js={r['tsc_js_bytes']}B, diags={len(r['tsc_diags'])})"
            )
        lines.append("")
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--suite", choices=tuple(SUITES), default="default", help="Pinned sparse conformance slice (default: default)")
    p.add_argument("--compiler", type=Path, default=DEFAULT_COMPILER, help="Target TsRT executable (default: build/rts-o3)")
    p.add_argument("--upstream-dir", type=Path, default=None, help="Ignored dir for pinned TypeScript 7.1.2 sparse checkout")
    p.add_argument("--fetch", action="store_true", help="Run pinned shallow blob-filtered sparse checkout if missing")
    p.add_argument("--max-eligible", type=int, default=0, help="Optional cap on executed eligible cases (default: 0 = all eligible)")
    p.add_argument("--strict-no-directives", action="store_true", help="Only execute files with zero // @option directives")
    p.add_argument("--timeout", type=float, default=10.0, help="Per-file per-compiler timeout in seconds (default: 10.0)")
    p.add_argument("--json", type=Path, default=None, help="Output JSON report path")
    p.add_argument("--markdown", type=Path, default=None, help="Output Markdown dashboard path")
    return p


def main() -> int:
    args = build_arg_parser().parse_args()
    patterns, default_upstream, default_out = SUITES[args.suite]
    upstream_dir = args.upstream_dir if args.upstream_dir is not None else default_upstream
    json_path = args.json if args.json is not None else default_out / "report.json"
    markdown_path = args.markdown if args.markdown is not None else default_out / "REPORT.md"
    compiler = args.compiler.resolve()
    if not compiler.is_file():
        raise SystemExit(f"error: compiler binary not found: {compiler}")
    ok_tsc, err = bc.ensure_tsc_available()
    if not ok_tsc:
        raise SystemExit(f"error: {err}")

    if args.fetch:
        fetch_upstream(upstream_dir, patterns)
    case_subpath = CONFORMANCE_SUBPATH.parent if args.suite == "members" else CONFORMANCE_SUBPATH
    conformance_root = upstream_dir / case_subpath
    if not conformance_root.is_dir():
        raise SystemExit(
            f"error: conformance directory not found: {conformance_root} (pass --fetch to sparse-checkout pinned v7.1.2)"
        )

    if args.suite == "members":
        case_paths = sorted(upstream_dir / pattern.lstrip("/") for pattern in patterns)
        for path in case_paths:
            if not path.is_file():
                raise SystemExit(f"error: members case missing from pinned checkout: {path}")
    else:
        case_paths = sorted(p for p in conformance_root.rglob("*") if p.is_file())

    all_cases = [
        classify_case(p, conformance_root, strict_no_directives=args.strict_no_directives)
        for p in case_paths
    ]
    eligible = [c for c in all_cases if c.status == "eligible"]
    incompatible = [c for c in all_cases if c.status != "eligible"]
    selected, capped = select_eligible_cases(eligible, args.max_eligible)

    results = [run_one_case(compiler, c, args.timeout) for c in selected]

    by_outcome = Counter(r["outcome"] for r in results)
    by_dir_class = Counter(c.directive_class for c in selected)
    by_dir_class_outcomes: dict[str, Counter[str]] = defaultdict(Counter)
    for r in results:
        by_dir_class_outcomes[r["directive_class"]][r["outcome"]] += 1
    by_incompat = Counter(c.status for c in incompatible)
    group_map: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"scanned": 0, "incompatible": 0, "run": 0, "outcomes": Counter()}
    )
    for c in all_cases:
        group_map[c.group]["scanned"] += 1
        if c.status != "eligible":
            group_map[c.group]["incompatible"] += 1
    for r in results:
        g = group_map[r["group"]]
        g["run"] += 1
        g["outcomes"][r["outcome"]] += 1

    repo_head = subprocess.check_output(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True).strip()
    report: dict[str, Any] = {
        "kind": "strict_es2026_upstream_source_comparison",
        "not_baseline_pass_rate": True,
        "suite": args.suite,
        "upstream": {
            "repo": UPSTREAM_REPO,
            "tag": UPSTREAM_TAG,
            "commit": UPSTREAM_COMMIT,
            "patterns": list(patterns),
        },
        "repo_head": repo_head,
        "compiler": {"path": str(compiler), "sha256": sha256_file(compiler)},
        "flags": list(be.TSC_EMIT_FLAGS),
        "max_eligible": args.max_eligible,
        "strict_no_directives": args.strict_no_directives,
        "timeout_s": args.timeout,
        "totals": {
            "scanned": len(all_cases),
            "eligible_total": len(eligible),
            "run": len(results),
            "capped_not_run": len(capped),
            "incompatible": len(incompatible),
            "by_directive_class": dict(by_dir_class),
            "by_directive_class_outcomes": {
                k: dict(v) for k, v in sorted(by_dir_class_outcomes.items())
            },
            "by_outcome": dict(by_outcome),
            "by_incompatible_reason": dict(by_incompat),
        },
        "by_group": {
            g: {
                "scanned": v["scanned"],
                "incompatible": v["incompatible"],
                "run": v["run"],
                "outcomes": dict(v["outcomes"]),
            }
            for g, v in sorted(group_map.items())
        },
        "results": results,
        "capped_files": [c.relpath for c in capped],
        "incompatible_files": [
            {"file": c.relpath, "group": c.group, "reason": c.status, "directives": c.directives}
            for c in incompatible
        ],
    }
    if args.suite == "members":
        report["upstream"]["root"] = case_subpath.as_posix()

    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md = render_markdown(report)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(md, encoding="utf-8")
    print(md)
    print(f"Wrote {json_path} and {markdown_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
