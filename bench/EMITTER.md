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

- **`bench/emitter-corpus/valid/`** (`15` files, `tsc 7.1.2 --strict` exit `0`):
  - `tier: "compiler"` (`11` files):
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
    - `token_separation_and_precedence.ts` — `- -1`, `+ +1`, `-(-1)`, `+(-1)`,
      `-(+1)`, `!(!true)`, `1 - -2`, `1 + +2`, `1 - +2`, grouping, arithmetic,
      comparisons.
    - `typed_erasure.ts` — erased variable, parameter, and return annotations
      with trailing commas.
    - `function_formatting.ts` — single-line, multiline, mixed-end, and
      trailing-comma multiline parameter formatting.
  - `tier: "extended"` (`4` files, outside the narrower legacy `src/checker.rt`
    `CheckOptions::compiler()` subset; run by default and opt-out only with
    explicit `--skip-extended`):
    - `block_and_multistmt_formatting.ts` — empty/single-line/multiline blocks
      and multi-statement function bodies.
    - `literals_and_ops_extended.ts` — escaped strings, `null`/`undefined`,
      `**`, shifts, bitwise, logical ops, unary `~`.
    - `multi_declarations.ts` — multi-declarator lists, uninitialized
      `var`/`let`, empty statement `;`, inline comment.
    - `nested_scopes_and_shadowing.ts` — nested blocks, shadowing, `var`
      hoisting, parameter reuse across functions.
- **`bench/emitter-corpus/errors/`** (`3` files, `tsc 7.1.2 --strict` exit `2`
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

## Commands

```sh
# Pure unit self-test (no engine binaries or tsc needed)
python3 bench/bench_emitter.py --self-test

# Smoke-test corpus, fixtures, and generated workloads against pinned tsc 7.1.2
python3 bench/bench_emitter.py --tsc-only --json build/emitter-harness/tsc-smoke.json

# Full 3-way differential conformance (including --emit-time smoke checks)
python3 bench/bench_emitter.py --diff-only --emit-time --cpu 7

# Benchmark (1): uninstrumented end-to-end one-shot EXE FILE.ts
python3 bench/bench_emitter.py --bench-only --mode wall --cpu 7 --warmups 2 --trials 9 \
  --json build/emitter-harness/wall-oneshot.json

# Benchmark (2): opt-in --emit-time phase on fresh checked inputs (4 MiB/trial)
python3 bench/bench_emitter.py --bench-only --mode emit-time --cpu 7 --warmups 2 --trials 9 \
  --target-mib 4.0 --json build/emitter-harness/emit-time.json
```

If an engine does not yet implement `tier: "extended"` fixtures or `Error.isError`,
opt out explicitly with `--skip-extended` / `--skip-es2026` and report the
exclusion.

## Smoke-test status (no engine timings yet)

- `python3 bench/bench_emitter.py --self-test`: **PASS** (`5` workload
  generators, `tsc` flags matching `tests/differential.py`, fast vs naive byte
  checksums across `0, 1, 3, 17`, `--emit-time` parser, `line:column TS<code>`
  diagnostic parser with CRLF bounds, byte diff helper, manifest check incl.
  exact `deleted_comment_redecl.errors.ts` bytes).
- `python3 bench/bench_emitter.py --tsc-only --json build/emitter-harness/tsc-smoke.json`:
  **PASS (`38/38 OK`)** — `15` valid emitter corpus files, `5` valid
  `tests/fixtures/*.ts` (incl. `es2026.ts`), `3` error emitter corpus files
  (incl. `deleted_comment_redecl.errors.ts`, `crlf_semantic.errors.ts`,
  `comments_and_type_errors.errors.ts`), `10` error `tests/fixtures/*.errors.ts`
  (incl. `es2026.errors.ts`), and `5` generated workloads.
- Engine binaries (`build/tsrs-emit`, `build/rts-o3`, `build/rts-host` with the
  new emitter/printer port) are built by separate agents and have not been
  benchmarked here yet.

## Methodology, scope & limitations

- **Startup/IO vs phase separation**: one-shot `EXE FILE.ts` includes process
  startup, file IO, parse, bind, check, transform, print, and stdout write;
  `--emit-time` isolates transform + JS print only on fresh checked inputs
  inside the same process loop, without subtraction between modes.
- **Fresh checker state per repeat**: every iteration in `--emit` and
  `--emit-time` performs a fresh parse, bind, check, transform, print, checksum,
  and teardown (no cached ASTs or trees).
- **Limited ASCII subset**: all benchmark workloads use synthetic strict ASCII
  scripts (no classes, interfaces, modules, imports, enums, generics, control
  flow, destructuring, templates, JSX, or standard libs). Results do not
  generalize to full TypeScript repositories.
- **Known deleted-comment case**: `deleted_comment_redecl.errors.ts`
  (`let /* c */ x = 1;\n// line\nlet   x = 2;\n`) is tested verbatim against
  `tsc 7.1.2` and fails loudly on any difference.
- **Unproved Rattle build & RSS accounting**: `build/rts-o3` compiles with
  `--unproved`; Linux `ru_maxrss` batches at coarse granularity and allocator
  baselines differ across static Rattle, dynamic `rustc`, and `mimalloc` TSRS.
- Raw generated workloads and JSON reports live under gitignored
  `build/emitter-harness/`.
