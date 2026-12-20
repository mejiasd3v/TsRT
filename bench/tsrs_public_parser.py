#!/usr/bin/env python3
"""Measure parse and AST traversal on the original TSRS project inputs."""
import argparse
import hashlib
import itertools
import json
import os
import platform
import statistics
import tempfile
from pathlib import Path

from bench import Launcher, parse_summary_line, sha256_file
from bench_parser import compute_ast_checksum, parse_ast_dump

SUITE_PIN = "41f652ab2df5077b1115f73eaeefc2fe9f674132"
TSRS_PIN = "9551cbe0ec390411cd563b46068ea008ab336dfb"


def workloads(report):
    if (report["suite_revision"], report["tsrs_revision"]) != (SUITE_PIN, TSRS_PIN):
        raise SystemExit("use the pinned public eligibility report")
    groups = {}
    libraries = None
    for name, count in (("Compiler", 40), ("Compiler-Unions", 35)):
        project = report["projects"][name]
        sources, libs = (project["files"][kind] for kind in ("source", "lib"))
        if len(sources) != count or len(libs) != 13:
            raise SystemExit(f"{name}: mismatched workload file count")
        if libraries is not None and libs != libraries:
            raise SystemExit(f"{name}: library order, bytes or ASTs differ")
        libraries = libs
        groups[name] = sources
    if len({row["path"] for row in libraries}) != 13:
        raise SystemExit("expected 13 unique library paths")
    return groups | {"Libraries": libraries}


def check_inputs(groups, engines, hashes):
    for name, path in engines.items():
        if sha256_file(path) != hashes[name]:
            raise SystemExit(f"binary changed: {path}")
    for rows in groups.values():
        for row in rows:
            if sha256_file(Path(row["path"])) != row["sha256"]:
                raise SystemExit(f"input changed: {row['path']}")


def verify_asts(groups, engines, launcher, repeats):
    for name, rows in groups.items():
        for row in rows:
            path = Path(row["path"])
            oracle = launcher.run(engines["tsrs"], ["--parse", str(path), "0"])
            if (not row["complete"] or row["state"] != "exact" or row["exit"] != 0
                    or oracle.exit_code or oracle.stderr
                    or hashlib.sha256(oracle.stdout).hexdigest() != row["reference_ast_sha256"]):
                raise SystemExit(f"{name}: pinned AST failed for {path}")
            for engine, exe in engines.items():
                if engine == "tsrs":
                    continue
                actual = launcher.run(exe, ["--parse", str(path), "0"])
                if actual.exit_code or actual.stderr or actual.stdout != oracle.stdout:
                    raise SystemExit(f"{engine}: full AST mismatch for {path}")
            row["bytes"] = path.stat().st_size
            nodes = parse_ast_dump(oracle.stdout, row["bytes"])
            row["nodes"] = len(nodes)
            row["expected_result"] = list(compute_ast_checksum(nodes, repeats))
        print(f"{name}: {len(rows)} exact ASTs", flush=True)


def busy_ticks(cpu):
    prefix = f"cpu{cpu} "
    line = next(s for s in Path("/proc/stat").read_text().splitlines() if s.startswith(prefix))
    ticks = list(map(int, line.split()[1:9]))
    return sum(ticks) - ticks[3] - ticks[4]


def measure(exe, rows, launcher, repeats):
    files = []
    for row in rows:
        result = launcher.run(exe, ["--parse", row["path"], str(repeats)])
        if result.exit_code or result.stderr or list(parse_summary_line(result.stdout)) != row["expected_result"]:
            raise SystemExit(f"{exe}: repeats failed for {row['path']}: {result.stderr!r}")
        files.append({
            "file": row["file"], "wall_ns": result.wall_ns, "user_us": result.user_us,
            "sys_us": result.sys_us, "maxrss_kib": result.maxrss_kib,
        })
    return {
        "wall_ns": sum(row["wall_ns"] for row in files),
        "user_us": sum(row["user_us"] for row in files),
        "sys_us": sum(row["sys_us"] for row in files),
        "maxrss_kib": max(row["maxrss_kib"] for row in files),
        "files": files,
    }


def run_trials(groups, engines, launcher, args, siblings):
    trials = {}
    order = tuple(engines)
    permutations = [base[i:] + base[:i] for base in (order, order[::-1]) for i in range(len(order))]
    for name, rows in groups.items():
        rounds = []
        for phase, count in (("warmup", args.warmups), ("trial", args.trials)):
            # Use all permutations before repeating to rotate position and neighbors.
            for index, order in zip(range(count), itertools.cycle(permutations)):
                before = {cpu: busy_ticks(cpu) for cpu in siblings}
                samples = {engine: measure(engines[engine], rows, launcher, args.repeats) for engine in order}
                rounds.append({
                    "phase": phase, "index": index + 1, "order": order, "samples": samples,
                    "sibling_busy_ticks": {cpu: busy_ticks(cpu) - before[cpu] for cpu in siblings},
                })
        trials[name] = rounds
        times = {engine: statistics.median(
            r["samples"][engine]["wall_ns"] / 1e6 for r in rounds if r["phase"] == "trial"
        ) for engine in engines}
        print(f"{name}: measured median child wall ms {times}", flush=True)
    return trials


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eligibility", type=Path, required=True, help="Pinned eligibility run.json")
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--tsrs", type=Path, required=True, help="Release TSRS parser adapter")
    parser.add_argument("--cpu", type=int, required=True, help="Expected sole affinity, pin externally")
    parser.add_argument("--repeats", type=int, default=16)
    parser.add_argument("--warmups", type=int, default=2)
    parser.add_argument("--trials", type=int, default=9)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.repeats < 1 or args.warmups < 2 or args.trials < 9:
        parser.error("require positive repeats, at least two warmups and at least nine trials")
    if os.sched_getaffinity(0) != {args.cpu}:
        parser.error("run with exactly the requested Linux CPU affinity")
    siblings_text = Path(f"/sys/devices/system/cpu/cpu{args.cpu}/topology/thread_siblings_list").read_text().strip()
    siblings = sorted({cpu for part in siblings_text.split(",")
                       for cpu in range(int(part.split("-")[0]), int(part.split("-")[-1]) + 1)} - {args.cpu})
    engines = {name: getattr(args, name).resolve() for name in ("rattle", "host", "tsrs")}
    hashes = {name: sha256_file(path) for name, path in engines.items()}
    groups = workloads(json.loads(args.eligibility.read_bytes()))
    check_inputs(groups, engines, hashes)
    with tempfile.TemporaryDirectory() as temp:
        launcher = Launcher(True, Path(temp))
        if launcher.shim_path is None:
            raise SystemExit("require the wait4 RSS shim")
        verify_asts(groups, engines, launcher, args.repeats)
        trials = run_trials(groups, engines, launcher, args, siblings)
    check_inputs(groups, engines, hashes)
    args.out.write_text(json.dumps({
        "protocol": ["--parse", "FILE.ts", str(args.repeats)],
        "machine": platform.uname()._asdict(),
        "cpu": args.cpu, "siblings": siblings, "eligibility_sha256": sha256_file(args.eligibility),
        "suite_revision": SUITE_PIN, "tsrs_revision": TSRS_PIN,
        "binaries": {name: {"path": str(path), "sha256": hashes[name]} for name, path in engines.items()},
        "rss": "wait4 child peak RSS in KiB", "workloads": groups, "trials": trials,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
