# Emitter/Printer Benchmark & Differential Harness

Pure Python stdlib conformance harness and benchmark runner comparing TsRT and
TSRS TypeScript-to-JavaScript emission against isolated pinned TypeScript
`7.1.2`. Reuses [`bench/bench.py`](bench.py)'s timing, CPU pinning, IQR helper,
and C `wait4(2)` RSS shim ([`bench/rusage_shim.c`](rusage_shim.c)),
[`bench/bench_parser.py`](bench_parser.py)'s controlled syntax-rejection check,
[`bench/bench_binder.py`](bench_binder.py)'s shared `tsc` path/flags, strict
summary parser, and `u64` constants, and
[`bench/bench_checker.py`](bench_checker.py)'s `tsc` version check without
modifying any existing harness file.

## Executable contract

All three engines implement the identical CLI protocol:

| Name | Default path | Description |
| --- | --- | --- |
| `tsrs` | `build/tsrs-emit` | Actual upstream TSRS release driver |
| `rattle` | `build/rts-o3` | Native Rattle `-O3` binary |
| `host` | `build/rts-host` | Same `.rt` sources compiled via `rustc -O` |

Modes:

```text
EXE FILE.ts
EXE --emit FILE.ts 0
EXE --emit FILE.ts REPEATS         # REPEATS >= 1
EXE --emit-time FILE.ts REPEATS    # REPEATS >= 1 (0 rejected with exit 1)
```

- **One-shot emit (`EXE FILE.ts` and `EXE --emit FILE.ts 0`)**:
  - Prints **exact raw emitted JS bytes** to stdout (no trimming, whitespace,
    or newline normalization).
  - Exit `0`: clean compilation, empty stderr.
  - Exit `2`: semantic or binder errors **with emitted JS on stdout**, plus
    sorted deduplicated diagnostics on stderr formatted as
    `line:column TS<code>\n` (1-based line/column, matching `tests/differential.py`
    and TsRT normal mode).
  - Exit `1`: syntax error, unsupported construct, or invalid CLI, with
    **empty stdout** and **non-empty stderr** (no `emit_ns`).
- **Repeated emit (`EXE --emit FILE.ts REPEATS`, `REPEATS >= 1`)**:
  - Reads `FILE.ts` once; performs `REPEATS` independent fresh
    parse + bind + check + transform + print + checksum + teardown iterations
    with no cached trees and **no timer calls**.
  - Clean stdout: `<total_js_bytes> <checksum>\n`, empty stderr.
  - Checksum starts at `0u64` once and updates wrapping
    `checksum = checksum.wrapping_mul(31).wrapping_add(byte as u64)` for every
    unsigned byte in exact emitted output order continuously across all
    iterations.
  - Semantic/binder errors: stop and exit `2` with **empty stdout**, the same
    sorted deduplicated `line:column TS<code>\n` diagnostics on stderr, and no
    `emit_ns`.
  - Syntax/unsupported/invalid CLI: exit `1`, empty stdout, non-empty stderr.
- **Opt-in phase timing (`EXE --emit-time FILE.ts REPEATS`, `REPEATS >= 1`)**:
  - Identical stdout and error handling to `--emit FILE.ts REPEATS`.
  - Rejects `REPEATS = 0` with exit `1`, empty stdout, non-empty stderr, and no
    `emit_ns`.
  - On success only, prints a single stderr line matching
    `^emit_ns [1-9][0-9]*\n$` using `std::time::Instant` bracketing **only**
    the full transform and JS print to final in-memory output after semantic
    checks on each fresh file (outside IO, parse/bind/check, checksum, and
    teardown).
  - Harness rejects non-positive/leading-zero/overflowing values,
    `emit_ns >= wall_ns`, unexpected stderr in non-timed modes, and any stdout
    mismatch.

Missing comparison engines fail with exit `1` instead of being skipped. Binary
SHA-256 hashes are re-verified after every run.

## Reference verification (`tsc 7.1.2`)

Isolated per file in a fresh temporary directory with the exact strict flags
from [`tests/differential.py`](../tests/differential.py) (derived as
`bb.TSC_FLAGS` without `--noEmit`, plus `--outDir <tmp>`):

```text
--ignoreConfig --strict --target es2026 --module esnext
--moduleDetection legacy --newLine lf --pretty false
--skipLibCheck --types ""
```

Emitted `.js` bytes are compared verbatim (`read_bytes()`); diagnostics are
matched as sorted deduplicated `line:column TS<code>\n`. The harness never
normalizes whitespace or newlines and never silently ignores differences.

## Corpus & differential coverage

Stored under [`bench/emitter-corpus/`](emitter-corpus/) with metadata in
[`bench/emitter-corpus/manifest.json`](emitter-corpus/manifest.json), plus
reused `tests/fixtures/*.ts` and `bench/parser-corpus/invalid/*.ts`:

- **`bench/emitter-corpus/valid/`** (`17` files, `tsc 7.1.2 --strict` exit `0`):
  - `tier: "compiler"` (`13` files):
    - `comments_trivia.ts` — leading, trailing, inline, consecutive, and
      multiline comments, empty `/**/`, false `*` inside `/* *a* */`, spacing
      around erased type annotations.
    - `comments_only.ts` — trivia only (no statements).
    - `empty.ts` — empty file emitting only `"use strict";\n`.
    - `strict_directive_double.ts` — existing `"use strict";` (no duplicate).
    - `strict_directive_single.ts` — existing `'use strict';` preserved.
    - `strict_directive_after_comment.ts` — leading comment before
      `"use strict";`.
    - `crlf_formatting.ts` — CRLF input normalized to LF output.
    - `literals.ts` — simple decimal integers/float, single/double-quoted
      strings, booleans.
    - `printer_edge_cases.ts` — additional printer/comment edge cases added in
      `e0a60d3`.
    - `token_separation_and_precedence.ts` — `- -1`, `+ +1`, `-(-1)`, `+(-1)`,
      `-(+1)`, `!(!true)`, `1 - -2`, `1 + +2`, `1 - +2`, grouping, arithmetic,
      comparisons.
    - `typed_erasure.ts` — erased variable, parameter, and return annotations
      with trailing commas.
    - `function_formatting.ts` — single-line, multiline, mixed-end, and
      trailing-comma multiline parameter formatting.
    - `void_unknown_and_paren_calls.ts` — `void`/`unknown`/`any`/`never`
      annotations and parenthesized call targets (`215764f`).
  - `tier: "extended"` (`4` files, run by default; opt-out only with explicit
    `--skip-extended`):
    - `block_and_multistmt_formatting.ts` — empty/single-line/multiline blocks
      and multi-statement function bodies.
    - `literals_and_ops_extended.ts` — escaped strings, `null`/`undefined`,
      `**`, shifts, bitwise, logical ops, unary `~`.
    - `multi_declarations.ts` — multi-declarator lists, uninitialized
      `var`/`let`, empty statement `;`, inline comment.
    - `nested_scopes_and_shadowing.ts` — nested blocks, shadowing, `var`
      hoisting, parameter reuse across functions.
- **`bench/emitter-corpus/errors/`** (`4` files, `tsc 7.1.2 --strict` exit `2`
  with JS and verified `tsc_diags` in `manifest.json`):
  - `deleted_comment_redecl.errors.ts` — exact known deleted-comment case
    `let /* c */ x = 1;\n// line\nlet   x = 2;\n`. `tsc 7.1.2` emits
    `"use strict";\nlet /* c */ x = 1;\n// line\nlet x = 2;\n` with
    `1:13 TS2451` and `3:7 TS2451`. Any divergence is reported loudly with exact
    byte diff and `KNOWN:` annotation, never silently ignored.
  - `crlf_semantic.errors.ts` — CRLF semantic errors (`TS2322`, `TS2365`,
    `TS2304`, `TS2345`) with LF-normalized JS.
  - `comments_and_type_errors.errors.ts` — interleaved comments with type
    mismatch, duplicate parameter (`TS2300`), and `let`/`var` redeclaration
    (`TS2451`).
  - `void_unknown_and_paren_calls.errors.ts` — `TS1345`/`TS2571` and invalid
    `void`/`unknown`/parenthesized-call diagnostics (`215764f`, `15` diags).
- **Reused `tests/fixtures/`** (`15` files, run by default):
  - `5` valid (`es2026.ts`, `forward.ts`, `functions.ts`, `operators.ts`,
    `primitives.ts`) and `10` error fixtures (incl. `es2026.errors.ts`,
    `duplicate_params.errors.ts`, `redeclare.errors.ts`). Opt out explicitly
    with `--skip-es2026` or `--skip-fixtures` if needed.
- **Reused `bench/parser-corpus/invalid/`** (`19` malformed syntax inputs):
  must exit `1` with empty stdout, non-empty stderr, and no `emit_ns` across
  `oneshot`, `--emit 0`, `--emit 3`, and (when enabled) `--emit-time 3`.
- **CLI contract checks**: missing files, invalid flags, alphabetic/negative or
  missing `REPEATS`, `--emit-time FILE.ts 0`, non-`.ts` single-arg path, plus
  unsupported subset snippets (`const xs = [1];`, `function f() { return 1;`,
  `let n: Date = 2;`; subset-only snippets checked on non-`tsrs` engines and
  malformed syntax on all engines).

## Generated benchmark workloads

Deterministically generated under gitignored `build/emitter-harness/workloads/`
in the strict shared ASCII compiler subset (no libs, no imports, unique global
prefixes, simple decimal integers, unescaped ASCII strings, booleans,
arithmetic/comparisons/unary ops, single-return functions with no newline after
`return`, forward calls only to explicitly typed callees, line/block comments):

| Profile | Input bytes | `tsc` JS bytes | Repeats (`4 MiB`) | Total input | SHA-256 prefix | Shape |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| `primitives` | 262,218 B (0.25 MiB) | 223,024 B | 16 | 4.00 MiB | `bc72273c6519` | `const`/`let`/`var` primitives, unary `!`/`-`/`+`, comparisons, string concat (`pr_`) |
| `functions_calls` | 262,196 B (0.25 MiB) | 193,260 B | 16 | 4.00 MiB | `3d2f23eff113` | Single-line & multiline functions, trailing commas, nested & forward calls (`fc_`) |
| `arithmetic_chains` | 262,313 B (0.25 MiB) | 239,479 B | 16 | 4.00 MiB | `caa8487fc117` | Precedence grouping, unary separation (`- -`, `+ +`, `- -`), `/`, `%`, comparisons (`ac_`) |
| `comments_mixed` | 262,293 B (0.25 MiB) | 230,958 B | 16 | 4.00 MiB | `42092dd470ec` | Dense `//`, inline `/* */`, multiline block, consecutive comments, `/**/` (`cm_`) |
| `heldout_large` | 1,048,616 B (1.00 MiB) | 890,360 B | 4 | 4.00 MiB | `f6aef71b5894` | Independent held-out large mix combining all 4 patterns (`ho_`) |

## Two benchmark measurements

Defaults: `--cpu auto`, `--warmups 2`, `--trials 9`, rotated engine order per
warmup and timed trial, median + IQR reporting, C `wait4(2)` RSS shim when
available.

1. **Uninstrumented end-to-end one-shot (`--mode wall`, default)**:
   Runs `EXE FILE.ts` directly -> actual emitted JS on stdout (startup, file
   reading, parse, bind, check, transform, print, stdout write). Reports
   input MiB/s, output JS MiB/s, wall ms (median + IQR), CPU ms (`user + sys`),
   peak RSS KiB/MiB (median + IQR), `ns/inB`, and speedup vs reference.
   Emitted JS bytes are validated **byte-for-byte** against isolated `tsc 7.1.2`
   after every warmup and timed trial **outside timing**.
2. **Opt-in emitter phase timing (`--mode emit-time`)**:
   Runs `EXE --emit-time FILE.ts REPEATS` (default `--target-mib 4.0` input
   MiB/trial: `16` repeats for ~256 KiB profiles, `4` repeats for 1 MiB
   `heldout_large`). Pre-timing verifies exact one-shot JS bytes vs `tsc` and
   independently recomputed byte checksums at `N=1`, `N=3`, and `N=repeats`.
   Reports emit ms (median + IQR), input MiB/s (median + IQR), output JS MiB/s,
   `ns/inB`, `ns/outB`, and speedup vs reference. Wall time and peak RSS come
   strictly from the separate uninstrumented one-shot run (no subtraction).

Optional `--mode emit-repeats` runs uninstrumented `EXE --emit FILE.ts REPEATS`
without `Instant`; `--mode both` runs `wall` followed by `emit-time`.

## Reproduction commands

```sh
# Build pinned TSRS reference driver (use --fetch on a first build if Cargo cache lacks locked deps)
./bench/build-tsrs-emitter.sh --fetch   # first build with locked dep prefetch only
./bench/build-tsrs-emitter.sh           # subsequent strictly offline builds

# Build host rustc -O and native Rattle -O3 TsRT binaries (no fallback)
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh

# Pure unit self-test and tsc 7.1.2 emit smoke check
python3 bench/bench_emitter.py --self-test
python3 bench/bench_emitter.py --tsc-only --json build/emitter-harness/tsc-smoke-final.json

# Full 3-way differential conformance (no skips/overrides, incl. --emit-time smoke checks)
python3 bench/bench_emitter.py --diff-only --emit-time --cpu 7 --json build/emitter-harness/final-diff.json

# Upstream TypeScript 7.1.2 strict ES2026 conformance slice (use --fetch on first run)
python3 tests/conformance.py --fetch --compiler build/rts-o3 --max-eligible 0 \
  --json build/emitter-harness/conformance/final-report-215764f.json \
  --markdown build/emitter-harness/conformance/FINAL-REPORT-215764f.md

# Final 3-way benchmarks (separate uninstrumented one-shot vs opt-in --emit-time phase)
python3 bench/bench_emitter.py --bench-only --mode wall --cpu 7 --warmups 2 --trials 9 \
  --json build/emitter-harness/final-wall.json
python3 bench/bench_emitter.py --bench-only --mode emit-time --cpu 7 --warmups 2 --trials 9 \
  --target-mib 4 --json build/emitter-harness/final-emit-time.json
```

If an engine does not yet implement `tier: "extended"` fixtures or `Error.isError`,
opt out explicitly with `--skip-extended` / `--skip-es2026` and report the
exclusion.

## Verification status (`215764f`, all main gates PASS)

- `./scripts/test-host.sh` (`rustc 1.100.1 -O --edition=2021`): **PASS** (`15 fixtures, 0 failures`, `3` unsupported checked).
- `THREADS=2 ./scripts/build-o3.sh` (`stage5-installed`, `--unproved -O3 --whole-program --no-fallback`): **PASS** (`o3_declined_note=none`, `2.025 s`).
- `python3 tests/differential.py --compiler build/rts-o3`: **PASS** (`15/15`, `3/3` unsupported).
- `python3 tests/test_keywords.py`: **PASS** (`1,858/1,858`).
- `python3 tests/test_comments.py`: **PASS** (`34/34`).
- `python3 tests/test_literals.py`: **PASS** (`41/41`: `invalid=23`, `valid=18`, `tsrs=True`, `tsc=True`).
- `python3 bench/bench.py --diff-only --tsrs build/tsrs-scan --rattle build/rts-o3 --host build/rts-host`: **PASS** (`23/23`).
- `python3 bench/bench_parser.py --diff-only`: **PASS** (`valid 30/30`, `invalid 19/19`).
- `python3 bench/bench_binder.py --diff-only --verify-tsc --bind-time`: **PASS** (`tsc 54/54`, `valid/checker 53/53`, `conflicts 24/24`, `syntax-invalid 19/19`).
- `python3 bench/bench_checker.py --diff-only --verify-tsc --check-time`: **PASS** (`tsc 34/34`, `valid 11/11`, `errors 18/18`, `syntax-invalid 19/19`, `mutations 12/12`).
- `python3 bench/bench_emitter.py --self-test` + `--tsc-only`: **PASS** (`41/41 OK` vs `tsc 7.1.2`).
- `python3 bench/bench_emitter.py --diff-only --emit-time --cpu 7`: **PASS** (`valid 22/22`, `errors 14/14`, `syntax-invalid 19/19`, CLI `27/27`, unsupported `3/3`).
- `python3 build/emitter-ref/probes/run_probes.py --rattle build/rts-o3`: `tsrs` **`34/34 EXACT_MATCH`**, `rattle` **`33 EXACT_MATCH`**, `1 UNSUPPORTED` (`03c_string_line_separators.ts`, known non-ASCII string literal limit), `0 WRONG_OUTPUT`, `0 UNEXPECTED_EXIT1`.
- `python3 tests/conformance.py --compiler build/rts-o3 --max-eligible 0` (strict ES2026 comparisons on pinned `microsoft/TypeScript` `v7.1.2` `715a8bf8d11b6ffac48be74167ea8caefa09e7a7`, **NOT** baseline-test pass rate):
  - `277` scanned, `161` excluded/incompatible (`incompatible_module_syntax=79`, `incompatible_strict_false=48`, `incompatible_emit_or_checker_opt=15`, `incompatible_other_directive=12`, `incompatible_multifile=5`, `incompatible_ref_or_require=1`, `non_ts_tsx=1`), `116` eligible & run (`0` capped).
  - `zero_directives` (unchanged): **`1/1 pass`**.
  - `target_only_retargeted` (single-value `// @target:` header re-evaluated under strict ES2026): **`9 pass`**, **`106 unsupported_exit1`**, **`0` diffs**, **`0 exit1_non_unsupported`**, **`0`** crashes/timeouts. (All 4 prior false-accept diffs from `e0a60d3` — `scannerES3NumericLiteral{4,6}.ts`, `scannerS7.8.3_A6.1_T1.ts`, `scannerS7.8.4_A7.1_T4.ts` — are now cleanly rejected with `unsupported_exit1`.)

## Confirmed 3-Way Results (`215764f`)

- **Product commit**: `215764fa93ca17b16789f70ab170daf8eaa4fe00` (includes `e0a60d3` printer/comment fixes and `fec40ce` invalid-literal fixes; `d46c21b` modified only `README.md` during verification).
- **TSRS pin**: `.tools/tsrs` at `9551cbe0ec390411cd563b46068ea008ab336dfb` (`build/emitter-ref/Cargo.lock`: `82` entries total — `64` non-local dependencies + `18` local workspace crates).
- **Rattle build** (`build/rts-o3.meta`): `stage5-installed`, `rattle_revision=3237c1496bb7566637d2bacf51c67d8c984d4e56`, `build --unproved -O3 --whole-program --no-fallback --notes --threads 2`, `o3_declined_note=none`, `elapsed_s=2.025`.
- **Host build**: `rustc 1.100.1 (20ddd0171 2026-11-25) -O --edition=2021`.
- **Binaries & SHA-256** (`binaries_unchanged=True` across both runs):
  - `tsrs`: `build/tsrs-emit` (`10f34c280981b1301fc3ddf1e1626ded859b90fd814c803628637f769b7d6702`)
  - `rattle`: `build/rts-o3` (`af56422bdc764090f0c6cbed9c5e14a9d617bb88f8832b32188e2075e7adef5b`)
  - `host`: `build/rts-host` (`2eefa1216a1f271b4b99ea6baaa2d5806c2c762138cbb1ab1fc8b5608c1d9f87`)
- **Environment**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`, `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (`z440`), Python `3.14.10`, pinned CPU `7`, `rss_source=c_wait4_shim`, `2` warmups + `9` rotated trials.
- **Elapsed wall time**: `10.061 s` (`build/emitter-harness/final-wall.json`) and `83.059 s` (`build/emitter-harness/final-emit-time.json`).

### Uninstrumented One-Shot Full CLI (`EXE FILE.ts`) & Peak RSS

Medians; IQRs in parentheses. Every warmup and timed trial was validated byte-for-byte against isolated `tsc 7.1.2` outside timing.

| Workload (in / JS B) | Engine | In MiB/s | Out MiB/s | Wall ms (IQR) | CPU ms (u / s) | Peak RSS KiB (MiB, IQR) | ns/inB | vs `tsrs` | vs `host` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `primitives` (262,218 / 223,024) | `tsrs` | 2.7 | 2.3 | 91.51 (2.11) | 90.92 (86.47 / 4.96) | 19,336 (18.88, 254) | 348.99 | 1.00x | 0.09x |
| | **`rattle`** | **33.9** | **28.8** | **7.39 (0.18)** | **7.18 (6.14 / 1.03)** | **3,184 (3.11, 0)** | **28.16** | **12.39x** | **1.06x** |
| | `host` | 31.9 | 27.1 | 7.84 (0.21) | 7.63 (6.47 / 1.08) | 4,708 (4.60, 32) | 29.91 | 11.67x | 1.00x |
| `functions_calls` (262,196 / 193,260) | `tsrs` | 4.7 | 3.5 | 52.70 (0.60) | 52.24 (48.49 / 3.98) | 17,140 (16.74, 128) | 201.00 | 1.00x | 0.13x |
| | **`rattle`** | **40.3** | **29.7** | **6.20 (0.06)** | **6.02 (4.04 / 2.00)** | **3,408 (3.33, 0)** | **23.65** | **8.50x** | **1.07x** |
| | `host` | 37.7 | 27.8 | 6.63 (0.11) | 6.45 (4.62 / 1.85) | 4,932 (4.82, 16) | 25.28 | 7.95x | 1.00x |
| `arithmetic_chains` (262,313 / 239,479) | `tsrs` | 2.5 | 2.2 | 101.73 (0.94) | 101.06 (96.71 / 4.00) | 18,524 (18.09, 204) | 387.82 | 1.00x | 0.08x |
| | **`rattle`** | **30.4** | **27.7** | **8.24 (0.06)** | **8.04 (6.06 / 2.01)** | **3,184 (3.11, 0)** | **31.42** | **12.34x** | **1.04x** |
| | `host` | 29.1 | 26.5 | 8.61 (0.06) | 8.40 (6.53 / 1.87) | 5,160 (5.04, 40) | 32.82 | 11.82x | 1.00x |
| `comments_mixed` (262,293 / 230,958) | `tsrs` | 5.4 | 4.7 | 46.37 (0.25) | 45.91 (41.92 / 4.00) | 15,948 (15.57, 190) | 176.79 | 1.00x | 0.13x |
| | **`rattle`** | **43.2** | **38.0** | **5.79 (0.04)** | **5.61 (3.73 / 1.86)** | **2,512 (2.45, 0)** | **22.08** | **8.01x** | **1.08x** |
| | `host` | 40.1 | 35.4 | 6.23 (0.06) | 6.03 (5.02 / 1.00) | 4,252 (4.15, 38) | 23.75 | 7.44x | 1.00x |
| `heldout_large` (1,048,616 / 890,360) | `tsrs` | 3.3 | 2.8 | 300.53 (2.64) | 298.91 (282.30 / 16.87) | 47,652 (46.54, 248) | 286.60 | 1.00x | 0.08x |
| | **`rattle`** | **40.1** | **34.1** | **24.93 (0.27)** | **24.60 (18.43 / 6.06)** | **11,920 (11.64, 0)** | **23.77** | **12.06x** | **1.02x** |
| | `host` | 39.4 | 33.4 | 25.41 (0.50) | 25.07 (18.90 / 5.92) | 12,772 (12.47, 34) | 24.23 | 11.83x | 1.00x |

### Opt-in Emitter-Only Phase Timing (`--emit-time`, `4 MiB`/trial, no subtraction)

Medians; IQRs in parentheses. Wall time and peak RSS come strictly from the separate uninstrumented one-shot table above.

| Workload (repeats, total in / JS B) | Engine | Emit ms (IQR) | In MiB/s (IQR) | Out MiB/s (IQR) | ns/inB | ns/outB | vs `tsrs` | vs `host` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `primitives` (16, 4,195,488 / 3,568,384) | `tsrs` | 363.641 (4.119) | 11.0 (0.1) | 9.4 (0.1) | 86.67 | 101.91 | 1.00x | 0.04x |
| | `rattle` | 17.378 (0.115) | 230.2 (1.5) | 195.8 (1.3) | 4.14 | 4.87 | 20.93x | 0.90x |
| | **`host`** | **15.580 (0.253)** | **256.8 (4.1)** | **218.4 (3.5)** | **3.71** | **4.37** | **23.34x** | **1.00x** |
| `functions_calls` (16, 4,195,136 / 3,092,160) | `tsrs` | 348.520 (2.052) | 11.5 (0.1) | 8.5 (0.0) | 83.08 | 112.71 | 1.00x | 0.05x |
| | `rattle` | 20.231 (0.016) | 197.8 (0.2) | 145.8 (0.1) | 4.82 | 6.54 | 17.23x | 0.86x |
| | **`host`** | **17.368 (0.056)** | **230.3 (0.7)** | **169.8 (0.6)** | **4.14** | **5.62** | **20.07x** | **1.00x** |
| `arithmetic_chains` (16, 4,197,008 / 3,831,664) | `tsrs` | 425.684 (1.652) | 9.4 (0.0) | 8.6 (0.0) | 101.43 | 111.10 | 1.00x | 0.05x |
| | `rattle` | 23.977 (0.029) | 166.9 (0.2) | 152.4 (0.2) | 5.71 | 6.26 | 17.75x | 0.85x |
| | **`host`** | **20.468 (0.607)** | **195.6 (5.7)** | **178.5 (5.2)** | **4.88** | **5.34** | **20.80x** | **1.00x** |
| `comments_mixed` (16, 4,196,688 / 3,695,328) | `tsrs` | 299.156 (3.146) | 13.4 (0.1) | 11.8 (0.1) | 71.28 | 80.96 | 1.00x | 0.07x |
| | `rattle` | 21.693 (0.264) | 184.5 (2.2) | 162.5 (2.0) | 5.17 | 5.87 | 13.79x | 0.93x |
| | **`host`** | **20.162 (0.122)** | **198.5 (1.2)** | **174.8 (1.1)** | **4.80** | **5.46** | **14.84x** | **1.00x** |
| `heldout_large` (4, 4,194,464 / 3,561,440) | `tsrs` | 391.862 (3.011) | 10.2 (0.1) | 8.7 (0.1) | 93.42 | 110.03 | 1.00x | 0.05x |
| | `rattle` | 22.121 (0.069) | 180.8 (0.6) | 153.5 (0.5) | 5.27 | 6.21 | 17.71x | 0.92x |
| | **`host`** | **20.261 (0.083)** | **197.4 (0.8)** | **167.6 (0.7)** | **4.83** | **5.69** | **19.34x** | **1.00x** |

All five workloads passed independent byte-exact `tsc 7.1.2` validation on every trial and identical byte checksums across all engines (`primitives`: `4267706915251203968`, `functions_calls`: `4649074210566462416`, `arithmetic_chains`: `1101593632484362496`, `comments_mixed`: `286067777372758272`, `heldout_large`: `1066681101459246408`).

Note the split between measurements: `rattle` leads end-to-end one-shot wall time (`1.02x–1.08x` vs `host`, `8.01x–12.39x` vs `tsrs`) and peak RSS (`2.45–11.64 MiB`), while `host` (`rustc 1.100.1 -O`) leads the emitter-only phase (`1.08x–1.17x` vs `rattle`, `14.84x–23.34x` vs `tsrs`).

## Methodology, scope & limitations

- **Startup/IO vs phase separation**: one-shot `EXE FILE.ts` includes process
  startup, file IO, parse, bind, check, transform, print, and stdout write;
  `--emit-time` isolates transform + JS print only on fresh checked inputs
  inside the same process loop, without subtraction between modes.
- **Fresh checker state per repeat**: every iteration in `--emit` and
  `--emit-time` performs a fresh parse, bind, check, transform, print, checksum,
  and teardown (no cached ASTs or trees).
- **No general language speedup claim**: all benchmark workloads use synthetic
  strict ASCII scripts (no classes, interfaces, modules, imports, enums,
  generics, control flow, destructuring, templates, JSX, or standard libs).
  Results do not generalize to full TypeScript repositories.
- **TSRS does broader semantic/transform work**: `build/tsrs-emit` runs the
  full upstream `tsrs_checker` (with minimal preloaded globals supporting
  `Error.isError`) plus the full `tsrs_transformers` + `tsrs_printer` pipeline,
  so these numbers compare only the shared supported script subset.
- **Known deleted-comment case**: `deleted_comment_redecl.errors.ts`
  (`let /* c */ x = 1;\n// line\nlet   x = 2;\n`) is tested verbatim against
  `tsc 7.1.2` and fails loudly on any difference.
- **Unproved Rattle build & RSS accounting**: `build/rts-o3` compiles with
  `--unproved`; Linux `ru_maxrss` batches at coarse granularity and allocator
  baselines differ across static Rattle, dynamic `rustc`, and `mimalloc` TSRS.
- Raw generated workloads and JSON reports live under gitignored
  `build/emitter-harness/`.
