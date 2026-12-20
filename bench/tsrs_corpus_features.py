#!/usr/bin/env python3
"""Count pinned TSRS AST kinds and structural features in Compiler-Unions."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess


TSRS_REVISION = "9551cbe0ec390411cd563b46068ea008ab336dfb"
PARSER_SHA256 = "cf6117ba23709b4ba993c24ecff86d60e6297d796c2d84f5d3b01535b0fb01b5"
SOURCE_MANIFEST_SHA256 = "7542aa4aacd754500839bb7cb274a4124eb5e74045a4589e4c31339c7ed8fa6d"

FEATURES = {
    "arrow and function expressions": {"ArrowFunction", "FunctionExpression"},
    "array and object destructuring": {"ArrayBindingPattern", "ObjectBindingPattern"},
    "assertions and non-null assertions": {"TypeAssertionExpression", "AsExpression", "NonNullExpression"},
    "break, continue and labels": {"BreakStatement", "ContinueStatement", "LabeledStatement"},
    "classes and class expressions": {"ClassDeclaration", "ClassExpression"},
    "computed property names": {"ComputedPropertyName"},
    "conditional expressions": {"ConditionalExpression"},
    "conditional, mapped, infer and indexed access types": {"ConditionalType", "MappedType", "InferType", "IndexedAccessType"},
    "enum declarations": {"EnumDeclaration"},
    "enum members": {"EnumMember"},
    "function and constructor types": {"FunctionType", "ConstructorType"},
    "getters and setters": {"GetAccessor", "SetAccessor"},
    "intersection types": {"IntersectionType"},
    "keyof and other type operators": {"TypeOperator"},
    "loops": {"ForStatement", "ForOfStatement", "ForInStatement", "WhileStatement", "DoStatement"},
    "new expressions": {"NewExpression"},
    "object spread and expression spread": {"SpreadAssignment", "SpreadElement"},
    "polymorphic this types": {"ThisType"},
    "regular expression literals": {"RegularExpressionLiteral"},
    "runtime this tokens": {"ThisKeyword"},
    "switch statements": {"SwitchStatement"},
    "template expressions and template literals": {"TemplateExpression", "NoSubstitutionTemplateLiteral", "TaggedTemplateExpression"},
    "throw and try statements": {"ThrowStatement", "TryStatement"},
    "type predicates and queries": {"TypePredicate", "TypeQuery"},
    "postfix updates": {"PostfixUnaryExpression"},
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def kinds(checkout):
    source = subprocess.check_output([
        "git", "-C", checkout, "show", f"{TSRS_REVISION}:crates/tsrs_ast/src/kind.rs",
    ])
    table = source.decode().split("pub enum Kind {", 1)[1].split("\n}", 1)[0]
    names = re.findall(r"^    (\w+),", table, re.MULTILINE)
    assert names[79] == "Identifier" and names[307] == "SourceFile", "unexpected TSRS kind layout"
    return names, sha(source)


def ast_rows(data, names):
    # A stack reconstructs direct parent/child links from the preorder stream.
    rows = []
    stack = []
    for line in data.splitlines():
        kind, start, end, depth = map(int, line.split())
        if not (0 <= kind < len(names) and 0 <= start <= end and 0 <= depth <= len(stack)):
            raise ValueError(f"invalid TSRS AST row: {line!r}")
        del stack[depth:]
        children = []
        node = (names[kind], start, end, children)
        if stack:
            stack[-1][3].append(node)
        rows.append(node)
        stack.append(node)
    if not rows or rows[0][0] != "SourceFile" or rows[-1][0] != "EndOfFile":
        raise ValueError("incomplete TSRS source AST")
    return rows


def count_features(rows, kind_counts):
    counts = Counter({feature: sum(kind_counts[kind] for kind in kinds) for feature, kinds in FEATURES.items()})
    for kind, _, _, children in rows:
        direct = [child[0] for child in children]
        if kind == "Parameter":
            counts["rest parameters"] += "DotDotDotToken" in direct
            counts["optional parameters"] += "QuestionToken" in direct
        elif kind == "TypeParameter":
            # Ignore modifiers and the declaration name. Any other child is the constraint or default.
            counts["constrained or defaulted type parameters"] += any(
                child not in {"Identifier", "InKeyword", "OutKeyword", "ConstKeyword"} for child in direct
            )
        elif kind in {"FunctionDeclaration", "MethodDeclaration", "Constructor"}:
            counts["signature-only function or method declarations"] += "Block" not in direct
        elif kind in {"PropertyAccessExpression", "ElementAccessExpression", "CallExpression"}:
            counts["optional chain segments"] += "QuestionDotToken" in direct
        elif kind == "BinaryExpression" and len(direct) == 3:
            counts[f"binary operator {direct[1]}"] += 1
    return +counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project", "file-list", "tsrs-parser", "tsrs-checkout", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    project = args.project.resolve()
    wanted = [
        Path(path).resolve() for path in args.file_list.read_text().splitlines()
        if path and not path.startswith("bundled:///libs/")
    ]
    sources = [path for path in wanted if path.is_relative_to(project)]
    if len(sources) != 35 or len(set(sources)) != len(sources) or any(
        path.suffix != ".ts" or not path.is_file() for path in sources
    ):
        raise SystemExit("expected all 35 unique Compiler-Unions source files from the verified project file list")
    manifest = [(path.relative_to(project).as_posix(), sha(path.read_bytes())) for path in sources]
    manifest_sha = sha("".join(f"{digest}  {name}\n" for name, digest in manifest).encode())
    if manifest_sha != SOURCE_MANIFEST_SHA256:
        raise SystemExit(f"unexpected Compiler-Unions source manifest SHA-256 {manifest_sha}")
    adapter = args.tsrs_parser.resolve()
    actual_parser_sha = sha(adapter.read_bytes())
    if actual_parser_sha != PARSER_SHA256:
        raise SystemExit(f"unexpected pinned parser SHA-256 {actual_parser_sha}")
    names, kinds_sha = kinds(args.tsrs_checkout.resolve())

    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "ast").mkdir()
    kind_counts, kind_files, feature_counts, feature_files = Counter(), Counter(), Counter(), Counter()
    observations = []
    for index, (path, (relative, source_sha)) in enumerate(zip(sources, manifest)):
        observed = subprocess.run(
            [adapter, "--parse", path, "0"], stdin=subprocess.DEVNULL,
            capture_output=True, timeout=60, check=False,
        )
        if observed.returncode or observed.stderr:
            raise SystemExit(f"{relative}: TSRS AST dump failed: {observed.stderr.decode(errors='replace')}")
        bodies = ast_rows(observed.stdout, names)
        counts = Counter(row[0] for row in bodies)
        features = count_features(bodies, counts)
        kind_counts.update(counts)
        kind_files.update(counts.keys())
        feature_counts.update(features)
        feature_files.update(features.keys())
        dump = args.out / "ast" / f"{index:02d}-{path.stem}.tsrs.ast"
        dump.write_bytes(observed.stdout)
        observations.append({"path": relative, "source_sha256": source_sha,
                             "ast_sha256": sha(observed.stdout), "nodes": len(bodies),
                             "dump": dump.relative_to(args.out).as_posix()})
    for label, totals, files in (
        ("kinds", kind_counts, kind_files), ("features", feature_counts, feature_files),
    ):
        (args.out / f"{label}.tsv").write_text("metric\tcount\tfiles\n" + "".join(
            f"{name}\t{count}\t{files[name]}\n"
            for name, count in sorted(totals.items(), key=lambda item: (-item[1], item[0]))
        ))
    summary = {"tsrs_revision": TSRS_REVISION, "parser_sha256": actual_parser_sha,
               "kind_source_sha256": kinds_sha, "source_manifest_sha256": manifest_sha,
               "nodes": sum(kind_counts.values()), "files": observations}
    (args.out / "run.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{len(sources)} project source files, {summary['nodes']} AST nodes, {len(kind_counts)} distinct kinds")


if __name__ == "__main__":
    main()
