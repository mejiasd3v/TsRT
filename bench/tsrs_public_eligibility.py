#!/usr/bin/env python3
"""Replay public project eligibility and compare complete ASTs per resolved file."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from tsrs_corpus_features import PARSER_SHA256
from tsrs_public import (
    DIAGNOSTIC, GO_ENV, PROJECTS, SUITE_REVISION, TIMED_FLAGS, TSRS_BUILD_STAMP,
    TSRS_REVISION, UNSTABLE_ENV, file_keys, file_sha, project_manifest, replay,
)


PARSE_ERROR = re.compile(r"(\d+):(\d+) unsupported: (.+)")
PROJECT_ERROR = re.compile(r"(.+)\((\d+),(\d+)\) unsupported: (.+)")


def invoke(command, cwd, prefix, env):
    status, _ = replay(command, cwd, prefix, env)
    return status, prefix.with_suffix(".stdout").read_bytes(), prefix.with_suffix(".stderr").read_bytes()


def listing(command, cwd, prefix, env):
    status, stdout, stderr = invoke([*command, "--listFilesOnly"], cwd, prefix, env)
    if status != 0 or stderr:
        return None
    keys = file_keys(stdout, cwd, ordered=True)
    if len(set(keys)) != len(keys):
        raise SystemExit(f"Duplicate input in {prefix}")
    return dict(zip(keys, stdout.decode().splitlines(), strict=True))


def valid_dump(stdout, source_bytes):
    first = stdout.partition(b"\n")[0].split()
    last = stdout.rstrip(b"\n").rpartition(b"\n")[2].split()
    # Pinned AST kinds 307 and 1 are SourceFile and EndOfFile.
    return (len(first) == len(last) == 4 and first[0] == b"307" and first[3] == b"0" and
            last[0] == b"1" and last[2] == str(source_bytes).encode() and last[3] == b"1")


def parse_file(candidate, oracle, path, key, prefix, env):
    status, stdout, stderr = invoke([candidate, "--parse", path, "0"], path.parent, prefix, env)
    other, expected, error = invoke(
        [oracle, "--parse", path, "0"], path.parent, prefix.with_name(prefix.name + "-tsrs"), env,
    )
    source_bytes = path.stat().st_size
    if other != 0 or error or not valid_dump(expected, source_bytes):
        raise SystemExit(f"Reference did not produce a complete AST for {path}")
    detail = stderr.decode(errors="replace").strip()
    issue = PARSE_ERROR.fullmatch(detail)
    accepted = status == 0 and not stderr and valid_dump(stdout, source_bytes)
    if accepted:
        state = "exact" if stdout == expected else "ast_delta"
    elif status == 1 and not stdout and issue:
        state = "unsupported"
    else:
        state = "unexpected"
    source_line = ""
    if issue:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        line = int(issue[1])
        if 1 <= line <= len(lines):
            source_line = lines[line - 1].strip()
    return {"file": key, "path": str(path), "sha256": file_sha(path), "state": state, "complete": accepted,
            "exit": status, "diagnostic": detail, "source_line": source_line,
            "ast_sha256": sha256(stdout).hexdigest(), "reference_ast_sha256": sha256(expected).hexdigest()}


def stage(check, probes):
    status, stdout, stderr = check
    detail = stderr.decode(errors="replace").strip()
    issue = PROJECT_ERROR.fullmatch(detail)
    if status == 1 and not stdout:
        if detail.startswith("unsupported project checker setting "):
            return {"stage": "checker_option", "detail": detail, "libraries_consumed": 0}
        if issue:
            for kind in ("source", "lib"):
                if any((row["file"] == f"{kind}/{issue[1]}" or row["path"] == issue[1]) and
                       row["diagnostic"] == f"{issue[2]}:{issue[3]} unsupported: {issue[4]}"
                       for row in probes[kind]):
                    # The native project path parses every source, validates the
                    # options, and parses the libraries before binding any file.
                    return {"stage": f"{kind}_parse", "detail": detail, "libraries_consumed": 0}
    return {"stage": "unobserved", "detail": detail, "libraries_consumed": None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("suite", "tsrt", "tsc", "tsrs", "tsrs-parser", "libraries", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    suite, out, libraries = (getattr(args, name).resolve() for name in ("suite", "out", "libraries"))
    if out.is_relative_to(suite) or out.is_relative_to(libraries):
        parser.error("--out must be outside the project and library inputs")
    binaries = {name: getattr(args, name).resolve() for name in ("tsrt", "tsc", "tsrs", "tsrs_parser")}
    hashes = {name: file_sha(path) for name, path in binaries.items()}
    if hashes["tsrs_parser"] != PARSER_SHA256 or TSRS_BUILD_STAMP.encode() not in binaries["tsrs"].read_bytes():
        parser.error(f"pass the frozen TSRS release and parser from {TSRS_REVISION}")
    env = {k: v for k, v in os.environ.items() if not UNSTABLE_ENV.match(k) and k not in GO_ENV and k != "TSRT_LIB_DIR"}
    environment = {name: dict(env) for name in binaries}
    environment["tsrt"]["TSRT_LIB_DIR"] = str(libraries)
    versions = {
        name: subprocess.check_output([binaries[name], "--version"], env=env, timeout=10).decode().strip()
        for name in ("tsc", "tsrs")
    }
    if versions["tsc"] != "Version 7.1.2":
        parser.error("pass the independent TypeScript 7.1.2 native CLI")
    out.mkdir(parents=True, exist_ok=False)
    report = {"suite_revision": SUITE_REVISION, "tsrs_revision": TSRS_REVISION, "versions": versions,
              "binaries": {name: {"path": str(path), "sha256": hashes[name]} for name, path in binaries.items()},
              "libraries": str(libraries), "flags": TIMED_FLAGS, "projects": {}}
    for name in ("Compiler-Unions", "Compiler"):
        config, pin, diagnostics = PROJECTS[name]
        cwd = suite / "cases" / "solutions" / name
        prefix = out / name
        prefix.mkdir()
        manifest = project_manifest(cwd)
        if sha256(manifest.encode()).hexdigest() != pin:
            raise SystemExit(f"{name}: project bytes differ from the upstream pin")
        flags = ["-p", config, *TIMED_FLAGS]
        commands = {engine: [binaries[engine], *flags] for engine in ("tsc", "tsrs", "tsrt")}
        listed = {engine: listing(command, cwd, prefix / f"{engine}-files", environment[engine])
                  for engine, command in commands.items()}
        expected, independent, candidate = [listed[engine] for engine in ("tsrs", "tsc", "tsrt")]
        if not expected or not independent or set(expected) != set(independent):
            raise SystemExit(f"{name}: TSRS and independent TypeScript file sets differ")
        checks = {engine: invoke(command, cwd, prefix / f"{engine}-check", environment[engine])
                  for engine, command in commands.items()}
        if checks["tsrs"] != checks["tsc"] or checks["tsc"][0] != 2 or len(DIAGNOSTIC.findall(checks["tsc"][1])) != diagnostics:
            raise SystemExit(f"{name}: reference checks differ from the published result")
        config_status, config_json, config_error = invoke(
            [*commands["tsc"], "--showConfig"], cwd, prefix / "tsc-config", env,
        )
        if config_status != 0 or config_error:
            raise SystemExit(f"{name}: independent options could not be resolved")
        options = json.loads(config_json)["compilerOptions"]
        if options.get("noEmit") is not True or options.get("incremental") is not False or options.get("pretty", False):
            raise SystemExit(f"{name}: independent options differ from the benchmark flags")
        probes = {"source": [], "lib": []}
        same_libraries = True
        seen_on_disk = {}
        for index, key in enumerate(expected):
            group, relative = key.split("/", 1)
            path = (cwd if group == "source" else libraries) / relative
            row = parse_file(binaries["tsrt"], binaries["tsrs_parser"], path, key,
                             prefix / f"parse-{index:02d}", env)
            if group == "lib":
                same_libraries &= row["sha256"] == file_sha((cwd / independent[key]).resolve())
                seen_on_disk[key] = str(path)
            probes[group].append(row)
        graph = {
            "tsrs_order": candidate is not None and list(candidate) == list(expected),
            "tsc_source_order": candidate is not None and
            [key for key in candidate if key.startswith("source/")] ==
            [key for key in independent if key.startswith("source/")],
            "tsc_library_bytes": same_libraries,
            "actual_library_paths": candidate is not None and
            all(candidate.get(key) == path for key, path in seen_on_disk.items()),
        }
        counts = {group: dict(Counter(row["state"] for row in rows)) for group, rows in probes.items()}
        complete = {group: sum(row["complete"] for row in rows) for group, rows in probes.items()}
        project = {
            "command": [str(part) for part in commands["tsrt"]], "workload_sha256": pin,
            "graph": graph, "expected_order": list(expected), "candidate_order": list(candidate or {}),
            "effective_options_tsc": options, "exit": checks["tsrt"][0],
            "equal_diagnostics_and_status": checks["tsrt"] == checks["tsc"],
            "check_stage": stage(checks["tsrt"], probes), "files": probes,
            "parse_counts": counts, "complete_parses": complete,
        }
        for group, rows in probes.items():
            lines = ["file\tstate\tdiagnostic\tsource_line"]
            lines.extend("\t".join(row[key].replace("\t", " ") for key in ("file", "state", "diagnostic", "source_line")) for row in rows)
            (prefix / f"{group}-parse.tsv").write_text("\n".join(lines) + "\n")
        report["projects"][name] = project
        print(f"{name}: {complete['source']}/{len(probes['source'])} complete source parses, "
              f"{complete['lib']}/{len(probes['lib'])} complete library parses; "
              f"graph {'matches' if all(graph.values()) else 'differs'}; {project['check_stage']['detail']}")
        if project_manifest(cwd) != manifest:
            raise SystemExit(f"{name}: project bytes changed")
    if any(file_sha(path) != hashes[name] for name, path in binaries.items()):
        raise SystemExit("A candidate or reference binary changed")
    (out / "run.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
