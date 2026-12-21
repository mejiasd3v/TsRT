# Recursive object project

This synthetic project measures a fresh no-emit CLI invocation. It contains 1,500 independent recursive trees in one 694,800-byte source file. Each group declares a tagged union, intersects it with the branch tag, narrows a function argument and checks recursive calls. This favors a compiler specialized for the supported subset. It does not measure deep recursion, incremental work, JavaScript output or a public TSRS project.

| Compiler | Median wall time | Min to max | Median peak RSS |
| --- | ---: | ---: | ---: |
| TsRT Rattle Stage5 | 32.14 ms | 31.54 to 32.78 ms | 16,560 KiB |
| TSRS release `9551cbe0` | 348.84 ms | 346.13 to 468.29 ms | 32,020 KiB |
| TsRT rustc control | 33.72 ms | 32.90 to 38.15 ms | 16,920 KiB |

TSRS took 10.85 times the median wall time of native TsRT on this input. The timings include startup, library loading and checking. Feature coverage differs.

On 2026-12-21, z440 used a Xeon E5-2690 v4, Linux 7.3.6-17-omarchy, turbo disabled. The runner pins all processes to CPU 7 and rotates the starting compiler. Each run uses three warmups and 12 fresh processes per compiler, measured with the monotonic clock and wait4 launcher. The table pools all 24 trials per compiler across two runs. I repeated the first run after SMT sibling 21 recorded 28 busy ticks during TSRS trials. The repeat recorded two during TSRS and one during Rattle. Both runs used the same binaries and inputs.

All checks use `-p . --noEmit --incremental false --pretty false`, default TSRS settings and project options `strict`, `skipLibCheck`, ES2015 target and libraries, and an empty `types` list.
Independent TypeScript 7.1.2 runs outside the timers. All four tools must list the same ordered source and 13 libraries, exit 0 silently on the valid input and exit 2 with TS2322 at 15001:7 and TS2339 at 15002:26 on a mutation of the last group. Diagnostic wording differs. The runner restores the original file before timing and records SHA-256 values and raw measurements in `trials.json`.

## Reproduce

Use the [build instructions](../README.md#build-and-tests) with Rattle `3237c149`, rustc 1.100.1 and the pinned test dependencies. Build the [public comparison tools](TSRS-PUBLIC.md#local-commands) through the resource launcher step. Run from the repository root. Repeat the last command with a fresh output directory for the second batch.

```sh
RATTLE="$PWD/.tools/rattle/rattle/build/stage5/rattle" THREADS=4 ./scripts/build-o3.sh
./scripts/test-host.sh
python3 tests/differential.py --compiler build/rts-o3
out="$PWD/build/overnight-20261220/bench"
tsc=$(find tests/node_modules/.store -path '*linux-x64*/lib/tsc' -type f -print -quit)
flock "$out/cpu7.lock" taskset -c 7 python3 bench/recursive_project.py \
  --rattle build/rts-o3 --host build/rts-host --tsc "$tsc" \
  --tsrs "$out/tsrs-9551cbe0-release" --shim "$out/bench-rusage" \
  --libraries .tools/tsrs/crates/tsrs_vfs/libs --out build/recursive-run
```

| Artifact | SHA-256 |
| --- | --- |
| Source input | `37c28d34e5eb9669acaabd72519b7cc4ad8ce5586f4a4eaca9654bd5f011d4d1` |
| Rattle Stage5 output | `d91f0ea8d971fdaac16cba26951cc01e2f9d5aa29a1e62425a121ab07d47a0c4` |
| TSRS | `374c37b68ef1592f5df701c9c4c21cd768c788c94460dad15ca83ee3b8b929f0` |
| rustc control | `833580f1e1c31aeb093edc4a95f60b978f8ed0672d41c6f8aaf33e5497ff7bb1` |
