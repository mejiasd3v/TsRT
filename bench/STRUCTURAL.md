# Structural Coverage Benchmark Results (`e911fe8`)

Matched 3-way structural-subset benchmarks comparing pinned upstream TSRS, native
TsRT (`rattle`, stage5 `-O3`), and `rustc -O` dialect host (`host`) across the
five deterministic workloads in [`bench/structural_workloads.py`](structural_workloads.py)
(`object_literals`, `typed_arrays`, `interfaces_aliases`, `nested_points`, and
`structural_heldout_large`).

## Measured Revision, Toolchain & Binaries

- **Product source**: `e911fe8` (`e911fe8 Fix shorthand type-only TS2693 and same-function early-read TS2448/TS2454 diagnostics`). Harness JSON recorded repo HEAD `b5a019babf80364fa109db3223226a1ba366baac`, which differs from `e911fe8` only in `README.md` (`git diff --stat e911fe8..b5a019b -- src/` is empty).
- **TSRS upstream pin**: `.tools/tsrs` at `9551cbe0ec390411cd563b46068ea008ab336dfb` (clean tracked tree).
- **TSRS standalone release adapters**: built via `./bench/build-tsrs-checker.sh` (`bench/tsrs_check.rs`, `92bdbdd`) and `./bench/build-tsrs-emitter.sh` (`bench/tsrs_emit.rs`, `6deed34`) with `Cargo.lock` seeded from `.tools/tsrs/Cargo.lock` (`e95bf8cfdc5be791b93993e905290a80a7d79d6c214103154280598fc0425b3f`), offline `cargo build --release --offline`, `opt-level = 3`, `lto = "fat"`, `codegen-units = 1`, `mimalloc-safe`, `rustc 1.100.1 (20ddd0171 2026-11-25)`. (Each generated workspace rewrites its local `Cargo.lock` header for its standalone crate while keeping transitive dependencies locked from the seed.)
- **Rattle build**: revision `3237c1496bb7566637d2bacf51c67d8c984d4e56` (`stage5-installed`, `.tools/rattle/rattle/build/rattle`, compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`), flags `build --unproved -O3 --whole-program --no-fallback --notes --crate-name rts --library-crates core,os,access,heap,global,alloc,std --threads 2`, `o3_declined_note=none`, `elapsed_s=2.521`. **Unproved build**: no theorem covers `build/rts-o3`.
- **Host build**: `./scripts/test-host.sh` (`rustc 1.100.1 (20ddd0171 2026-11-25) -O --edition=2021`).
- **SHA-256 hashes (identical before and after all three benchmark runs; `binaries_unchanged=True`)**:
  - `build/rts-o3`: `94cd46024edeaedd677bcd51ef2f70b39072dcd8dec3a6efe142e73ac6693c45`
  - `build/rts-host`: `9d8d5633fa6ee7df1d435653d2d4e89c682dccda693f1f66acfabd8dbaea9a66`
  - `build/tsrs-emit`: `462573b23bfa786f1dcc213ac6a7885b24d9b7e00cf6b01cb3fc8cdf901f8ee3`
  - `build/tsrs-check`: `1e6fd186bb7078f727f7332024d22c43462e6073655a9b8b86eb813404de44ad`
  - `build/tsrs-bind`: `f6e7ed41f87be6b7773766d224836b581ea50ec7eed46e7b4d794f16a6df772e`
  - `build/tsrs-parse`: `cf6117ba23709b4ba993c24ecff86d60e6297d796c2d84f5d3b01535b0fb01b5`
  - `build/tsrs-scan`: `48a83065416f1ab9ec51bdf9fecf3f34e6026e45cb0f7f0d8098cfd5a66722d4`

## Environment & Parameters

- **Host**: `z440`, `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`, `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz`, Python `3.14.10`
- **Pinning & RSS**: CPU `7`, `rss_source=c_wait4_shim`
- **Trials**: `2` warmups + `9` rotated trials per workload/engine
- **Phase target**: `--target-mib 4` (`repeats=16` for 256 KiB workloads, `repeats=4` for 1 MiB `structural_heldout_large`)
- **Total benchmark elapsed wall time**: **`161.317 s`** (`wall`: `12.117 s`, `emit-time`: `92.067 s`, `check-time`: `57.133 s`)
- **Raw JSON reports** (gitignored): `build/coverage/final-wall.json`, `build/coverage/final-emit-time.json`, `build/coverage/final-check-time.json`

## Pre-Benchmark Verification Gates (0 skips)

All gates passed against the exact final root binaries above:

- `python3 tests/differential.py --compiler build/rts-o3`: **PASS** (`21 fixtures, 0 failures`, `Checked 1 supported array input`, `Checked 3 unsupported inputs`).
- `python3 tests/test_keywords.py --engine build/rts-o3 --tsrs build/tsrs-scan`: **PASS** (`1858` cases, `85/85` same-slot collisions, `87` cross-length collisions).
- `python3 tests/test_comments.py --engine build/rts-o3 --tsrs build/tsrs-scan`: **PASS** (`34` checks).
- `python3 tests/test_literals.py --engine build/rts-o3 --tsrs build/tsrs-scan`: **PASS** (`41` checks: `invalid=23, valid=18, tsrs=True, tsc=True`).
- `python3 bench/bench.py --diff-only --arena-check --cpu 7 --tsrs build/tsrs-scan --host build/rts-host --engine rattle-o3=build/rts-o3 --reference tsrs`: **PASS** (`23/23`; `arena_alloc.ts` RSS delta `tsrs -32 KiB`, `host +8 KiB`, `rattle-o3 +44 KiB`).
- `python3 bench/bench_parser.py --diff-only --cpu 7 --tsrs build/tsrs-parse --rattle build/rts-o3 --host build/rts-host`: **PASS** (`valid 34/34, invalid 34/34`).
- `python3 bench/bench_binder.py --diff-only --verify-tsc --bind-time --cpu 7 --tsrs build/tsrs-bind --rattle build/rts-o3 --host build/rts-host`: **PASS** (`tsc 7.1.2 54/54`, `valid/checker 57/57, conflicts 24/24, syntax-invalid 34/34`).
- `python3 bench/bench_checker.py --suite structural --diff-only --verify-tsc --check-time --cpu 7 --tsrs build/tsrs-check --rattle build/rts-o3 --host build/rts-host`: **PASS** (`tsc 7.1.2 38/38`, `valid 13/13, errors 20/20, syntax-invalid 34/34`, CLI `4/4` × 3 engines, unsupported `3/3`, mutations `12/12` including all 5 structural tail mutations).
- `python3 bench/bench_emitter.py --suite structural --diff-only --emit-time --cpu 7 --tsrs build/tsrs-emit --rattle build/rts-o3 --host build/rts-host`: **PASS** (`valid 22/22, errors 14/14, syntax-invalid 34/34`, CLI `9/9` × 3 engines, unsupported `3/3`).
- Late-injected tail error check (`const __tail_bad: string = 123;\n` appended to each structural workload in temp files): **PASS** (`5/5` exact JS bytes and exact `rc=2` `TS2322` diagnostics across `tsc 7.1.2`, `build/tsrs-emit`, `build/tsrs-check`, `build/rts-o3`, and `build/rts-host`).

## Reproduction Commands

```sh
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh
python3 bench/bench_emitter.py --suite structural --bench-only --mode wall --cpu 7 --warmups 2 --trials 9 --json build/coverage/final-wall.json
python3 bench/bench_emitter.py --suite structural --bench-only --mode emit-time --target-mib 4 --cpu 7 --warmups 2 --trials 9 --json build/coverage/final-emit-time.json
python3 bench/bench_checker.py --suite structural --bench-only --check-time --target-mib 4 --cpu 7 --warmups 2 --trials 9 --json build/coverage/final-check-time.json
```

## Results (medians; IQRs in parentheses)

### 1. End-to-End One-Shot CLI Wall Time (`--mode wall`, `12.117 s` elapsed)

Every workload was validated byte-for-byte against strict pinned `tsc 7.1.2` (`validated=tsc_exact`).

| Workload (in / out JS / `js_sha256`) | Engine | Wall ms (IQR) | CPU ms (user / sys) | Peak RSS KiB (MiB, IQR KiB) | in MiB/s (IQR) | ns/inB | vs `tsrs` | vs `host` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `object_literals` (262,312 B / 238,715 B / `ca6710b2c36e`) | `tsrs` | 69.07 (0.49) | 68.51 (60.73 / 7.85) | 21,236 (20.74, 230) | 3.62 (0.03) | 263.31 | 1.00x | 0.11x |
| | **`rattle`** | **6.95 (0.03)** | **6.76 (5.64 / 1.13)** | **3,652 (3.57, 0)** | **35.97 (0.18)** | **26.51** | **9.93x** | **1.08x** |
| | `host` | 7.49 (0.09) | 7.30 (5.44 / 1.82) | 5,144 (5.02, 246) | 33.41 (0.38) | 28.55 | 9.22x | 1.00x |
| `typed_arrays` (262,491 B / 223,349 B / `4e8758697253`) | `tsrs` | 68.20 (1.16) | 67.62 (62.61 / 4.95) | 19,736 (19.27, 138) | 3.67 (0.06) | 259.82 | 1.00x | 0.10x |
| | **`rattle`** | **6.57 (0.04)** | **6.40 (5.38 / 1.07)** | **3,428 (3.35, 0)** | **38.11 (0.24)** | **25.03** | **10.38x** | **1.08x** |
| | `host` | 7.12 (0.05) | 6.93 (4.94 / 1.98) | 4,692 (4.58, 236) | 35.14 (0.24) | 27.14 | 9.57x | 1.00x |
| `interfaces_aliases` (262,326 B / 135,838 B / `0da215f894bc`) | `tsrs` | 70.27 (0.42) | 69.67 (63.08 / 6.84) | 18,612 (18.18, 218) | 3.56 (0.02) | 267.88 | 1.00x | 0.10x |
| | **`rattle`** | **6.15 (0.13)** | **5.96 (4.93 / 1.00)** | **3,428 (3.35, 0)** | **40.67 (0.88)** | **23.45** | **11.42x** | **1.10x** |
| | `host` | 6.75 (0.07) | 6.56 (5.46 / 1.12) | 4,976 (4.86, 236) | 37.09 (0.36) | 25.71 | 10.42x | 1.00x |
| `nested_points` (262,288 B / 169,404 B / `18a10dd639ed`) | `tsrs` | 92.49 (1.13) | 91.80 (85.36 / 7.00) | 21,528 (21.02, 112) | 2.70 (0.03) | 352.64 | 1.00x | 0.08x |
| | **`rattle`** | **7.13 (0.06)** | **6.94 (4.97 / 1.97)** | **3,652 (3.57, 0)** | **35.07 (0.31)** | **27.19** | **12.97x** | **1.08x** |
| | `host` | 7.74 (0.01) | 7.54 (5.66 / 1.89) | 5,140 (5.02, 238) | 32.33 (0.06) | 29.50 | 11.96x | 1.00x |
| `structural_heldout_large` (1,048,794 B / 749,003 B / `b55696ece46d`) | `tsrs` | 453.19 (2.67) | 450.47 (434.01 / 16.90) | 42,440 (41.45, 172) | 2.21 (0.01) | 432.10 | 1.00x | 0.05x |
| | **`rattle`** | **23.82 (0.55)** | **23.49 (19.45 / 4.10)** | **11,940 (11.66, 0)** | **42.00 (0.99)** | **22.71** | **19.03x** | **1.03x** |
| | `host` | 24.44 (0.42) | 24.11 (17.95 / 5.99) | 12,532 (12.24, 254) | 40.92 (0.69) | 23.30 | 18.54x | 1.00x |

### 2. Isolated Transform + Print Phase (`--mode emit-time`, `target=4.0 MiB/run`, `92.067 s` elapsed)

Times only JS transform and print after semantic checking on each fresh iteration (outside IO, parse/bind/check, checksum, and teardown).

| Workload (repeats / total in / total JS / checksum) | Engine | Emit ms (IQR) | in MiB/s (IQR) | out MiB/s (IQR) | ns/inB | ns/outB | vs `tsrs` | vs `host` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `object_literals` (16 / 4,196,992 B / 3,819,440 B / `1200795295135554304`) | `tsrs` | 498.929 (1.543) | 8.02 (0.02) | 7.30 (0.02) | 118.88 | 130.63 | 1.00x | 0.04x |
| | **`rattle`** | **21.081 (0.036)** | **189.86 (0.32)** | **172.78 (0.29)** | **5.02** | **5.52** | **23.67x** | **0.92x** |
| | `host` | 19.315 (0.061) | 207.23 (0.65) | 188.58 (0.59) | 4.60 | 5.06 | 25.83x | 1.00x |
| `typed_arrays` (16 / 4,199,856 B / 3,573,584 B / `16718989231619327744`) | `tsrs` | 485.815 (2.119) | 8.24 (0.04) | 7.02 (0.03) | 115.67 | 135.95 | 1.00x | 0.04x |
| | **`rattle`** | **22.073 (0.023)** | **181.46 (0.19)** | **154.40 (0.16)** | **5.26** | **6.18** | **22.01x** | **0.87x** |
| | `host` | 19.107 (0.161) | 209.63 (1.76) | 178.37 (1.50) | 4.55 | 5.35 | 25.43x | 1.00x |
| `interfaces_aliases` (16 / 4,197,216 B / 2,173,408 B / `15683782491441341264`) | `tsrs` | 318.572 (3.237) | 12.56 (0.13) | 6.51 (0.07) | 75.90 | 146.58 | 1.00x | 0.04x |
| | **`rattle`** | **14.703 (0.021)** | **272.24 (0.38)** | **140.97 (0.20)** | **3.50** | **6.77** | **21.67x** | **0.91x** |
| | `host` | 13.341 (0.037) | 300.03 (0.84) | 155.36 (0.44) | 3.18 | 6.14 | 23.88x | 1.00x |
| `nested_points` (16 / 4,196,608 B / 2,710,464 B / `5995962100633732896`) | `tsrs` | 477.443 (2.173) | 8.38 (0.04) | 5.41 (0.02) | 113.77 | 176.15 | 1.00x | 0.04x |
| | **`rattle`** | **20.645 (0.074)** | **193.86 (0.69)** | **125.21 (0.45)** | **4.92** | **7.62** | **23.13x** | **0.92x** |
| | `host` | 19.075 (0.094) | 209.81 (1.03) | 135.51 (0.67) | 4.55 | 7.04 | 25.03x | 1.00x |
| `structural_heldout_large` (4 / 4,195,176 B / 2,996,012 B / `6429911945598123200`) | `tsrs` | 608.465 (13.272) | 6.58 (0.14) | 4.70 (0.10) | 145.04 | 203.09 | 1.00x | 0.03x |
| | **`rattle`** | **18.797 (0.057)** | **212.85 (0.65)** | **152.00 (0.46)** | **4.48** | **6.27** | **32.37x** | **0.92x** |
| | `host` | 17.350 (0.115) | 230.60 (1.52) | 164.68 (1.09) | 4.14 | 5.79 | 35.07x | 1.00x |

### 3. Isolated Type-Checking Phase (`--check-time`, `target=4.0 MiB/run`, `57.133 s` elapsed)

Times only fresh checker setup and full-source type checking / diagnostics on an already parsed and bound program (normalized tags `1..=11`, zero rows emitted for `interface`/`type`). All five workloads passed `dump_verified=True`.

| Workload (repeats / rows/pass / total rows / checksum) | Engine | Check ms (IQR) | Mrow/s (IQR) | MiB/s (IQR) | ns/B | ns/row | vs `tsrs` | vs `host` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `object_literals` (16 / 4,381 / 70,096 / `17726730875331790208`) | `tsrs` | 348.25 (8.11) | 0.201 (0.005) | 11.49 (0.26) | 82.98 | 4,968.2 | 1.00x | 0.06x |
| | **`rattle`** | **18.28 (0.09)** | **3.834 (0.019)** | **218.93 (1.09)** | **4.36** | **260.8** | **19.05x** | **1.15x** |
| | `host` | 21.10 (0.08) | 3.322 (0.013) | 189.70 (0.74) | 5.03 | 301.0 | 16.51x | 1.00x |
| `typed_arrays` (16 / 4,146 / 66,336 / `10352791147861203536`) | `tsrs` | 360.95 (3.55) | 0.184 (0.002) | 11.10 (0.11) | 85.94 | 5,441.2 | 1.00x | 0.05x |
| | **`rattle`** | **15.42 (0.09)** | **4.301 (0.024)** | **259.67 (1.45)** | **3.67** | **232.5** | **23.40x** | **1.18x** |
| | `host` | 18.23 (0.10) | 3.640 (0.021) | 219.77 (1.24) | 4.34 | 274.7 | 19.80x | 1.00x |
| `interfaces_aliases` (16 / 3,384 / 54,144 / `5387637639101633568`) | `tsrs` | 562.73 (10.06) | 0.096 (0.002) | 7.11 (0.13) | 134.07 | 10,393.2 | 1.00x | 0.04x |
| | **`rattle`** | **18.12 (0.04)** | **2.988 (0.006)** | **220.91 (0.45)** | **4.32** | **334.7** | **31.06x** | **1.11x** |
| | `host` | 20.13 (0.16) | 2.690 (0.021) | 198.83 (1.55) | 4.80 | 371.8 | 27.95x | 1.00x |
| `nested_points` (16 / 3,852 / 61,632 / `2961415649899372432`) | `tsrs` | 725.38 (15.92) | 0.085 (0.002) | 5.52 (0.12) | 172.85 | 11,769.6 | 1.00x | 0.04x |
| | **`rattle`** | **23.52 (0.05)** | **2.620 (0.005)** | **170.13 (0.34)** | **5.61** | **381.7** | **30.84x** | **1.13x** |
| | `host` | 26.51 (0.11) | 2.325 (0.009) | 150.98 (0.60) | 6.32 | 430.1 | 27.36x | 1.00x |
| `structural_heldout_large` (4 / 16,094 / 64,376 / `2812357615255553872`) | `tsrs` | 1,011.62 (11.92) | 0.064 (0.001) | 3.95 (0.05) | 241.14 | 15,714.2 | 1.00x | 0.04x |
| | **`rattle`** | **18.47 (0.13)** | **3.486 (0.024)** | **216.62 (1.51)** | **4.40** | **286.9** | **54.77x** | **1.13x** |
| | `host` | 20.87 (0.29) | 3.085 (0.042) | 191.70 (2.64) | 4.97 | 324.2 | 48.47x | 1.00x |

## Summary Observations

- Zero slowdowns vs `tsrs` on any workload or mode:
  - End-to-end `wall`: `rattle` **9.93x–19.03x** faster than `tsrs` (and **1.03x–1.10x** faster than `host`).
  - Isolated `emit-time`: `rattle` **21.67x–32.37x** faster than `tsrs` (`host` is **1.08x–1.15x** faster than `rattle` on isolated transform+print).
  - Isolated `check-time`: `rattle` **19.05x–54.77x** faster than `tsrs` (and **1.11x–1.18x** faster than `host`).
- Peak RSS (`wall`): `rattle` uses `3.35–3.57 MiB` on 256 KiB workloads and `11.66 MiB` on the 1 MiB heldout, vs `18.18–21.02 MiB` / `41.45 MiB` for `tsrs` and `4.58–5.02 MiB` / `12.24 MiB` for `host`.

## Limitations & Scope Caveats

- **Shared synthetic single-file subset only**: workloads are deterministic ASCII scripts generated by `bench/structural_workloads.py` inside TsRT's supported structural subset (non-generic interfaces with single-base `extends`, type aliases, inline object types, array types, object/array literals, shorthand properties, element access, `.length`, and contextual `type`). They are **not** representative of arbitrary real-world TypeScript codebases, so these numbers make **no general TypeScript language speedup claim**.
- **Minimal library preload**: both `tsrs-check` and `tsrs-emit` preload a synthetic 12-interface minimal declaration file (matching `Array<T>` `length: number; [n: number]: T;` and ES2026 `Error.isError`) rather than full `lib.*.d.ts`.
- **TSRS does more per-pass work**: upstream TSRS maintains richer AST/symbol/CFG metadata, broader diagnostic/transform pipelines, and full-language hooks even on the shared subset.
- **Peak RSS caveats**: Linux `ru_maxrss` batches deferred split-RSS accounting at ~200–260 KiB granularity, and allocator/binary baselines differ (static Rattle binary vs dynamic `rustc` host vs `mimalloc-safe` TSRS).
- **Unproved Rattle build**: `build/rts-o3` is compiled with `--unproved`; no formal proof covers the binary.
