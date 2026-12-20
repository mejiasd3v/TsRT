# 3-Way Scanner Benchmark Results

Comparison of the plain skip-trivia TypeScript scanner (`kind`, `start`, `end`
byte spans; no rescans) across upstream `tsrs`, host `rustc -O`, and native
Rattle builds. The current confirmed run (`58aec19`) is directly below; the
superseded buggy `824a006` SWAR run (see `*+/` borrow note), the `b399fc0`
packed-keyword run, the `b8b3bc3` span run, the `043e783` dispatch run, and
Sections 1–3 are preserved as **historical runs** (Sections 1–3 predate
`bench/corpus/dispatch_boundaries.ts`, added in `043e783`).

---

## Current Confirmation — Borrow-Free SWAR Comment Scanning (`58aec19`, 64 MiB × 6 workloads)

Supersedes the buggy `824a006` run below. Fixes the confirmed `*+/`
false-positive block-comment close in `find_block_close` caused by Mycroft
zero-byte borrowing from `'*'` (`0x2A`) into `'+'` (`0x2B`) in the old
`swar_eq_mask`.

- **Repo commit**: `58aec19b6d2ded4a1e4f93352fed193169ca5e97` (atop `53c2b3a` / `824a006`; Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`, `stage5-installed`, `--unproved -O3 --whole-program --no-fallback --threads 2`, `o3_declined_note=none`, `elapsed_s=1.490`)
- **Fix diff**: `src/scanner.rt` `+8 -3` (exact borrow-free `swar_eq_mask` across all byte-equality and `*/` pair masks; drops unused `SWAR_LO`) and `tests/test_comments.py` `+52` (focused `*+/`, `*++/`, `**+/`, consecutive chain, CRLF/U+2028/U+2029, same-word real `*/`, and unterminated regressions across 8/16-byte alignments).
- **Benchmark JSON**: `build/bench-comments-fixed.json` (local untracked artifact, `ok=True`, exit status `0`, 64 MiB/run, 2 warmups, 9 trials, **pinned CPU `7`**, `rss_source=c_wait4_shim`, unmodified `bench/bench.py`)
- **Wall time**: `55.353 s` total benchmark command wall time (`exit_status=0`); sum of timed trials = **`39.649 s`** (6 workloads × 4 engines × 9 trials); `loadavg` `3.24 2.27 2.29` before → `2.09 2.11 2.23` after.
- **Environment**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`, `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (z440).
- **Engines & SHA-256** (prior `b399fc0` builds preserved as `build/rts-o3-pre-comments`, `build/rts-o3-pre-comments.meta`, `build/rts-host-pre-comments`):
  - **`tsrs`**: `build/tsrs-scan` (`48a83065416f1ab9ec51bdf9fecf3f34e6026e45cb0f7f0d8098cfd5a66722d4`)
  - **`pre-o3`**: `build/rts-o3-pre-comments` (`5e75c9e361515d811b7e6c801ff9589a9ae76cc26b17209b16daf460fa4aac02`)
  - **`host`**: `build/rts-host` (`0b4d472702419b18e0643ae956ba3d2c43e5610a86c3ba353b414acc5de131e4`)
  - **`rts-o3`**: `build/rts-o3` (`8fcc23e87388922ed4ab181f555abad45f4004f8d11c76098d4bfb2496a8d005`)

### Commands

```sh
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh
python3 tests/differential.py --compiler build/rts-o3
python3 tests/test_comments.py --engine build/rts-o3 --error-ref build/rts-o3-pre-comments
python3 tests/test_comments.py --engine build/rts-host --error-ref build/rts-host-pre-comments
python3 tests/test_keywords.py --engine build/rts-o3 --error-ref build/rts-o3-pre-comments
python3 tests/test_keywords.py --engine build/rts-host --error-ref build/rts-host-pre-comments
python3 bench/bench.py \
  --engine tsrs="$PWD/build/tsrs-scan" \
  --engine pre-o3="$PWD/build/rts-o3-pre-comments" \
  --engine host="$PWD/build/rts-host" \
  --engine rts-o3="$PWD/build/rts-o3" \
  --reference tsrs \
  --arena-check \
  --workloads small,medium,large,comment_heavy,identifier_keyword,crlf \
  --target-mib 64 \
  --warmups 2 \
  --trials 9 \
  --cpu 7 \
  --json build/bench-comments-fixed.json
```

### 64 MiB 4-engine results (2 warmups + 9 trials, rotated order, CPU `7`)

| Workload | `tsrs` MiB/s (wall ms) | `pre-o3` MiB/s (wall ms) | `host` MiB/s (wall ms) | **`rts-o3` MiB/s (IQR, wall ms)** | vs `pre-o3` | vs `host` | vs `tsrs` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `small` | 209.9 (304.98) | 355.5 (180.05) | 313.7 (204.06) | **361.3 (1.1, 177.17)** | **1.02x** | **1.15x** | **1.72x** |
| `medium` | 213.2 (300.27) | 359.9 (177.87) | 317.4 (201.67) | **366.0 (1.4, 174.87)** | **1.02x** | **1.15x** | **1.72x** |
| `large` | 211.9 (302.05) | 353.0 (181.30) | 313.1 (204.45) | **358.0 (3.0, 178.79)** | **1.01x** | **1.14x** | **1.69x** |
| `comment_heavy` | 724.8 (88.29) | 713.1 (89.75) | 1781.8 (35.92) | **1993.2 (55.7, 32.11)** | **2.80x** | **1.12x** | **2.75x** |
| `identifier_keyword` | 257.9 (248.19) | 430.6 (148.67) | 361.1 (177.28) | **430.4 (1.4, 148.73)** | **1.00x** | **1.19x** | **1.67x** |
| `crlf` | 217.2 (294.71) | 362.4 (176.62) | 321.0 (199.38) | **368.6 (1.2, 173.67)** | **1.02x** | **1.15x** | **1.70x** |

Peak RSS (`rts-o3` vs `host` vs `tsrs`): `small` `0.50 / 2.16 / 2.64` MiB, `medium` `0.88 / 3.25 / 3.77` MiB, `large` `7.88 / 10.25 / 10.71` MiB, `comment_heavy` `1.97 / 3.93 / 4.64` MiB, `identifier_keyword` `1.97 / 3.98 / 4.61` MiB, `crlf` `1.97 / 3.96 / 4.64` MiB.

### Correctness, differential probes & limitations

- `./scripts/test-host.sh` and `python3 tests/differential.py --compiler build/rts-o3`: `Checked 3 unsupported inputs`, `13 fixtures, 0 failures`.
- 4-way scanner differential (`bench/bench.py`): **PASS (20/20)**.
- `tests/test_comments.py` (with `--error-ref` against `*-pre-comments`): **PASS (40 checks)** on both `build/rts-o3` and `build/rts-host` (reproduced `*+/` failure on buggy `824a006` before fix: `combined` dump length `164,246` vs TSRS `132,999`).
- `tests/test_keywords.py` (with `--error-ref` against `*-pre-comments`): **PASS (1,846 cases)** on both `build/rts-o3` and `build/rts-host`.
- Full-state differential probes vs `b399fc0` (`kind`, `start`, `end`, `full_start`, `flags`, `text`/`error`, post-EOF/error idempotency, `re_scan_greater_than_token`):
  - `rustc -O`: **PASS (118,059 / 118,059)** — `18,059` explicit adversarial (`*+/`, `*++/`, borrow neighbors across all ASCII `0..=127` and alignments `0..=24`, same-word real `*/`, CRLF/U+2028/U+2029, JSDoc, star runs) + `50,000` fuzz with `*+/` + `50,000` fuzz without `+`.
  - Native Rattle `-O3`: **PASS (1,734 / 1,734)** — `734` explicit + `1,000` seeded random streams including `*+/`.
- Arena check (`bench/corpus/arena_alloc.ts`, `r=1 → 100 → 1000`): `tsrs` `2,676 → 2,744 → 2,696 KiB (+20 KiB)`, `pre-o3` `492 → 516 → 516 KiB (+24 KiB)`, `host` `2,236 → 2,188 → 2,268 KiB (+32 KiB)`, `rts-o3` `516 → 516 → 496 KiB (-20 KiB)`.
- **Scope & limits**:
  - Borrow-free `swar_eq_mask` adds 1 ALU op per mask; `comment_heavy` shows `IQR = 55.7 MiB/s` on a shared host (`loadavg` `3.24` before → `2.09` after, `schedutil`), still `2.75x` TSRS (`1993.2` vs `724.8` MiB/s) and `2.80x` `pre-o3` (`713.1` MiB/s).
  - Rattle `-O3` reports `note: rts::scanner::find_block_close stays a call in rts::scanner::impl-Scanner-a::scan_slash_trivia (the MIR optimizer: it recurses, or is too large for this call)`.
  - `swar_line_hit` stops on `0x0B`/`0x0C` (VT/FF) as harmless false positives; `src/main.rt`'s `advance_line_col` only counts ASCII LF/CR for `token.line`.
  - Native Rattle build is `--unproved`; `large` skips Python `REPEATS=0` dump re-parse (still checked via `REPEATS=1` and cumulative checksums).

---

## Historical Confirmation — Bounded SWAR Comment Scanning (`824a006`, **SUPERSEDED — `*+/` borrow bug**, 64 MiB × 6 workloads)

> **Known bug (fixed in `58aec19`)**: `824a006`'s Mycroft `swar_eq_mask`
> borrowed from `'*'` (`0x2A`) into `'+'` (`0x2B`), causing `find_block_close`
> to falsely treat `*+/` inside a single 8-byte word after a line break as
> `*/` (reproduced on `/*\n *+/ */z`, `/*\r\n**+/*/x`, `//a\n/* *+/ y */z`;
> `1,166 / 18,059` explicit and `374 / 50,000` fuzz failures vs `b399fc0`).
> Measurements below are preserved only as historical context and are
> superseded by `58aec19` above.

- **Repo commit**: `824a006601a517e28d50bc7e057ea2e87826e842` (atop `3d682e3` / `b399fc0`; Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`, `stage5-installed`, `--unproved -O3 --whole-program --no-fallback --threads 2`, `o3_declined_note=none`, `elapsed_s=1.507`)
- **Scanner diff**: `src/scanner.rt` `+321 -33` (`net +288` LOC; zero `unsafe`, bounded `pos <= len - 8` / `pos <= len - 16` word reads, scalar tail for `< 8` bytes).
- **Benchmark JSON**: `build/bench-comments-final.json` (local untracked artifact, `ok=True`, exit status `0`, 64 MiB/run, 2 warmups, 9 trials, **pinned CPU `7`**, `rss_source=c_wait4_shim`, unmodified `bench/bench.py`)
- **Wall time**: `56.309 s` total benchmark command wall time (`exit_status=0`); sum of timed trials = **`40.232 s`** (6 workloads × 4 engines × 9 trials); `loadavg` `1.77 1.76 2.36` before → `1.61 1.72 2.31` after.
- **Environment**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`, `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (z440).
- **Engines & SHA-256** (prior `b399fc0` builds preserved as `build/rts-o3-pre-comments`, `build/rts-o3-pre-comments.meta`, `build/rts-host-pre-comments`):
  - **`tsrs`**: `build/tsrs-scan` (`48a83065416f1ab9ec51bdf9fecf3f34e6026e45cb0f7f0d8098cfd5a66722d4`)
  - **`pre-o3`**: `build/rts-o3-pre-comments` (`5e75c9e361515d811b7e6c801ff9589a9ae76cc26b17209b16daf460fa4aac02`)
  - **`host`**: `build/rts-host` (`5c0ebf574e4a`)
  - **`rts-o3`**: `build/rts-o3` (`d69bd2bfc2e744d0648f89a61319357dad58c96d1d0978aaff1dcd5430cfd149`)

### Commands

```sh
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh
python3 tests/differential.py --compiler build/rts-o3
python3 tests/test_comments.py --engine build/rts-o3 --error-ref build/rts-o3-pre-comments
python3 tests/test_comments.py --engine build/rts-host --error-ref build/rts-host-pre-comments
python3 tests/test_keywords.py --engine build/rts-o3 --error-ref build/rts-o3-pre-comments
python3 tests/test_keywords.py --engine build/rts-host --error-ref build/rts-host-pre-comments
python3 bench/bench.py \
  --engine tsrs="$PWD/build/tsrs-scan" \
  --engine pre-o3="$PWD/build/rts-o3-pre-comments" \
  --engine host="$PWD/build/rts-host" \
  --engine rts-o3="$PWD/build/rts-o3" \
  --reference tsrs \
  --arena-check \
  --workloads small,medium,large,comment_heavy,identifier_keyword,crlf \
  --target-mib 64 \
  --warmups 2 \
  --trials 9 \
  --cpu 7 \
  --json build/bench-comments-final.json
```

### 64 MiB 4-engine results (2 warmups + 9 trials, rotated order, CPU `7`)

| Workload | `tsrs` MiB/s (wall ms) | `pre-o3` MiB/s (wall ms) | `host` MiB/s (wall ms) | **`rts-o3` MiB/s (IQR, wall ms)** | vs `pre-o3` | vs `host` | vs `tsrs` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `small` | 209.4 (305.65) | 353.6 (181.02) | 312.4 (204.87) | **358.7 (2.5, 178.45)** | **1.01x** | **1.15x** | **1.71x** |
| `medium` | 212.1 (301.76) | 358.4 (178.61) | 314.2 (203.70) | **364.0 (1.3, 175.83)** | **1.02x** | **1.16x** | **1.72x** |
| `large` | 211.3 (302.95) | 351.6 (182.05) | 311.3 (205.59) | **357.0 (4.0, 179.27)** | **1.02x** | **1.15x** | **1.69x** |
| `comment_heavy` | 721.7 (88.68) | 713.2 (89.74) | 1830.2 (34.97) | **2158.1 (19.4, 29.66)** | **3.03x** | **1.18x** | **2.99x** |
| `identifier_keyword` | 257.9 (248.19) | 429.0 (149.22) | 362.8 (176.47) | **428.4 (2.7, 149.42)** | **1.00x** | **1.18x** | **1.66x** |
| `crlf` | 201.5 (317.67) | 355.6 (179.99) | 314.6 (203.44) | **349.8 (57.4, 183.00)** | **0.98x** | **1.11x** | **1.74x** |

Peak RSS (`rts-o3` vs `host` vs `tsrs`): `small` `0.49 / 2.18 / 2.64` MiB, `medium` `0.88 / 3.25 / 3.73` MiB, `large` `7.88 / 10.25 / 10.76` MiB, `comment_heavy` `1.97 / 3.94 / 4.62` MiB, `identifier_keyword` `1.97 / 3.97 / 4.61` MiB, `crlf` `1.97 / 4.12 / 4.65` MiB.

### Correctness, microprofiles & limitations

- `./scripts/test-host.sh` and `python3 tests/differential.py --compiler build/rts-o3`: `Checked 3 unsupported inputs`, `13 fixtures, 0 failures`.
- 4-way scanner differential (`bench/bench.py`): **PASS (20/20)**.
- `tests/test_comments.py` (with `--error-ref` against `*-pre-comments`): **PASS (34 checks)** on both `build/rts-o3` and `build/rts-host` (28 checks on `pre-o3` before update). Covers 8/16-byte alignment, LF/CR/CRLF, U+2028/U+2029 and near misses, VT/FF/TAB/NUL, dense/alternating `*` runs, slash operators, EOF, consecutive/unterminated comment diagnostics, and ASCII `return` + comment checks.
- `tests/test_keywords.py` (with `--error-ref` against `*-pre-comments`): **PASS (1,846 cases)** on both `build/rts-o3` and `build/rts-host`.
- Arena check (`bench/corpus/arena_alloc.ts`, `r=1 → 100 → 1000`): `tsrs` `2,672 → 2,684 → 2,692 KiB (+20 KiB)`, `pre-o3` `492 → 508 → 508 KiB (+16 KiB)`, `host` `2,208 → 2,280 → 2,064 KiB (-144 KiB)`, `rts-o3` `544 → 512 → 516 KiB (-28 KiB)`.
- Stress / microprofiles (CPU `7`, median of 5 runs, `rts-o3` vs `pre-o3` vs `tsrs`): `dense_stars_pre_nl` `1556.1 / 689.4 / 215.4` MiB/s, `dense_stars_post_nl` `1559.1 / 687.1 / 722.7`, `alt_stars_pre_nl` `1890.2 / 773.6 / 342.2`, `alt_stars_post_nl` `1546.6 / 781.2 / 1450.6`, `ml_stars_in` `1190.9 / 707.8 / 252.6`, `ml_stars_nl` `1833.8 / 730.0 / 257.7`, `ml_jsdoc_stars` `2561.5 / 725.7 / 557.3`, `ml_tiny_nl` `531.4 / 410.0 / 203.0`, `sl_tiny_1ch` `482.7 / 319.8 / 218.1`, `sl_tiny_empty` `369.5 / 257.9 / 199.8`, `realistic_mixed` `816.7 / 544.9 / 431.5`.
- **Limitations**:
  - `ml_tiny_in` (`a/*b*/a/*b*/...`): `rts-o3` `248.0` MiB/s vs `pre-o3` `324.4` MiB/s (`0.76x`; still `1.56x` TSRS `158.6`) — even with the 2-byte direct close check, `scan_slash_trivia` spills/restores callee-saved registers and loads SWAR constants on every `/*b*/` call.
  - `crlf` in `bench-comments-final.json` experienced transient scheduling jitter across **all 4 engines** (`IQR`: `tsrs` `23.4`, `pre-o3` `20.6`, `host` `28.6`, `rts-o3` `57.4` MiB/s).
  - `swar_line_hit` stops on `0x0B`/`0x0C` (VT/FF) as harmless false positives; comments dense with `0xE2` characters still check for U+2028/U+2029.
  - `src/main.rt`'s `advance_line_col` only counts ASCII LF/CR for `token.line`, so `tests/test_comments.py` avoids asserting U+2028/U+2029 line-number behavior in compiler mode (scanner `FLAG_PRECEDING_LINE_BREAK` is unaffected).
  - Native Rattle build is `--unproved`; `large` skips Python `REPEATS=0` dump re-parse (still checked via `REPEATS=1` and cumulative checksums).

---

## Historical Confirmation — Packed Keyword Lookup Tables (`b399fc0`, 64 MiB × 6 workloads)

- **Repo commit**: `b399fc0272b6fba4978825508c93701e8d10ce52` (atop `b8b3bc38ebfc4fc3633eed37ba6be5d07d317fb5`; Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`, `stage5-installed`, `--unproved -O3 --whole-program --no-fallback --threads 2`, `o3_declined_note=none`, `elapsed_s=1.440`)
- **TSRS commit**: `9551cbe0ec390411cd563b46068ea008ab336dfb` (keyword tables generated and verified by `scripts/gen_kw_tables.py`)
- **Benchmark JSON**: `build/bench-packed-final.json` (local untracked artifact, `ok=True`, exit status `0`, 64 MiB/run, 2 warmups, 9 trials, **pinned CPU `7`**, `rss_source=c_wait4_shim`)
- **Wall time**: `67.396 s` total command wall time (`exit_status=0`); sum of timed trials = **`49.418 s`** (6 workloads × 4 engines × 9 trials); `loadavg` `0.86 1.27 1.55` before → `1.46 1.39 1.58` after.
- **Environment**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`, `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (z440).
- **Engines & SHA-256** (prior `b8b3bc3` builds preserved as `build/rts-o3-span`, `build/rts-o3-span.meta`, `build/rts-host-span`):
  - **`tsrs`**: `build/tsrs-scan` (`48a83065416f1ab9ec51bdf9fecf3f34e6026e45cb0f7f0d8098cfd5a66722d4`)
  - **`pre-o3`**: `build/rts-o3-pre-dispatch` (`bacee8e068f0be48d190a5b2be24cd8464bf99e7b1982a6f3d5f0fe6b7139198`)
  - **`host`**: `build/rts-host` (`c48b2b674c1c8c557028912ba50e162d21e8e3b3fce5e71655924e6f5493027e`, warning-free)
  - **`rts-o3`**: `build/rts-o3` (`5e75c9e361515d811b7e6c801ff9589a9ae76cc26b17209b16daf460fa4aac02`)

### Commands

```sh
python3 scripts/gen_kw_tables.py --check
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh
python3 tests/differential.py --compiler build/rts-o3
python3 tests/test_keywords.py --engine build/rts-o3 --error-ref build/rts-o3-span
python3 tests/test_keywords.py --engine build/rts-host --error-ref build/rts-host-span
python3 bench/bench.py \
  --engine tsrs="$PWD/build/tsrs-scan" \
  --engine pre-o3="$PWD/build/rts-o3-pre-dispatch" \
  --engine host="$PWD/build/rts-host" \
  --engine rts-o3="$PWD/build/rts-o3" \
  --reference tsrs \
  --arena-check \
  --workloads small,medium,large,comment_heavy,identifier_keyword,crlf \
  --target-mib 64 \
  --warmups 2 \
  --trials 9 \
  --cpu 7 \
  --json build/bench-packed-final.json
```

### 64 MiB 4-engine results (2 warmups + 9 trials, rotated order, CPU `7`)

| Workload | `tsrs` MiB/s (wall ms) | `pre-o3` MiB/s (wall ms) | `host` MiB/s (wall ms) | **`rts-o3` MiB/s (IQR, wall ms)** | vs `pre-o3` | vs `host` | vs `tsrs` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `small` | 210.6 (303.94) | 200.6 (319.16) | 290.2 (220.58) | **355.2 (4.4, 180.23)** | **1.77x** | **1.22x** | **1.69x** |
| `medium` | 213.7 (299.58) | 203.8 (314.08) | 293.3 (218.24) | **360.0 (1.3, 177.80)** | **1.77x** | **1.23x** | **1.68x** |
| `large` | 213.4 (299.89) | 203.2 (315.00) | 289.6 (221.02) | **354.8 (0.8, 180.41)** | **1.75x** | **1.23x** | **1.66x** |
| `comment_heavy` | 726.2 (88.13) | 588.3 (108.78) | 704.6 (90.84) | **715.4 (2.1, 89.47)** | **1.22x** | **1.02x** | **0.99x** |
| `identifier_keyword` | 258.4 (247.73) | 131.4 (487.11) | 344.8 (185.67) | **431.1 (1.4, 148.50)** | **3.28x** | **1.25x** | **1.67x** |
| `crlf` | 218.6 (292.87) | 206.9 (309.32) | 294.7 (217.17) | **362.9 (0.3, 176.38)** | **1.75x** | **1.23x** | **1.66x** |

Peak RSS (`rts-o3` vs `host` vs `tsrs`): `small` `0.50 / 2.15 / 2.64` MiB, `medium` `0.88 / 3.24 / 3.75` MiB, `large` `7.88 / 10.26 / 10.74` MiB, `comment_heavy` `1.97 / 4.14 / 4.62` MiB, `identifier_keyword` `1.97 / 4.12 / 4.61` MiB, `crlf` `1.97 / 4.12 / 4.62` MiB.

### Correctness, arena & scope

- `scripts/gen_kw_tables.py --check`: `OK` (85 keywords, 0 collisions, pinned TSRS `9551cbe0ec390411cd563b46068ea008ab336dfb`).
- `./scripts/test-host.sh` and `python3 tests/differential.py --compiler build/rts-o3`: `Checked 3 unsupported inputs`, `13 fixtures, 0 failures`.
- 4-way scanner differential (`bench/bench.py`, including `bench/corpus/dispatch_boundaries.ts`): **PASS (20/20)**.
- `tests/test_keywords.py` (against `tsrs` with `--error-ref` against `*-span`): **PASS (1,846 cases)** on both `build/rts-o3` and `build/rts-host` (85 keywords, 85/85 same-slot collisions, 87 cross-length collisions, 20 near misses, `0..=12` byte EOF tails, 4/4 error parity).
- Arena check (`bench/corpus/arena_alloc.ts`, `r=1 → 100 → 1000`): `tsrs` `2,716 → 2,712 → 2,688 KiB (-28 KiB)`, `pre-o3` `512 → 496 → 508 KiB (-4 KiB)`, `host` `2,232 → 2,192 → 2,232 KiB (+0 KiB)`, `rts-o3` `508 → 508 → 516 KiB (+8 KiB)`.
- **Scope & limits**: plain skip-trivia ASCII subset only (`kind`, `start`, `end` byte spans; no rescans, Unicode identifiers/escapes, or cooked values); native Rattle build is `--unproved`; fast path guards with overflow-free `bytes.len() - start >= 12` (zero `unsafe`, zero overreads; cold `lookup_keyword_tail` handles `< 12` remaining bytes); `comment_heavy` remains `0.99x` TSRS (`715.4` vs `726.2` MiB/s); `large` skips Python `REPEATS=0` dump re-parse (still checked via `REPEATS=1` and cumulative checksums). Packed arrays are generated from pinned `.tools/tsrs` via `scripts/gen_kw_tables.py` (no duplicate `KEYWORDS`/`KEYWORD_SLOTS` fallback).

---

## Historical Confirmation — 3-State Ident Table + Slice Loop (`b8b3bc3`, 64 MiB × 6 workloads)

- **Repo commit**: `b8b3bc38ebfc4fc3633eed37ba6be5d07d317fb5` (Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`, `stage5-installed`, `--unproved -O3 --whole-program --no-fallback --threads 2`, `o3_declined_note=none`)
- **Benchmark JSON**: `build/lab-span/build/bench-integrated-confirm.json` (local untracked artifact, `ok=True`, 64 MiB/run, 2 warmups, 9 trials, **pinned CPU `5`**)
- **Wall time**: `44.184 s` total command wall time (includes 11 error edge-case checks before `bench.py`); sum of timed trials = **`32.259 s`** (6 workloads × 3 engines × 9 trials).
- **Root binaries refreshed at `b8b3bc3`** (verified **20/20** differential pass vs `tsrs`, `./scripts/test-host.sh` `13 fixtures, 0 failures`, `3 unsupported inputs`; prior `043e783` copies preserved as `build/rts-o3-dispatch`, `build/rts-o3-dispatch.meta`, `build/rts-host-dispatch`):
  - `build/rts-o3`: `e8811e70afd3c3a463274a00cb90d0f96c098a576e49e087155d088f71cc2ac3` (`1.439 s`, `o3_declined_note=none`)
  - `build/rts-host`: `1458e94d152ad8527b8aa10c1486c51de5ab1951f1bb274b66d254a8205a0cdc`
  - Benchmarked lab builds differed only in embedded source/temp paths: `rts-o3-integrated` `1ebf87f65709d344f254b68b909ffc937de3b97cab19a4c21914041c8375aafd`, `rts-host-integrated` `b75ca2b4fa7fefed6e450b4cc4b414cd035542d6507e18e797215073a6de2d0c`.
- **Engines compared**: `tsrs` (`48a83065416f`), `dispatch` (`build/lab-span/build/ref-dispatch/rts-o3` = `build/rts-o3-dispatch`, `c1f5286ae165`), `integrated` (`build/lab-span/build/rts-o3-integrated`, `1ebf87f65709`).

| Workload | `tsrs` MiB/s (wall ms) | `dispatch` MiB/s (wall ms) | **`integrated` MiB/s (IQR, wall ms)** | vs `dispatch` | vs `tsrs` |
| --- | ---: | ---: | ---: | ---: | ---: |
| `identifier_keyword` | 257.6 (248.56) | 368.4 (173.77) | **403.2 (1.1, 158.77)** | **1.09x** | **1.57x** |
| `medium` | 213.0 (300.49) | 333.3 (192.01) | **348.7 (1.4, 183.54)** | **1.05x** | **1.64x** |
| `small` | 211.0 (303.37) | 327.6 (195.41) | **344.6 (1.1, 185.76)** | **1.05x** | **1.63x** |
| `large` | 213.6 (299.69) | 327.1 (195.67) | **342.8 (1.2, 186.70)** | **1.05x** | **1.60x** |
| `comment_heavy` | 726.5 (88.10) | 696.8 (91.85) | **690.1 (3.4, 92.74)** | **0.99x** | **0.95x** |
| `crlf` | 214.7 (298.15) | 328.3 (194.95) | **349.3 (4.1, 183.27)** | **1.06x** | **1.63x** |

- **Scope & limits**: plain skip-trivia ASCII subset only (`kind`, `start`, `end` byte spans; no rescans, Unicode identifiers/escapes, or cooked values); native Rattle build is `--unproved`; `large` skipped full Python `REPEATS=0` dump re-parse (still verified via `REPEATS=1` and cumulative checksums); root `build/rts-o3` was rebuilt after the lab confirmation run (`1.439 s`, `20/20` differential pass, not separately re-timed).

---

## Historical Confirmation — Dispatch / Trivia / Inlining (`043e783`, 64 MiB × 6 workloads)

- **Repo commit**: `043e7838b0239080f4bdedf26e71b451a6342f44` (Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`, `stage5-installed`, `o3_declined_note=none`, `elapsed_s=1.494`)
- **Build & run JSON**: `build/bench-dispatch-all.json` (local untracked artifact, `ok=True`, exit status `0`)
- **Wall time**: `~98.1 s` total command wall time (`30.0 s` foreground + `68.146 s` background completion; exact printed `wall_s` unavailable after terminal log rotation); sum of timed trials = **`49.818 s`** (6 workloads × 4 engines × 9 trials).
- **Environment**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`, `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (28 logical CPUs, 14 cores/socket, 2 threads/core, `schedutil` `1.2–2.6 GHz`, **pinned CPU `7`**), Python `3.14.10`, `rss_source=c_wait4_shim` (parent RSS `43,616 KiB`), `loadavg` `2.22 1.74 1.75` before → `2.08 1.82 1.78` after.
- **Engines & SHA-256**:
  - **`tsrs`**: `build/tsrs-scan` (`9551cbe0ec39`, `566,984` B, `48a83065416f1ab9ec51bdf9fecf3f34e6026e45cb0f7f0d8098cfd5a66722d4`)
  - **`pre-o3`**: `build/rts-o3-pre-dispatch` (`208,136` B, `bacee8e068f0be48d190a5b2be24cd8464bf99e7b1982a6f3d5f0fe6b7139198`)
  - **`host`**: `build/rts-host` (rebuilt at `043e783`, `4,555,240` B, `3f93d75aabd9f6742ba49a954721a99f0185ec7ae43f768c4dbbb2058468f756`)
  - **`rts-o3`**: `build/rts-o3` (rebuilt at `043e783`, `208,520` B, `c1f5286ae165e87b58ca745d16237e0023dfcc9bf0ce19e81d104354c1c0dfad`)

### Commands

```sh
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh
python3 tests/differential.py --compiler build/rts-o3
python3 bench/bench.py \
    --engine tsrs="$PWD/build/tsrs-scan" \
    --engine pre-o3="$PWD/build/rts-o3-pre-dispatch" \
    --engine host="$PWD/build/rts-host" \
    --engine rts-o3="$PWD/build/rts-o3" \
    --reference tsrs \
    --arena-check \
    --workloads small,medium,large,comment_heavy,identifier_keyword,crlf \
    --target-mib 64 \
    --warmups 2 \
    --trials 9 \
    --cpu 7 \
    --json build/bench-dispatch-all.json
```

### Optimization mechanism (`src/scanner.rt`, `+353 / -325` lines)

Baseline `ptrace` profiling of `pre-o3` found a Rattle `-O3` loop-versioning guard (`cmp len, end; jbe slow`) that routed 100% of whitespace through the slow bounds-checked trivia loop (23.5% of `identifier_keyword` and 18.1% of `medium` samples), running two `movabs`/`cmov`/`bt` masks plus memory RMW per byte, inside an un-inlined ~7.8 KiB `scan()`. Commit `043e783`:

1. Removes `Scanner::end` (on `raw.len() > u32::MAX`, sets `bytes = &raw[0..0]` and `error = Some(...)`) so every loop compares directly against `bytes.len()` (also benefiting `scan_slash_trivia`).
2. Replaces the trivia `match` with a `b == b' '` loop, printable-ASCII fast break (`b > b' ' && b < 0x80`), and local register `flags`.
3. Adds a stage0-compatible literal `[Kind; 256]` `SINGLE_CHAR_TOKEN` table for the 12 unconditional single-byte tokens (`(){}[],;:~@>`), marks `scan()` and shared `scan_ident_from()` `#[inline(always)]`, and outlines `scan_non_fast()` plus cold helpers with `#[inline(never)]`.

No `unsafe`, no `lookup_keyword` or `ASCII_IDENT_PART` rewrite, and no `src/main.rt` or harness changes; `nm` confirmed `scan()` and `scan_ident_from()` inline into `rts::scan_bench` (and `lex`).

### Correctness & arena check

- `./scripts/test-host.sh` and `python3 tests/differential.py --compiler build/rts-o3`: `Checked 3 unsupported inputs`, `13 fixtures, 0 failures`.
- 4-way scanner differential (`tests/fixtures/*.ts` + `bench/corpus/*.ts`, including `dispatch_boundaries.ts`): **PASS (20/20)** — byte-for-byte identical dumps and matching `REPEATS=1`/`REPEATS=3` checksums.
- Prior deterministic stress differential (215 valid + 33 invalid inputs): `pre-o3 == rts-o3 == host` on all 215/215 valid and 33/33 invalid cases; 214/215 valid matched `tsrs` identically. **Known pre-existing malformed-input difference vs TSRS**: on `prng_30` (`.251n`, a decimal fraction immediately followed by `n`), `tsrs` emits `8 994 999` while `pre-o3`, `rts-o3`, and `host` all emit `8 994 998` (unchanged to preserve prior TsRT `scan_number` semantics).
- Arena check (`bench/corpus/arena_alloc.ts`, `r=1 → r=100 → r=1000`):
  - `tsrs`: `2,708 KiB (1.18 ms)` → `2,520 KiB (9.36 ms)` → `2,732 KiB (83.46 ms)` (`+24 KiB`)
  - `pre-o3`: `500 KiB (0.46 ms)` → `516 KiB (3.57 ms)` → `540 KiB (29.91 ms)` (`+40 KiB`)
  - `host`: `2,192 KiB (0.97 ms)` → `2,244 KiB (3.31 ms)` → `2,192 KiB (24.70 ms)` (`+0 KiB`)
  - `rts-o3`: `492 KiB (0.51 ms)` → `504 KiB (2.55 ms)` → `516 KiB (21.72 ms)` (`+24 KiB`)

### 64 MiB 4-engine results (2 warmups + 9 trials, rotated order, CPU `7`)

Source: `build/bench-dispatch-all.json`.

| Workload | File / repeats / tok/pass | Engine | MiB/s med [min, max] (IQR) | Mtok/s | Wall ms | CPU ms (u/s) | RSS KiB med (max) | vs `tsrs` | vs `pre-o3` | vs `host` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `small` | 64.1 KiB, r=1023, 14,755 | `tsrs` | 209.2 [196.9, 212.6] (5.5) | 49.33 | 305.99 | 305.05 (304.1/1.0) | 2,724 (2,776) | 1.00x | 1.04x | 0.67x |
| | (64.01 MiB/run) | `pre-o3` | 200.8 [193.2, 202.3] (1.2) | 47.36 | 318.72 | 317.75 (317.4/0.0) | 516 (536) | 0.96x | 1.00x | 0.65x |
| | | `host` | 311.2 [308.8, 313.2] (0.9) | 73.39 | 205.68 | 204.91 (204.0/1.0) | 2,244 (2,292) | 1.49x | 1.55x | 1.00x |
| | | **`rts-o3`** | **327.8** [322.7, 329.9] (2.5) | **77.30** | **195.27** | 194.52 (194.5/0.0) | 508 (544)\* | **1.57x** | **1.63x** | **1.05x** |
| `medium` | 1,024.1 KiB, r=64, 232,588 | `tsrs` | 213.9 [208.5, 215.2] (2.9) | 49.74 | 299.28 | 298.13 (297.1/2.0) | 3,856 (3,900) | 1.00x | 1.05x | 0.67x |
| | (64.01 MiB/run) | `pre-o3` | 204.6 [203.1, 204.8] (1.3) | 47.57 | 312.91 | 311.79 (311.8/1.0) | 1,120 (1,120) | 0.96x | 1.00x | 0.64x |
| | | `host` | 317.2 [314.7, 319.2] (1.8) | 73.77 | 201.79 | 200.92 (199.6/1.0) | 3,128 (3,312) | 1.48x | 1.55x | 1.00x |
| | | **`rts-o3`** | **333.5** [291.2, 334.3] (1.2) | **77.57** | **191.91** | 191.11 (190.3/1.0) | 1,120 (1,120)\* | **1.56x** | **1.63x** | **1.05x** |
| `large` | 8,192.5 KiB, r=8, 1,840,584 | `tsrs` | 212.3 [176.2, 214.4] (2.1) | 48.84 | 301.46 | 300.28 (295.4/6.0) | 11,028 (11,104) | 1.00x | 1.05x | 0.68x |
| | (64.00 MiB/run) | `pre-o3` | 201.6 [189.0, 203.1] (9.6) | 46.39 | 317.43 | 316.23 (310.8/5.0) | 8,064 (8,288)\* | 0.95x | 1.00x | 0.64x |
| | | `host` | 313.4 [301.4, 315.2] (1.9) | 72.11 | 204.19 | 203.31 (197.8/5.0) | 10,292 (10,508) | 1.48x | 1.55x | 1.00x |
| | | **`rts-o3`** | **327.7** [294.2, 328.4] (9.1) | **75.39** | **195.32** | 194.48 (189.6/5.0) | 8,064 (8,288)\* | **1.54x** | **1.63x** | **1.05x** |
| `comment_heavy` | 2,048.0 KiB, r=32, 35,119 | `tsrs` | 725.3 [717.3, 728.5] (8.9) | 12.74 | 88.24 | 87.65 (86.0/2.0) | 4,752 (4,788) | 1.00x | 1.23x | 1.04x |
| | (64.00 MiB/run) | `pre-o3` | 588.2 [585.8, 589.5] (1.3) | 10.33 | 108.80 | 108.14 (107.0/1.0) | 2,016 (2,016)\* | 0.81x | 1.00x | 0.85x |
| | | `host` | 694.7 [685.9, 696.9] (2.1) | 12.20 | 92.13 | 91.48 (89.7/2.0) | 4,068 (4,208) | 0.96x | 1.18x | 1.00x |
| | | **`rts-o3`** | **695.3** [689.1, 696.8] (2.0) | **12.21** | **92.05** | 91.44 (90.4/1.0) | 2,016 (2,016)\* | **0.96x** | **1.18x** | **1.00x** |
| `identifier_keyword` | 2,048.5 KiB, r=32, 426,132 | `tsrs` | 257.8 [253.5, 259.4] (3.1) | 54.92 | 248.27 | 247.06 (245.1/2.0) | 4,728 (4,760) | 1.00x | 1.97x | 0.73x |
| | (64.02 MiB/run) | `pre-o3` | 130.9 [128.3, 153.9] (6.3) | 27.88 | 489.11 | 487.08 (485.1/2.0) | 2,016 (2,016)\* | 0.51x | 1.00x | 0.37x |
| | | `host` | 355.6 [349.5, 357.5] (1.5) | 75.74 | 180.05 | 179.09 (177.1/2.0) | 4,012 (4,204) | 1.38x | 2.72x | 1.00x |
| | | **`rts-o3`** | **368.4** [353.7, 368.8] (0.7) | **78.46** | **173.79** | 172.84 (171.8/1.0) | 2,016 (2,016)\* | **1.43x** | **2.81x** | **1.04x** |
| `crlf` | 2,048.3 KiB, r=32, 449,831 | `tsrs` | 218.5 [213.5, 221.2] (4.5) | 49.14 | 292.94 | 291.74 (289.8/2.0) | 4,744 (4,760) | 1.00x | 1.06x | 0.67x |
| | (64.01 MiB/run) | `pre-o3` | 206.7 [205.0, 207.4] (1.1) | 46.49 | 309.63 | 308.38 (307.1/1.0) | 2,016 (2,016)\* | 0.95x | 1.00x | 0.64x |
| | | `host` | 324.0 [309.1, 324.7] (2.7) | 72.86 | 197.57 | 196.61 (194.6/2.0) | 4,032 (4,204) | 1.48x | 1.57x | 1.00x |
| | | **`rts-o3`** | **332.2** [329.3, 332.7] (2.2) | **74.70** | **192.71** | 191.82 (190.7/1.0) | 2,016 (2,016)\* | **1.52x** | **1.61x** | **1.03x** |

\*Static-pie `rts-o3`/`pre-o3` `ru_maxrss` is subject to Linux deferred split-RSS accounting (reporting `2,016 KiB` on 2 MiB inputs and `8,064 KiB` on the 8 MiB input) and excludes dynamic `ld-linux`/`libc.so.6` mappings; do not interpret low KiB values as allocation savings.

### Scope & limitations

- **Scope**: plain skip-trivia ASCII `(kind, start, end)` subset only (no regex/template/JSX/JSDoc rescans, no Unicode identifiers/escapes, no cooked token values, no parser/binder/checker).
- **Proof & stage0**: built with `--unproved` (no Rattle safety proof verdict). Stage0 compatibility was verified by inspecting `.tools/rattle/rattle/reference/src/Encoding/Constants.antt` and `Names/Attributes.antt`; the multi-minute AnTT stage0 build was not re-run.
- **Verification & host caveats**: `large` (`8.00 MiB`, `r=8`) skips full Python `REPEATS=0` dump re-parse (still verified via `REPEATS=1` and cumulative `REPEATS=8`). Runs executed on a shared host with `schedutil` frequency scaling (`loadavg ~2.1–2.2`).
- **Known `.251n` diff**: see Correctness above (pre-existing `scan_number` behavior matching `pre-o3` and `host`).

---

## Historical Runs (pre-dispatch; `19/19` differential counts are historical)

Three earlier native Rattle runs are preserved below for reference:

- **Section 1 — Stage 0 (unoptimized)** (`build/rts`, repo commit `b8fabb8`,
  baseline JSON `build/bench-3way-results.json`).
- **Section 2 — Stage 2 `-O3` (whole-program, `--unproved`)** (`build/rts-o3`,
  preserved as `build/rts-o3-stage2`, repo commit `593c049`, original
  6-workload JSON `build/bench-o3-stage2-results.json` / `build/bench-o3-results.json`,
  64 MiB confirmation JSON `build/bench-o3-confirm.json`).
- **Section 3 — Final `build/rattle` (Stage 4 == Stage 5) `-O3` run**
  (`build/rts-o3`, byte-for-byte identical to Stage 2 `-O3`, bootstrap idle,
  6-workload JSON `build/bench-o3-final.json`).

---

## 1. Stage 0 (unoptimized) run — `build/rts`

Engines compared:

- **`tsrs`**: upstream `tsrs_scanner` release build (`build/tsrs-scan`, pinned
  `.tools/tsrs` commit `9551cbe0ec390411cd563b46068ea008ab336dfb`, `rustc 1.100.1`,
  fat LTO, `opt-level=3`, `sha256: 48a83065416f`)
- **`rattle`**: native Rattle stage 0 executable (`build/rts`, unoptimized
  stage 0 output matching `b8fabb8`, `sha256: 56843b71ce0e`)
- **`host`**: same TsRT source compiled with `rustc -O` (`1.100.1`) via
  `./scripts/test-host.sh` (`build/rts-host`, `sha256: c6015b269ec1`)

### Environment & concurrent activity (Stage 0)

- **OS / Kernel**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`
- **CPU**: `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (28 logical CPUs, pinned to CPU `1` via `os.sched_setaffinity`)
- **Python**: `3.14.10` (stdlib only)
- **RSS measurement**: `c_wait4_shim` (`bench/rusage_shim.c`, `fork`+`execv`+`wait4`+`CLOCK_MONOTONIC`, ~1.5 MiB floor; avoids Python parent RSS inheritance of `43048 KiB` at runner start)
- **Repo commit**: `b8fabb85071cf6c0e3cba1762d8c3d60b86cd4bd`
- **Concurrent load**: load average `2.52, 4.01, 4.79` at benchmark start (`3.81, 4.48, 4.98` during pre-checks) with an active background `antt` process (~103–120% CPU) on the 28-thread host.

### Exact commands (Stage 0)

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

### Correctness & arena safety (Stage 0)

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

### 3-way timed results (Stage 0)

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

### Summary & caveats (Stage 0)

- **Algorithm vs backend**: the `host` (`rustc -O`) control matches or slightly beats `tsrs` on mixed workloads (`1.01x–1.03x`), trails on `identifier_keyword` (`0.94x`), and trails on `comment_heavy` (`0.83x`). Native `rattle` runs at `0.014x–0.019x` of `tsrs` (`0.017x–0.019x` of `host`, roughly 53–70x slower), isolating the throughput gap to the **unoptimized stage 0 backend** rather than the scanner algorithm.
- **Peak RSS**: `rattle` has the lowest peak RSS on every workload (~0.6–0.9 MiB below `host` and ~1.4 MiB below `tsrs`); `host` is ~0.5–0.7 MiB below `tsrs`.
- **Scope limit**: these numbers measure a **plain skip-trivia `(kind, start, end)` subset** with no rescans (no regex/template/JSX/JSDoc rescans, no parser/binder/checker, and no token-value materialization beyond what each scanner computes internally). Upstream `tsrs` also supports full Unicode, diagnostics, comment directives, and parser-driven rescans.
- **Build & contention limits**: `build/rts` is an unoptimized stage 0 build (`--unproved`) whereas `build/rts-host` (`rustc -O`) and `build/tsrs-scan` (`opt-level=3`, fat LTO) are optimized release builds. Measurements ran on a shared host with a concurrent `antt` process (~103% CPU), though pinned to CPU `1` with tight IQRs.
- **Workload verification note**: `large` (8 MiB, `repeats=2`) did not re-parse the full `REPEATS=0` dump in Python; it still verified `REPEATS=1` and cumulative `REPEATS=2` agreement across all three engines.

---

## 2. Stage 2 `-O3` run — `build/rts-o3`

This run is **separate from Section 1**: `build/rts` (unoptimized stage 0) was
excluded from timing, and the native engine was built with Rattle's whole-program
`-O3` backend (`--unproved`) and labeled `rattle-o3` in both JSON artifacts.

### Build metadata & engines

- **Repo commit**: `593c0493e9af248763bac09b05ef5c0503d49b91`
- **Rattle revision**: `3237c1496bb7566637d2bacf51c67d8c984d4e56`
- **Compiler**: `.tools/rattle/rattle/build/stage2/rattle` (`compiler_stage=stage2`, `sha256: 3afba12bb911`, earliest `-O3`-capable stage; slower than `stage3+`)
- **Build command / flags**: `./scripts/build-o3.sh` (`build --unproved -O3 --whole-program --no-fallback --notes --crate-name rts --library-crates core,os,access,heap,global,alloc,std --threads 4 --output .../build/rts-o3`)
- **Build time / notes**: `elapsed_s=28.687` (`28687 ms`), `o3_declined_note=none`
- **Engines compared**:
  - **`tsrs`**: `build/tsrs-scan` (`.tools/tsrs` `9551cbe0ec390411cd563b46068ea008ab336dfb`, `rustc 1.100.1`, fat LTO, `opt-level=3`, dynamically linked PIE, `566,984` B, `sha256: 48a83065416f`)
  - **`host`**: `build/rts-host` (`rustc -O` `1.100.1` via `./scripts/test-host.sh`, dynamically linked PIE, `4,549,696` B, `sha256: c6015b269ec1`)
  - **`rattle-o3`**: `build/rts-o3` (stage 2 `-O3 --whole-program --unproved`, **static-pie linked**, not stripped, `208,136` B, `sha256: bacee8e068f0`)
- *(Excluded reference: `build/rts`, stage 0, `sha256: 56843b71ce0e`.)*

### Environment & concurrent activity (Stage 2 `-O3`)

- **OS / Kernel**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`
- **CPU**: `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (28 logical CPUs, pinned to CPU `1` via `os.sched_setaffinity`; `schedutil` governor scaling `1.2–2.6 GHz`)
- **Python**: `3.14.10` (stdlib only)
- **RSS measurement**: `c_wait4_shim` (`bench/rusage_shim.c`; parent Python RSS at start `43568 KiB` for the 6-workload run and `43584 KiB` for the confirmation run)
- **Concurrent load (confirmation run)**: load average `2.44, 2.17, 2.26` before and `2.40, 2.18, 2.26` after, with an active `build/stage2/rattle` bootstrap job (~99% CPU) compiling `stage3` on the 28-thread host.

### Exact commands (Stage 2 `-O3`)

```sh
./scripts/build-o3.sh
./bench/run-o3.sh
WORKLOADS=identifier_keyword,medium WARMUPS=2 TRIALS=9 TARGET_MIB=64 \
    JSON_OUT=build/bench-o3-confirm.json ./bench/run-o3.sh
```

`bench/run-o3.sh` ran `tests/differential.py --compiler build/rts-o3`, then
`bench/bench.py --diff-only --arena-check --cpu auto` (fail-fast pre-check),
then `bench/bench.py --bench-only` for timing with cumulative checksum
enforcement on every warmup and timed trial. Both JSON artifacts are kept locally
(untracked under `build/`):

- `build/bench-o3-results.json` — original 6-workload run (`warmups=1`, `trials=7`, `target-mib=16`, `cpu=auto` → CPU `1`)
- `build/bench-o3-confirm.json` — confirmation run on `identifier_keyword` and `medium` (`warmups=2`, `trials=9`, `target-mib=64`, `cpu=auto` → CPU `1`)

### Correctness & arena safety (Stage 2 `-O3`)

- `python3 tests/differential.py --compiler build/rts-o3`: `Checked 3 unsupported inputs`, `13 fixtures, 0 failures`.
- 3-way differential check (`tests/fixtures/*.ts` + `bench/corpus/*.ts`): **PASS (19/19)** — byte-for-byte identical dumps and matching `REPEATS=1`/`REPEATS=3` cumulative `u64` checksums.
- Workload verification: all 3 engines matched `REPEATS=1` and cumulative checksums across every warmup and timed trial in both runs. `dump_verified=True` for `small`, `medium`, `comment_heavy`, `identifier_keyword`, and `crlf` (`large` skipped full Python `REPEATS=0` dump re-parse for runtime, verified via `REPEATS=1` and cumulative `REPEATS=2` agreement).
- Repeated-scan RSS check (`bench/corpus/arena_alloc.ts`, captured during the confirmation invocation of `./bench/run-o3.sh`; `rattle-o3` is ~45× faster than Stage 0's `1,345.57 ms` at `r=1000`):

| Engine | r=1 RSS (wall) | r=100 RSS (wall) | r=1000 RSS (wall) | Delta (r=1 -> r=1000) |
| --- | ---: | ---: | ---: | ---: |
| `tsrs` | 2,728 KiB (1.16 ms) | 2,744 KiB (9.35 ms) | 2,720 KiB (83.70 ms) | -8 KiB |
| `host` | 2,196 KiB (1.01 ms) | 2,284 KiB (3.79 ms) | 2,192 KiB (29.56 ms) | -4 KiB |
| `rattle-o3` | 536 KiB (0.52 ms) | 516 KiB (3.45 ms) | 500 KiB (29.85 ms) | -36 KiB |

*(See RSS accounting caveat below — negative deltas and low KiB values reflect Linux deferred split-RSS accounting, not allocation reductions.)*

### Original 6-workload 3-way results (Stage 2 `-O3`, 16 MiB/run, 1+7 trials)

Source: `build/bench-o3-results.json`. Pinned to CPU `1`, rotated execution order each round.

| Workload | File / repeats / tokens | Engine | MiB/s med [min, max] (IQR) | Mtok/s | Wall ms med | CPU ms (u/s) | Peak RSS MiB med (max) [KiB] | vs `tsrs` | vs `host` | vs Stage 0 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `small` (mixed LF) | 64.1 KiB, r=256, 14,755 tok/pass | `tsrs` | 208.8 [206.7, 209.7] (2.4) | 49.24 | 76.71 | 76.35 (76.1/0.0) | 2.66 (2.71) [2,720] | 1.00x | 0.98x | — |
| | | `rattle-o3` | 200.0 [198.3, 201.5] (2.0) | 47.17 | 80.08 | 79.67 (79.4/1.0) | 0.49 (0.50) [504] | 0.96x | 0.94x | 50.7x |
| | | `host` | 212.3 [210.0, 214.6] (1.3) | 50.05 | 75.47 | 75.10 (74.8/0.0) | 2.16 (2.20) [2,212] | 1.02x | 1.00x | — |
| `medium` (mixed LF) | 1,024.1 KiB, r=16, 232,588 tok/pass | `tsrs` | 209.7 [208.1, 211.6] (1.9) | 48.77 | 76.31 | 75.83 (74.8/1.0) | 3.71 (3.81) [3,804] | 1.00x | 0.98x | — |
| | | `rattle-o3` | 202.0 [200.7, 203.4] (1.5) | 46.98 | 79.22 | 78.78 (77.8/1.0) | 0.88 (0.88) [896]\* | 0.96x | 0.95x | 51.6x |
| | | `host` | 213.6 [210.7, 214.8] (3.0) | 49.68 | 74.91 | 74.48 (73.5/1.0) | 3.05 (3.24) [3,124] | 1.02x | 1.00x | — |
| `large` (mixed LF) | 8,192.5 KiB, r=2, 1,840,584 tok/pass | `tsrs` | 199.7 [197.3, 201.1] (2.4) | 45.95 | 80.11 | 79.62 (74.1/5.0) | 10.76 (10.79) [11,020] | 1.00x | 0.99x | — |
| | | `rattle-o3` | 193.4 [192.7, 194.6] (1.2) | 44.50 | 82.72 | 82.24 (77.5/4.9) | 8.09 (8.09) [8,288] | 0.97x | 0.96x | 56.1x |
| | | `host` | 202.5 [200.0, 204.5] (2.1) | 46.59 | 79.02 | 78.54 (72.8/5.9) | 10.23 (10.24) [10,476] | 1.01x | 1.00x | — |
| `comment_heavy` (LF) | 2,048.0 KiB, r=8, 35,119 tok/pass | `tsrs` | 676.5 [665.4, 678.9] (9.5) | 11.88 | 23.65 | 23.37 (22.6/1.0) | 4.65 (4.68) [4,760] | 1.00x | 1.20x | — |
| | | `rattle-o3` | 565.7 [557.5, 566.7] (1.1) | 9.93 | 28.28 | 28.00 (27.0/1.0) | 1.97 (1.97) [2,016]\* | 0.84x | 1.01x | 59.1x |
| | | `host` | 561.6 [561.0, 562.5] (0.6) | 9.86 | 28.49 | 28.18 (26.3/1.9) | 3.98 (4.11) [4,072] | 0.83x | 1.00x | — |
| `identifier_keyword` (LF) | 2,048.5 KiB, r=8, 426,132 tok/pass | `tsrs` | 251.4 [248.2, 252.2] (2.3) | 53.55 | 63.66 | 63.26 (62.1/1.0) | 4.63 (4.65) [4,740] | 1.00x | 1.07x | — |
| | | `rattle-o3` | 129.3 [126.3, 150.6] (17.2) | 27.54 | 123.79 | 123.17 (122.2/1.0) | 1.97 (1.97) [2,016]\* | 0.51x | 0.55x | 31.0x |
| | | `host` | 236.0 [234.4, 237.1] (1.4) | 50.26 | 67.83 | 67.38 (66.2/1.0) | 4.11 (4.11) [4,208] | 0.94x | 1.00x | — |
| `crlf` (mixed CRLF) | 2,048.3 KiB, r=8, 449,831 tok/pass | `tsrs` | 210.4 [202.3, 214.8] (3.4) | 47.31 | 76.07 | 75.58 (73.8/2.0) | 4.67 (4.72) [4,780] | 1.00x | 0.97x | — |
| | | `rattle-o3` | 202.1 [190.9, 203.5] (4.3) | 45.44 | 79.20 | 78.65 (77.5/1.0) | 1.97 (1.97) [2,016]\* | 0.96x | 0.94x | 51.4x |
| | | `host` | 216.0 [207.1, 217.5] (7.2) | 48.57 | 74.09 | 73.60 (72.0/2.0) | 3.91 (4.11) [4,000] | 1.03x | 1.00x | — |

\*Reported `ru_maxrss` is **less than the input file size** (`896` vs `1,024.1 KiB` on `medium`; `2,016` vs `2,048.0–2,048.5 KiB` on all three 2 MiB workloads). See RSS note below.

### Longer confirmation run (`identifier_keyword` & `medium`, 64 MiB/run, 2+9 trials)

Source: `build/bench-o3-confirm.json`. Run to check the noisy `identifier_keyword`
spread from the 16 MiB run (`126.3–150.6 MiB/s`, IQR `17.2`, where 2 of 7 trials
spiked up to `145.4` and `150.6 MiB/s` while the other 5 sat in `126.3–134.3 MiB/s`).

| Workload | File / repeats / tokens | Engine | MiB/s med [min, max] (IQR) | Mtok/s | Wall ms med | CPU ms (u/s) | Peak RSS MiB med (max) [KiB] | vs `tsrs` | vs `host` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `identifier_keyword` (LF) | 2,048.5 KiB, r=32, 426,132 tok/pass (64.02 MiB/run) | `tsrs` | 258.2 [253.9, 259.2] (2.9) | 55.00 | 247.92 | 246.78 (245.1/2.0) | 4.62 (4.66) [4,732] | 1.00x | 1.07x |
| | | `host` | 241.4 [239.5, 244.5] (2.1) | 51.43 | 265.15 | 263.91 (261.4/2.0) | 3.95 (4.11) [4,044] | 0.93x | 1.00x |
| | | `rattle-o3` | 129.4 [126.5, 135.7] (1.7) | 27.57 | 494.55 | 492.78 (491.1/1.0) | 1.97 (1.97) [2,016]\* | 0.50x | 0.54x |
| `medium` (mixed LF) | 1,024.1 KiB, r=64, 232,588 tok/pass (64.01 MiB/run) | `tsrs` | 213.3 [212.1, 215.6] (1.2) | 49.62 | 300.01 | 298.43 (297.7/1.0) | 3.76 (3.79) [3,848] | 1.00x | 0.99x |
| | | `host` | 216.3 [214.7, 217.7] (2.3) | 50.30 | 295.95 | 294.36 (293.1/2.0) | 3.06 (3.24) [3,136] | 1.01x | 1.00x |
| | | `rattle-o3` | 203.6 [201.6, 204.7] (2.1) | 47.35 | 314.35 | 312.93 (312.7/1.0) | 0.88 (1.09) [896]\* | 0.95x | 0.94x |

Per-trial spread notes (confirmation):
- `identifier_keyword` `rattle-o3`: `[127.7, 126.5, 129.6, 129.7, 128.3, 129.8, 129.4, 128.4, 135.7]` MiB/s (IQR collapsed from `17.2` → `1.7`; 8/9 trials in `126.5–129.8 MiB/s`, one faster outlier at `135.7 MiB/s`). This confirms the **~2× throughput gap vs `tsrs` (`0.50x`) and `host` (`0.54x`) is real and reproducible**, not short-run noise.
- `medium` `rattle-o3`: `[204.3, 204.3, 204.2, 201.6, 204.7, 201.8, 203.1, 203.6, 202.7]` MiB/s (consistent `0.95x` vs `tsrs`, `0.94x` vs `host`).
- All engines ran slightly faster at 64 MiB/run than 16 MiB/run (`tsrs` `258.2` vs `251.4`, `host` `241.4` vs `236.0` on `identifier_keyword`; `tsrs` `213.3` vs `209.7`, `host` `216.3` vs `213.6`, `rattle-o3` `203.6` vs `202.0` on `medium`), consistent with startup amortization and `schedutil` frequency scaling under shared load.

### RSS accounting anomaly (do not infer allocation savings)

`rattle-o3`'s low `ru_maxrss` values (`504 KiB` on `small`, `896 KiB` on `medium`,
`2,016 KiB` on 2 MiB workloads, `8,288 KiB` on `large`) **must not be interpreted
as allocation savings over `host` or `tsrs`**:

1. **Below-file-size reporting & Linux deferred split-RSS accounting**: `ru_maxrss`
   reads `mm->hiwater_rss`, which Linux updates in deferred per-task batches
   (`SPLIT_RSS_COUNTING` / `TASK_RSS_EVENTS_THRESH` = 64 pages = `256 KiB` per
   counter). Short-lived runs exit before pending page counts flush, causing
   underreporting below the actual input file size on `medium` (`896 KiB` vs
   `1,024.1 KiB` file) and all three 2 MiB workloads (`2,016 KiB` vs
   `2,048.0–2,048.5 KiB` files). Discrete `224 KiB` (`56`-page) jumps appear
   across repeated trials (`medium` confirm `rattle-o3`: `[896, 896, 1120, 1120,
   896, 1120, 1120, 896, 896] KiB`; `large` 16 MiB `rattle-o3`: `8,064` vs
   `8,288 KiB`). Similar ~`200–260 KiB` steps appear on `host` and `tsrs`.
2. **Independent minor-fault counts (`ru_minflt` via `wait4`)**:
   - `rattle-o3` `medium r=64`: `289` minor faults (`≈ 1,156 KiB`), vs `896–1,120 KiB` `ru_maxrss`.
   - `rattle-o3` `identifier_keyword r=32`: `546` minor faults (`≈ 2,184 KiB`), vs `2,016 KiB` `ru_maxrss`.
   - `host` `medium r=64`: `337` minor faults (`≈ 1,348 KiB`); `tsrs` `medium r=64`: `354` minor faults (`≈ 1,416 KiB`).
3. **Static-PIE vs dynamic linking**: `build/rts-o3` is a `208,136` B `static-pie`
   binary (`ldd: statically linked`) with no `ld-linux` or `libc.so.6`, whereas
   `build/tsrs-scan` and `build/rts-host` are dynamically linked and incur shared
   library page mappings (~1.5–2 MiB) in `ru_maxrss`. Note also that
   `build/rts-o3`'s `RW` `LOAD` segment reserves `MemSiz = 0x10038000` (~256 MiB
   demand-paged BSS virtual space, not resident RSS).

### Summary, limitations & scope (Stage 2 `-O3`)

- **Speedup vs Stage 0**: `build/rts-o3` is **`31.0x–59.1x` faster** than unoptimized Stage 0 `build/rts` across the 6 workloads (`50.7x–59.1x` on 5 workloads, `31.0x` on `identifier_keyword`).
- **vs `tsrs` / `host`**: within **3–6%** on `small`, `medium`, `large`, and `crlf` (`0.96x–0.97x` `tsrs`, `0.94x–0.96x` `host`), **1% faster than `host`** on `comment_heavy` (`0.84x` `tsrs`, `1.01x` `host`), and **~2× slower** on `identifier_keyword` (`0.50x` `tsrs`, `0.54x` `host`, confirmed at 64 MiB × 9 trials). Root cause of the `identifier_keyword` gap is **not yet diagnosed** (no source changes or codegen inspection were performed).
- **Build & proof limitations**: built with **`--unproved`** (no Rattle safety/proof verdict) using **`stage2/rattle`** (not yet `stage3+`). `o3_declined_note=none`.
- **Scope limit**: plain skip-trivia `(kind, start, end)` subset only (no regex/template/JSX/JSDoc rescans, no parser/binder/checker, no Unicode identifiers/escapes, no cooked token values).
- **Measurement limits**: shared host running an active `stage2` → `stage3` bootstrap (`load avg ~2.4`, `schedutil` `1.2–2.6 GHz`, though pinned to CPU `1` with tight IQRs in the 64 MiB confirmation). `large` (`8 MiB`, `r=2`) skipped full Python `REPEATS=0` dump re-parse (still verified `REPEATS=1` and cumulative `REPEATS=2`). `ru_maxrss` is underreported on short-lived static runs (see above).

---

## 3. Final `build/rattle` (Stage 4 == Stage 5) `-O3` run — `build/rts-o3`

Full bootstrap exited `0` and verified Stage 4 and Stage 5 are equal byte-for-byte
(`.tools/bootstrap.log`: `Stages 4 and 5 are equal. The compiler is build/rattle, and no theorem covers it.`).
Prior Stage 2 artifacts were preserved under `build/rts-o3-stage2`,
`build/rts-o3-stage2.meta`, and `build/bench-o3-stage2-results.json` before rebuilding.

### Compiler & build verification

- **Repo commit**: `1ac605be7516d1a66bc509e59f2de800bd77f87b`
- **Rattle revision**: `3237c1496bb7566637d2bacf51c67d8c984d4e56`
- **Bootstrap timeline** (`.tools/bootstrap.log`, ~4h 35m total): Stage 0 `antt` `20:20:03`, Stage 1 `bootstrap` `22:42:29` (`110,821,376` B), Stage 2 `rattle` `23:48:03` (`133,769,472` B), Stage 3 `rattle` `00:01:17` (`108,797,104` B), Stage 4 `rattle` `00:05:05` (`111,869,920` B), Stage 5 `rattle` `00:07:26` (`111,869,920` B), installed `build/rattle` `00:07:26` (`111,869,920` B).
- **Final compiler SHA-256** (`build/rattle`, `stage5/rattle`, `stage4/rattle` all identical): `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`
- **Rebuild command / flags**: `THREADS=4 ./scripts/build-o3.sh` (`build --unproved -O3 --whole-program --no-fallback --notes --crate-name rts --library-crates core,os,access,heap,global,alloc,std --threads 4 --output .../build/rts-o3`)
- **Build time / optimizer notes**: **`elapsed_s=0.987`** (`987 ms`, **29.1× faster** than Stage 2's `28.687 s`), `compiler_stage=stage5-installed`, `o3_declined_note=none` (zero retries under `--no-fallback`).
- **Stage 2 vs final binary comparison**: **byte-for-byte identical** (`cmp -s` equal, `208,136` B, static-pie ELF x86-64, not stripped, `BuildID[xxHash]=ed5c59e493f5c812`, `sha256: bacee8e068f0be48d190a5b2be24cd8464bf99e7b1982a6f3d5f0fe6b7139198`).
- **Metadata**: `build/rts-o3.meta`; logs: `.tools/build-o3-final.log`, `.tools/bench-o3-final.log`.

### Environment, correctness & arena safety (bootstrap idle)

- **Host**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`, `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (pinned CPU `1`), Python `3.14.10`, `rss_source=c_wait4_shim` (parent RSS `43,552 KiB`).
- **Bootstrap / load**: no bootstrap processes running; load average `2.91, 3.29, 2.80` before and `3.02, 3.29, 2.81` after (other host background load remained).
- **Exact benchmark command**: `JSON_OUT=build/bench-o3-final.json ./bench/run-o3.sh` (1 warmup, 7 trials, 16 MiB/run, rotated engine order, pinned CPU `1`).
- **Differential checks**: `tests/differential.py --compiler build/rts-o3`: **PASS** (`13 fixtures, 0 failures`, `Checked 3 unsupported inputs`); 3-way scanner differential (`tests/fixtures/*.ts` + `bench/corpus/*.ts`): **PASS (19/19)**; all warmup/trial cumulative checksums matched.
- **Repeated-scan arena check** (`bench/corpus/arena_alloc.ts`):
  - `tsrs`: r=1 `2,732 KiB` (`1.25 ms`), r=100 `2,680 KiB` (`9.51 ms`), r=1000 `2,744 KiB` (`85.21 ms`), delta `+12 KiB`
  - `host`: r=1 `2,076 KiB` (`1.06 ms`), r=100 `2,060 KiB` (`3.89 ms`), r=1000 `2,204 KiB` (`29.53 ms`), delta `+128 KiB`
  - `rattle-o3`: r=1 `484 KiB` (`0.53 ms`), r=100 `536 KiB` (`3.49 ms`), r=1000 `516 KiB` (`30.00 ms`), delta `+32 KiB`

### 6-workload 3-way results (Final `build/rattle` `-O3`, 16 MiB/run, 1+7 trials)

Source: `build/bench-o3-final.json` (local untracked artifact).

| Workload | File / repeats / tokens | Engine | MiB/s med [min, max] (IQR) | Mtok/s | Wall ms med | CPU ms (u/s) | Peak RSS MiB med (max) [KiB] | vs `tsrs` | vs `host` | vs Stage 0 | vs Stage 2 `-O3` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `small` (mixed LF) | 64.1 KiB, r=256, 14,755 tok/pass | `tsrs` | 206.2 [204.9, 208.1] (1.8) | 48.63 | 77.68 | 77.21 (76.6/1.0) | 2.66 (2.71) [2,728] | 1.00x | 0.97x | — | — |
| | | `rattle-o3` | 199.1 [197.4, 200.1] (2.0) | 46.95 | 80.46 | 79.95 (79.7/0.0) | 0.50 (0.53) [512] | 0.97x | 0.94x | 50.5x | 1.00x |
| | | `host` | 212.2 [210.1, 213.6] (0.8) | 50.03 | 75.50 | 75.01 (74.9/0.0) | 2.16 (2.20) [2,208] | 1.03x | 1.00x | — | — |
| `medium` (mixed LF) | 1,024.1 KiB, r=16, 232,588 tok/pass | `tsrs` | 210.1 [205.0, 211.6] (1.9) | 48.87 | 76.16 | 75.64 (74.5/1.0) | 3.75 (3.81) [3,844] | 1.00x | 0.99x | — | — |
| | | `rattle-o3` | 201.7 [199.5, 202.6] (2.5) | 46.90 | 79.35 | 78.88 (78.7/1.0) | 1.09 (1.09) [1,120] | 0.96x | 0.95x | 51.5x | 1.00x |
| | | `host` | 213.3 [205.9, 214.2] (3.0) | 49.60 | 75.03 | 74.55 (73.4/2.0) | 3.05 (3.24) [3,124] | 1.02x | 1.00x | — | — |
| `large` (mixed LF) | 8,192.5 KiB, r=2, 1,840,584 tok/pass | `tsrs` | 198.3 [196.1, 201.7] (3.8) | 45.62 | 80.69 | 80.13 (74.5/5.0) | 10.75 (10.79) [11,004] | 1.00x | 0.98x | — | — |
| | | `rattle-o3` | 192.0 [112.2, 192.7] (2.3) | 44.17 | 83.34 | 82.78 (77.7/5.0) | 7.88 (8.09) [8,064] | 0.97x | 0.95x | 55.7x | 0.99x |
| | | `host` | 202.0 [176.9, 203.4] (3.6) | 46.48 | 79.20 | 78.68 (73.1/6.0) | 10.04 (10.24) [10,276] | 1.02x | 1.00x | — | — |
| `comment_heavy` (LF) | 2,048.0 KiB, r=8, 35,119 tok/pass | `tsrs` | 672.0 [644.9, 674.1] (19.1) | 11.80 | 23.81 | 23.49 (21.8/2.0) | 4.62 (4.66) [4,736] | 1.00x | 1.20x | — | — |
| | | `rattle-o3` | 563.2 [560.1, 565.3] (4.5) | 9.89 | 28.41 | 28.07 (27.1/1.0) | 1.97 (1.97) [2,016]\* | 0.84x | 1.00x | 58.9x | 1.00x |
| | | `host` | 561.5 [559.5, 561.8] (1.0) | 9.86 | 28.50 | 28.20 (26.3/1.9) | 3.93 (4.11) [4,020] | 0.84x | 1.00x | — | — |
| `identifier_keyword` (LF) | 2,048.5 KiB, r=8, 426,132 tok/pass | `tsrs` | 250.6 [247.1, 251.2] (3.8) | 53.37 | 63.88 | 63.44 (62.2/2.0) | 4.62 (4.70) [4,736] | 1.00x | 1.06x | — | — |
| | | `rattle-o3` | 136.9 [127.7, 159.5] (16.7) | 29.17 | 116.87 | 116.16 (114.7/1.0) | 1.97 (1.97) [2,016]\* | 0.55x | 0.58x | 32.9x | 1.06x |
| | | `host` | 235.4 [234.6, 237.0] (1.0) | 50.14 | 67.99 | 67.44 (65.5/2.0) | 3.91 (3.93) [4,008] | 0.94x | 1.00x | — | — |
| `crlf` (mixed CRLF) | 2,048.3 KiB, r=8, 449,831 tok/pass | `tsrs` | 212.3 [202.3, 214.8] (3.2) | 47.73 | 75.39 | 74.87 (72.8/2.0) | 4.64 (4.66) [4,748] | 1.00x | 0.98x | — | — |
| | | `rattle-o3` | 201.9 [197.0, 203.0] (2.2) | 45.41 | 79.25 | 78.69 (77.7/1.0) | 1.97 (1.97) [2,016]\* | 0.95x | 0.94x | 51.4x | 1.00x |
| | | `host` | 215.5 [212.8, 217.5] (1.8) | 48.47 | 74.25 | 73.66 (71.9/2.0) | 3.93 (4.11) [4,020] | 1.02x | 1.00x | — | — |

\*Reported `ru_maxrss` is below the 2 MiB input file size (deferred Linux split-RSS accounting; see Section 2 anomaly note). Note also `rattle-o3` had one low outlier on `large` (`112.2 MiB/s` min, IQR `2.3`) and `identifier_keyword` showed the same bimodal 16 MiB spread (`[130.6, 137.6, 147.3, 130.6, 136.9, 127.7, 159.5] MiB/s`, IQR `16.7`; see Section 2's 64 MiB confirmation at `129.4 MiB/s`, IQR `1.7`).

### Summary & caveats (Final `build/rattle` `-O3`)

- **Determinism & compile speed**: final `build/rattle` reproduces the exact same `208,136` B binary as Stage 2 (`bacee8e068f0`) in **`0.987 s`** (vs `28.687 s` with Stage 2, **29.1× faster**), with `o3_declined_note=none` and zero `--no-fallback` retries.
- **Throughput**: matches Stage 2 `-O3` (`0.99x–1.00x` on 5 workloads, `1.06x` median on noisy 16 MiB `identifier_keyword`), hits **`32.9x–58.9x` vs Stage 0**, sits within **3–5% of `tsrs`** and **5–6% of `host`** on `small`/`medium`/`large`/`crlf`, matches `host` on `comment_heavy` (`563.2` vs `561.5 MiB/s`, `0.84x` `tsrs`), and trails on `identifier_keyword` (`0.55x` `tsrs`, `0.58x` `host`; 64 MiB confirm in Section 2 is `0.50x`/`0.54x`).
- **Caveats**: `--unproved` build (no Rattle proof verdict); plain skip-trivia ASCII subset only (no rescans/Unicode/parser); `large` skipped full Python `REPEATS=0` dump re-parse (still verified `REPEATS=1` and `REPEATS=2` checksums); `ru_maxrss` underreports short static-pie runs due to deferred split-RSS accounting; non-zero host load average (`~2.9–3.0`) remained after bootstrap exited.
