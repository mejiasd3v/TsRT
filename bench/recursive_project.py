#!/usr/bin/env python3
"""Compare fresh no-emit CLI checks of a synthetic recursive, tagged project on z440."""

import argparse
import json
import os
from pathlib import Path
import re
from statistics import median
import subprocess

from tsrs_public import (
    GO_ENV, TIMED_FLAGS, TSRS_BUILD_STAMP, UNSTABLE_ENV, file_sha, measure, replay,
)
from tsrs_public_eligibility import listing


def project():
    return "".join(f'''type Expr{i} = Leaf{i} | Pair{i};
interface Leaf{i} {{ kind: "leaf"; value: number; }}
interface Pair{i} {{ kind: "pair"; left: Expr{i}; right: Expr{i}; }}
type Branch{i} = Expr{i} & {{ kind: "pair" }};
function weight{i}(tree: Expr{i}): number {{
    if (tree.kind === "leaf") return tree.value;
    return weight{i}(tree.left) + weight{i}(tree.right);
}}
declare const root{i}: Branch{i};
const sum{i}: number = weight{i}(root{i}.left) + weight{i}(root{i}.right);
''' for i in range(1500))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("tsc", "tsrs", "rattle", "host", "shim", "libraries", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    paths = {name: path.resolve() for name, path in vars(parser.parse_args()).items()}
    out, libs, shim = (paths.pop(key) for key in ("out", "libraries", "shim"))
    if os.sched_getaffinity(0) != {7} or Path("/sys/devices/system/cpu/cpu7/topology/thread_siblings_list").read_text().strip() != "7,21":
        raise SystemExit("Use taskset -c 7 on z440")
    env = {k: v for k, v in os.environ.items() if not UNSTABLE_ENV.match(k) and k not in GO_ENV and k != "TSRT_LIB_DIR"}
    envs = {k: env if k in ("tsc", "tsrs") else env | {"TSRT_LIB_DIR": str(libs)} for k in paths}
    if subprocess.check_output([paths["tsc"], "--version"], env=env).strip() != b"Version 7.1.2":
        raise SystemExit("Expected native TypeScript 7.1.2")
    if TSRS_BUILD_STAMP.encode() not in paths["tsrs"].read_bytes():
        raise SystemExit("Expected pinned TSRS release")

    out.mkdir()
    cwd = out / "project"
    cwd.mkdir()
    source = cwd / "main.ts"
    config = cwd / "tsconfig.json"
    config.write_text('{"compilerOptions":{"strict":true, "skipLibCheck":true, "target":"es2015", "lib":["es2015"], "types":[]}, "files":["main.ts"]}\n')
    valid = project()
    source.write_text(valid)
    files = paths | {"shim": shim, "source": source, "config": config}
    commands = {key: [path, "-p", ".", *TIMED_FLAGS] for key, path in paths.items()}
    for key, cmd in commands.items():
        graph = listing(cmd, cwd, out / f"{key}-files", envs[key])
        if not graph or len(graph) != 14 or "source/main.ts" not in graph:
            raise SystemExit(f"Unexpected graph for {key}")
        if key == "tsc":
            expected = list(graph)
            for name, path in graph.items():
                if name.startswith("lib/"):
                    files[name] = libs / Path(name).name
                    if file_sha(files[name]) != file_sha(Path(path)):
                        raise SystemExit(f"Library mismatch for {name}")
        if list(graph) != expected or replay(cmd, cwd, out / f"{key}-check", envs[key]) != (0, b""):
            raise SystemExit(f"Valid project check failed for {key}")
    hashes = {key: file_sha(path) for key, path in files.items()}
    try:
        source.write_text(valid + "const late: string = weight1499(root1499.left);\nconst missing = root1499.value;\n")
        for key, cmd in commands.items():
            status, data = replay(cmd, cwd, out / f"{key}-errors", envs[key])
            diagnostics = re.findall(rb"^(.+\(\d+,\d+\): error TS\d+)(?:$|:)", data, re.MULTILINE)
            if status != 2 or diagnostics != [b"main.ts(15001,7): error TS2322", b"main.ts(15002,26): error TS2339"]:
                raise SystemExit(f"Late error mismatch for {key}")
    finally:
        source.write_text(valid)

    order = ["rattle", "tsrs", "host"]
    samples = {key: [] for key in order}
    for i in range(-3, 12):
        start = i % len(order)
        for key in order[start:] + order[:start]:
            prefix = out / f"{key}-{i}"
            row = measure(shim, commands[key], cwd, prefix, envs[key], 21)
            if row["exit"] or prefix.with_suffix(".stdout").stat().st_size or prefix.with_suffix(".stderr").stat().st_size:
                raise SystemExit(f"Invalid trial at {prefix}")
            if i >= 0:
                samples[key].append(row)
    if hashes != {key: file_sha(path) for key, path in files.items()}:
        raise SystemExit("Inputs or executables changed")
    (out / "trials.json").write_text(json.dumps({"sha256": hashes, "data": samples}, indent=2))
    for key, rows in samples.items():
        ms = [r["wall_ns"] / 1e6 for r in rows]
        print(key, f"median {median(ms):.2f} ms ({min(ms):.2f} to {max(ms):.2f}),",
              f"median peak RSS {median(r['maxrss_kib'] for r in rows):g} KiB")


if __name__ == "__main__":
    main()
