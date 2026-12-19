# 3-Way Scanner Benchmark Results

Comparison of the plain skip-trivia TypeScript scanner (`kind`, `start`, `end`
byte spans; no rescans) across:

- **`tsrs`**: upstream `tsrs_scanner` release build (`build/tsrs-scan`, pinned
  `.tools/tsrs` commit `9551cbe0ec390411cd563b46068ea008ab336dfb`, `rustc 1.100.1`,
  fat LTO, `opt-level=3`, `sha256: 48a83065416f`)
- **`rattle`**: native Rattle stage 0 executable (`build/rts`, unoptimized
  stage 0 output matching `b8fabb8`, `sha256: 56843b71ce0e`)
- **`host`**: same TsRT source compiled with `rustc -O` (`1.100.1`) via
  `./scripts/test-host.sh` (`build/rts-host`, `sha256: c6015b269ec1`)

## Environment & concurrent activity

- **OS / Kernel**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`
- **CPU**: `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (28 logical CPUs, pinned to CPU `1` via `os.sched_setaffinity`)
- **Python**: `3.14.10` (stdlib only)
- **RSS measurement**: `c_wait4_shim` (`bench/rusage_shim.c`, `fork`+`execv`+`wait4`+`CLOCK_MONOTONIC`, ~1.5 MiB floor; avoids Python parent RSS inheritance of `43048 KiB` at runner start)
- **Repo commit**: `b8fabb85071cf6c0e3cba1762d8c3d60b86cd4bd`
- **Concurrent load**: load average `2.52, 4.01, 4.79` at benchmark start (`3.81, 4.48, 4.98` during pre-checks) with an active background `antt` process (~103–120% CPU) on the 28-thread host.

## Exact commands

```sh
./scripts/test-host.sh
python3 tests/differential.py --compiler build/rts
python3 bench/bench.py --diff-only --arena-check
python3 bench/bench.py \
    --arena-check \
    --warmups 1 \
    --trials 7 \
    --target-mib 16 \
    --cpu auto \
    --json build/bench-3way-results.json
```

Pilot sizing used `python3 bench/bench.py --bench-only --warmups 0 --trials 1 --target-mib 16`
to confirm that 16 MiB/run kept native stage 0 around 1.7–4.6 s/trial while
keeping `tsrs` and `host` around 24–81 ms/trial across all 6 workloads.

## Correctness & arena safety

- `./scripts/test-host.sh`: `Checked 3 unsupported inputs`, `13 fixtures, 0 failures`.
- `python3 tests/differential.py --compiler build/rts`: `Checked 3 unsupported inputs`, `13 fixtures, 0 failures`.
- 3-way differential check (`tests/fixtures/*.ts` + `bench/corpus/*.ts`): **PASS (19/19)** — byte-for-byte identical dumps and matching `REPEATS=1`/`REPEATS=3` cumulative `u64` checksums.
- Workload verification: all 3 engines matched cumulative checksums on every warmup and timed trial; `dump_verified=True` for `small`, `medium`, `comment_heavy`, `identifier_keyword`, and `crlf` (`large` skipped full Python dump re-parse for runtime, verified via `REPEATS=1` and cumulative `REPEATS=2` agreement).
- Repeated-scan RSS check (`bench/corpus/arena_alloc.ts`):

| Engine | r=1 RSS (wall) | r=100 RSS (wall) | r=1000 RSS (wall) | Delta (r=1 -> r=1000) |
| --- | ---: | ---: | ---: | ---: |
| `tsrs` | 2,580 KiB (1.14 ms) | 2,696 KiB (9.38 ms) | 2,716 KiB (84.06 ms) | +136 KiB |
| `rattle` | 1,260 KiB (2.90 ms) | 1,272 KiB (136.11 ms) | 1,276 KiB (1,345.57 ms) | +16 KiB |
| `host` | 2,192 KiB (1.04 ms) | 2,244 KiB (3.99 ms) | 2,196 KiB (29.37 ms) | +4 KiB |

## 3-way timed results

Methodology: 1 warmup + 7 timed trials per workload, rotated engine execution
order each round, 16 MiB scanned per process run, pinned to CPU `1`. Raw per-trial
data was written to `build/bench-3way-results.json` (local untracked artifact).

| Workload | File / repeats / tokens | Engine | MiB/s med [min, max] (IQR) | Mtok/s | Wall ms med | CPU ms (u/s) | Peak RSS MiB med (max) | vs `tsrs` | vs `host` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `small` (mixed LF) | 64 KiB, r=256, 14,755 tok/pass | `tsrs` | 207.1 [205.7, 209.2] (2.2) | 48.83 | 77.35 | 76.92 (76.0/1.0) | 2.64 (2.68) | 1.00x | 0.97x |
| | | `rattle` | 3.9 [3.9, 4.0] (0.0) | 0.93 | 4,060.00 | 4,044.79 (4,043.8/1.0) | 1.25 (1.25) | 0.02x | 0.02x |
| | | `host` | 212.5 [211.0, 213.4] (1.3) | 50.11 | 75.39 | 74.96 (74.7/0.0) | 2.14 (2.21) | 1.03x | 1.00x |
| `medium` (mixed LF) | 1.00 MiB, r=16, 232,588 tok/pass | `tsrs` | 208.1 [205.7, 210.5] (3.7) | 48.40 | 76.89 | 76.32 (74.5/2.0) | 3.77 (3.79) | 1.00x | 0.98x |
| | | `rattle` | 3.9 [3.9, 3.9] (0.0) | 0.91 | 4,085.21 | 4,069.22 (4,068.2/1.0) | 2.34 (2.34) | 0.02x | 0.02x |
| | | `host` | 212.6 [210.3, 213.5] (2.5) | 49.44 | 75.27 | 74.74 (72.7/2.0) | 3.03 (3.11) | 1.02x | 1.00x |
| `large` (mixed LF) | 8.00 MiB, r=2, 1,840,584 tok/pass | `tsrs` | 198.2 [190.3, 200.2] (4.1) | 45.60 | 80.74 | 80.14 (74.3/5.9) | 10.74 (10.77) | 1.00x | 0.99x |
| | | `rattle` | 3.4 [3.4, 3.5] (0.0) | 0.79 | 4,641.74 | 4,625.37 (4,621.4/5.0) | 9.34 (9.34) | 0.02x | 0.02x |
| | | `host` | 200.4 [199.4, 201.8] (1.5) | 46.10 | 79.86 | 79.32 (73.2/5.9) | 10.24 (10.25) | 1.01x | 1.00x |
| `comment_heavy` (LF) | 2.00 MiB, r=8, 35,119 tok/pass | `tsrs` | 670.8 [656.5, 674.0] (10.0) | 11.78 | 23.85 | 23.54 (21.9/2.0) | 4.61 (4.72) | 1.00x | 1.21x |
| | | `rattle` | 9.6 [9.6, 9.6] (0.0) | 0.17 | 1,672.00 | 1,666.29 (1,664.3/1.0) | 3.21 (3.22) | 0.01x | 0.02x |
| | | `host` | 556.0 [554.6, 561.9] (2.7) | 9.76 | 28.78 | 28.47 (26.5/2.0) | 3.92 (4.11) | 0.83x | 1.00x |
| `identifier_keyword` (LF) | 2.00 MiB, r=8, 426,132 tok/pass | `tsrs` | 250.0 [246.1, 251.6] (2.6) | 53.25 | 64.02 | 63.54 (61.6/2.0) | 4.63 (4.68) | 1.00x | 1.06x |
| | | `rattle` | 4.2 [4.2, 4.2] (0.0) | 0.89 | 3,843.36 | 3,829.24 (3,828.2/2.0) | 3.22 (3.45) | 0.02x | 0.02x |
| | | `host` | 234.8 [231.8, 236.9] (3.1) | 50.02 | 68.16 | 67.68 (66.1/1.0) | 3.92 (4.11) | 0.94x | 1.00x |
| `crlf` (mixed CRLF) | 2.00 MiB, r=8, 449,831 tok/pass | `tsrs` | 209.7 [206.1, 212.7] (4.3) | 47.16 | 76.31 | 75.79 (73.1/2.9) | 4.60 (4.66) | 1.00x | 0.97x |
| | | `rattle` | 3.9 [3.9, 3.9] (0.0) | 0.88 | 4,072.14 | 4,057.86 (4,055.9/1.0) | 3.21 (3.22) | 0.02x | 0.02x |
| | | `host` | 215.8 [212.7, 217.1] (1.5) | 48.53 | 74.15 | 73.64 (71.0/2.9) | 3.92 (4.11) | 1.03x | 1.00x |

## Summary & caveats

- **Algorithm vs backend**: the `host` (`rustc -O`) control matches or slightly beats `tsrs` on mixed workloads (`1.01x–1.03x`), trails on `identifier_keyword` (`0.94x`), and trails on `comment_heavy` (`0.83x`). Native `rattle` runs at `0.014x–0.019x` of `tsrs` (`0.017x–0.019x` of `host`, roughly 53–70x slower), isolating the throughput gap to the **unoptimized stage 0 backend** rather than the scanner algorithm.
- **Peak RSS**: `rattle` has the lowest peak RSS on every workload (~0.6–0.9 MiB below `host` and ~1.4 MiB below `tsrs`); `host` is ~0.5–0.7 MiB below `tsrs`.
- **Scope limit**: these numbers measure a **plain skip-trivia `(kind, start, end)` subset** with no rescans (no regex/template/JSX/JSDoc rescans, no parser/binder/checker, and no token-value materialization beyond what each scanner computes internally). Upstream `tsrs` also supports full Unicode, diagnostics, comment directives, and parser-driven rescans.
- **Build & contention limits**: `build/rts` is an unoptimized stage 0 build (`--unproved`) whereas `build/rts-host` (`rustc -O`) and `build/tsrs-scan` (`opt-level=3`, fat LTO) are optimized release builds. Measurements ran on a shared host with a concurrent `antt` process (~103% CPU), though pinned to CPU `1` with tight IQRs.
- **Workload verification note**: `large` (8 MiB, `repeats=2`) did not re-parse the full `REPEATS=0` dump in Python; it still verified `REPEATS=1` and cumulative `REPEATS=2` agreement across all three engines.
