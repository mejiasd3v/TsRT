#!/usr/bin/env python3
"""Measure the two dependency-free projects in TSRS's published CLI suite."""

import argparse
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import platform
import re
import signal
from statistics import median, quantiles
import subprocess


TSRS_REVISION = "9551cbe0ec390411cd563b46068ea008ab336dfb"
SUITE_REVISION = "41f652ab2df5077b1115f73eaeefc2fe9f674132"
TSRS_BUILD_STAMP = f"7.1.0+ts.715a8bf8d11b.git.{TSRS_REVISION[:12]}"
TIMED_FLAGS = ["--noEmit", "--incremental", "false", "--pretty", "false"]
PROJECTS = {
    "Compiler": (".", "f236735c582ceebbc2f319a03204c3c1206d9d2deeeb08b4b93a32da79290e78", 43),
    "Compiler-Unions": ("tsconfig.json", "bf8d63d0713ce2ce0f33a2f5700205cc416ee38d9c3c8acb4ba14b8162a47d87", 41),
}
DIAGNOSTIC = re.compile(rb"^((?:\S.*\(\d+,\d+\): )?error TS\d+):", re.MULTILINE)
UNSTABLE_ENV = re.compile(r"^(TSRS_|TS_TEST_|RAYON_|MIMALLOC_|MALLOC_|Malloc)")
GO_ENV = {"GOGC", "GOMEMLIMIT", "GOMAXPROCS", "GODEBUG"}


def file_sha(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def project_manifest(root):
    paths = sorted(root.rglob("*"))
    if any(path.is_symlink() for path in paths):
        raise SystemExit(f"Unexpected symlink in {root}")
    return "".join(
        f"{file_sha(path)}  {path.relative_to(root).as_posix()}\n"
        for path in paths if path.is_file()
    )


def cpu_busy_ticks(cpu):
    tag = f"cpu{cpu}"
    with open("/proc/stat") as source:
        for line in source:
            name, *fields = line.split()
            if name == tag:
                ticks = [int(field) for field in fields[:8]]
                return sum(ticks) - ticks[3] - ticks[4]
    raise SystemExit(f"CPU {cpu} is missing from /proc/stat")


def replay(command, cwd, prefix, env):
    stdout = prefix.with_suffix(".stdout")
    stderr = prefix.with_suffix(".stderr")
    with stdout.open("wb") as out, stderr.open("wb") as err:
        result = subprocess.run(
            command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
            stdout=out, stderr=err, timeout=60, check=False,
        )
    return result.returncode, stdout.read_bytes() + stderr.read_bytes()


def file_keys(output, cwd, *, ordered=False):
    keys = []
    for line in output.decode().splitlines():
        if line.startswith("bundled:///libs/"):
            keys.append("lib/" + line.removeprefix("bundled:///libs/"))
            continue
        path = (cwd / line).resolve()
        if path.is_relative_to(cwd):
            keys.append("source/" + path.relative_to(cwd).as_posix())
        elif path.name.startswith("lib.") and path.name.endswith(".d.ts"):
            keys.append("lib/" + path.name)
        else:
            raise SystemExit(f"Unexpected project file: {line}")
    return keys if ordered else sorted(keys)


def measure(shim, command, cwd, prefix, env, sibling):
    metrics = prefix.with_suffix(".metrics")
    stdout = prefix.with_suffix(".stdout")
    stderr = prefix.with_suffix(".stderr")
    sibling_before = cpu_busy_ticks(sibling)
    with subprocess.Popen(
        [shim, metrics, stdout, stderr, *command], cwd=cwd, env=env,
        stdin=subprocess.DEVNULL, start_new_session=True,
    ) as process:
        try:
            if process.wait(timeout=60) != 0:
                raise SystemExit(f"Resource sampler failed: {prefix}")
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
    sibling_ticks = cpu_busy_ticks(sibling) - sibling_before
    values = {key: int(value) for key, value in (line.split("=") for line in metrics.read_text().splitlines())}
    return values | {
        "sibling_busy_ticks": sibling_ticks,
        "stdout_sha256": file_sha(stdout), "stderr_sha256": file_sha(stderr),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("suite", "tsrs", "tsc", "tsrt", "shim", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--trials", type=int, default=10)
    parser.add_argument("--cpu", type=int, default=7)
    parser.add_argument("--sibling", type=int, default=21)
    args = parser.parse_args()
    if args.trials < 2:
        parser.error("--trials must be at least 2")
    if os.sched_getaffinity(0) != {args.cpu}:
        parser.error(f"run with taskset -c {args.cpu}")
    siblings = Path(f"/sys/devices/system/cpu/cpu{args.cpu}/topology/thread_siblings_list")
    if set(siblings.read_text().strip().split(",")) != {str(args.cpu), str(args.sibling)}:
        parser.error("--cpu and --sibling must identify the two SMT siblings")

    suite, out = args.suite.resolve(), args.out.resolve()
    if out.is_relative_to(suite):
        parser.error("--out must be outside --suite")
    out.mkdir(parents=True, exist_ok=False)
    env = {key: value for key, value in os.environ.items() if not UNSTABLE_ENV.match(key) and key not in GO_ENV}
    paths = {name: getattr(args, name).resolve() for name in ("tsrs", "tsc", "tsrt", "shim")}
    hashes = {name: file_sha(path) for name, path in paths.items()}
    versions = {
        name: subprocess.check_output([paths[name], "--version"], env=env, timeout=10).decode().strip()
        for name in ("tsrs", "tsc")
    }
    if versions["tsc"] != "Version 7.1.2":
        raise SystemExit(f"Expected TypeScript 7.1.2: {versions['tsc']}")
    expected_version = "Version 7.1.2 (tsrs 7.1.0, microsoft/TypeScript@715a8bf8d11b)"
    if versions["tsrs"] != expected_version or TSRS_BUILD_STAMP.encode() not in paths["tsrs"].read_bytes():
        raise SystemExit(f"Expected TSRS native release built at {TSRS_REVISION}: {versions['tsrs']}")
    run = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "host": platform.node(), "kernel": platform.release(), "system": platform.machine(),
        "cpu": args.cpu, "sibling": args.sibling, "sibling_tick_hz": os.sysconf("SC_CLK_TCK"),
        "tsrs_revision": TSRS_REVISION, "tsrs_build_stamp": TSRS_BUILD_STAMP,
        "suite_revision": SUITE_REVISION,
        "binaries": {name: {"path": str(path), "sha256": hashes[name]} for name, path in paths.items()},
        "versions": versions, "cleared_environment_names": sorted(os.environ.keys() - env.keys()),
        "timed_modes": ["tsrs", "tsrs_fast"], "trials_per_mode": args.trials,
        "warmups_per_mode": 1, "compiler_timeout_seconds": 60, "projects": {},
    }
    for name, (config, expected_tree, expected_errors) in PROJECTS.items():
        cwd = suite / "cases" / "solutions" / name
        results = out / name
        results.mkdir()
        manifest = project_manifest(cwd)
        tree_sha = sha256(manifest.encode()).hexdigest()
        if tree_sha != expected_tree:
            raise SystemExit(f"{name}: project snapshot differs from the upstream pin ({tree_sha})")
        (results / "workload.sha256").write_text(manifest)
        argv = ["-p", str((cwd / config).resolve()), *TIMED_FLAGS]
        commands = {engine: [str(paths[engine]), *argv] for engine in ("tsc", "tsrs", "tsrt")}
        commands["tsrs_fast"] = [*commands["tsrs"], "--fast"]
        checks = {}
        for mode, command in commands.items():
            status, files = replay([*command, "--listFilesOnly"], cwd, results / f"{mode}-files", env)
            listed_files = file_keys(files, cwd) if status == 0 else None
            checks[mode] = {"files_status": status, "files": listed_files}
        for mode, command in commands.items():
            prefix = results / f"{mode}-preflight"
            exit_code, output = replay(command, cwd, prefix, env)
            checks[mode].update({
                "exit": exit_code, "diagnostics": [key.decode() for key in sorted(DIAGNOSTIC.findall(output))],
                "stdout_sha256": file_sha(prefix.with_suffix(".stdout")),
                "stderr_sha256": file_sha(prefix.with_suffix(".stderr")),
            })
        reference = checks["tsc"]
        if reference["files"] is None or reference["exit"] != 2 or len(reference["diagnostics"]) != expected_errors:
            raise SystemExit(f"{name}: TypeScript 7.1.2 reference differs from the published project result")
        for mode in ("tsrs", "tsrs_fast", "tsrt"):
            check = checks[mode]
            check["matches_reference"] = all(check[key] == reference[key] for key in ("files", "exit", "diagnostics"))
        for mode in run["timed_modes"]:
            if not checks[mode]["matches_reference"]:
                raise SystemExit(f"{name}/{mode}: preflight differs from TypeScript, see {results}")
        samples = []
        for trial in range(1, args.trials + 1):
            order = run["timed_modes"] if trial % 2 else run["timed_modes"][::-1]
            for mode in order:
                prefix = results / f"trial-{trial:02d}-{mode}"
                sample = measure(paths["shim"], commands[mode], cwd, prefix, env, args.sibling)
                if any(sample[key] != checks[mode][key] for key in ("exit", "stdout_sha256", "stderr_sha256")):
                    raise SystemExit(f"{name}/{mode} trial {trial}: output or exit changed")
                samples.append(sample | {"mode": mode, "trial": trial})
        if project_manifest(cwd) != manifest:
            raise SystemExit(f"{name}: project bytes changed")
        summary = {}
        for mode in run["timed_modes"]:
            group = [sample for sample in samples if sample["mode"] == mode]
            times = [sample["wall_ns"] / 1e6 for sample in group]
            rss = [sample["maxrss_kib"] for sample in group]
            q1, _, q3 = quantiles(times, n=4, method="inclusive")
            summary[mode] = {"wall_median_ms": median(times), "wall_iqr_ms": q3 - q1,
                             "wall_range_ms": [min(times), max(times)],
                             "rss_median_kib": median(rss), "rss_range_kib": [min(rss), max(rss)]}
        run["projects"][name] = {
            "cwd": str(cwd), "workload_sha256": tree_sha, "commands": commands,
            "preflight": checks, "samples": samples, "summary": summary,
        }
        print(f"{name}: {len(reference['files'])} files, {expected_errors} diagnostics, exit 2, "
              f"TsRT parity {checks['tsrt']['matches_reference']}", flush=True)

    if any(file_sha(path) != hashes[name] for name, path in paths.items()):
        raise SystemExit("A benchmark or reference binary changed")
    run["completed_utc"] = datetime.now(timezone.utc).isoformat()
    (out / "run.json").write_text(json.dumps(run, indent=2) + "\n")


if __name__ == "__main__":
    main()
