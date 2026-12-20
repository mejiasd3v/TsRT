# Checker Benchmark & Differential Harness

Pure Python stdlib differential type-checker harness and benchmark runner for
comparing the TsRT and TSRS type checkers. Reuses
[`bench/bench.py`](bench.py)'s timing, CPU pinning, IQR helper, and C
`wait4(2)` RSS shim ([`bench/rusage_shim.c`](rusage_shim.c)),
[`bench/bench_parser.py`](bench_parser.py)'s controlled syntax-rejection check,
and [`bench/bench_binder.py`](bench_binder.py)'s shared `tsc` config,
`SyntaxKind` constants, trivia stripper, strict summary parser, and wall
summarizer, without modifying any existing harness file.

## Executable contract

Standard mode (`parse + bind + check + observe/verify + checksum`):

```text
# Upstream TSRS reference (no --check flag)
build/tsrs-check FILE.ts 0
build/tsrs-check FILE.ts REPEATS

# TsRT native -O3 and host rustc -O
build/rts-o3   --check FILE.ts 0
build/rts-o3   --check FILE.ts REPEATS
build/rts-host --check FILE.ts 0
build/rts-host --check FILE.ts REPEATS
```

- `REPEATS=0` (normal mode only, on check success) prints one LF-terminated
  space-separated unsigned decimal line per named `FunctionDeclaration`,
  `Parameter`, and `VariableDeclaration` in AST preorder (`4` fields):
  `declaration_kind name_pos name_end type_tag`
  - `declaration_kind` uses raw numeric TSRS `SyntaxKind` discriminants
    (`Parameter=170`, `VariableDeclaration=261`, `FunctionDeclaration=263`).
  - `name_pos` and `name_end` use full-start UTF-8 byte offsets including
    leading trivia and exclusive byte ends (same as `--bind`).
  - `type_tag` comes from the actual checked symbol type of variables and
    parameters, and the signature return type for functions, with literal types
    normalized to their primitive family:
    `1=number`, `2=string`, `3=boolean`, `4=void`, `5=any`, `6=undefined`,
    `7=never`, `8=unknown`, `9=null`, `10=object`, `11=array`, `12=union`,
    `13=type parameter`, `14=fixed mutable tuple`. Boolean remains tag `3`.
    Instantiated interface records and objects with methods use tag `10`.
    Type-only method signature parameters have no declaration rows.
- Positive `REPEATS` reads `FILE.ts` once; each iteration performs an
  independent fresh parse + bind + full-source check + observe/verify/checksum
  + drop. Checksum starts at `0u64` once and applies wrapping
  `checksum = checksum * 31 + field` across all 4 fields continuously across
  all rows and iterations. Output is `<total_rows> <checksum>\n` with no
  stderr and no timer calls.
- **Semantic or binder errors** (either normal or `--check-time` mode):
  exit `2`, empty stdout, sorted and deduplicated by `(line, column, code)` on
  stderr as `TS<code> <line> <column>\n` with 1-based positions matching
  `tsc 7.1.2` on ASCII (including CRLF).
- **Syntax error, unsupported construct, or invalid CLI**: exit `1`, empty
  stdout, non-empty stderr (no `check_ns`, panic, usage, or IO markers for
  syntax/unsupported rejections).

### Opt-in checker-only phase timing (`--check-time`)

All three binaries share the identical opt-in CLI (`REPEATS >= 1` only):

```text
build/tsrs-check --check-time FILE.ts REPEATS
build/rts-o3     --check-time FILE.ts REPEATS
build/rts-host   --check-time FILE.ts REPEATS
```

- Measures `Instant` around fresh checker setup and full-source checking
  (forcing diagnostics) on an already parsed and bound program. No IO, parse,
  bind, observation, checksum, teardown, or cache reuse inside the timed phase.
- Stdout matches normal `REPEATS` exactly (`<total_rows> <checksum>\n`).
- On success only, stderr contains exactly `^check_ns [1-9][0-9]*\n$`.
- The harness rejects non-positive/leading-zero/overflowing values,
  `check_ns >= wall_ns`, unexpected stderr in standard mode, or stdout
  mismatches.
- Wall time and peak RSS come exclusively from the separate uninstrumented run
  (no subtraction).

## Default engines

| Name | Default path |
| --- | --- |
| `tsrs` | `build/tsrs-check` |
| `rattle` | `build/rts-o3` |
| `host` | `build/rts-host` |

Missing comparison engines fail with exit `1` instead of being skipped. Engine
SHA-256 hashes are re-verified after every run.

## Corpus & differential checks

Stored under [`bench/checker-corpus/`](checker-corpus/) with metadata in
[`bench/checker-corpus/manifest.json`](checker-corpus/manifest.json), plus
reused `tests/fixtures/*.ts` and `bench/parser-corpus/invalid/*.ts`:

- **`bench/checker-corpus/valid/`** (`6` files, `tsc 7.1.2 --strict` exit `0`,
  hand-verified `expected_rows` including normalized `type_tag` in
  `manifest.json`):
  - `annotations_and_inference.ts` (`14` rows): explicit annotations, `const`
    literal normalization (`42`, `"hello"`, `true`, `false`), unary/binary
    inference.
  - `calls_and_forward.ts` (`17` rows): forward call chain with explicit return
    annotations, leading trivia offsets, trailing commas, nested calls,
    inferred wrapper.
  - `inferred_returns.ts` (`18` rows): inferred single-return `number`,
    `string`, and `boolean` functions consumed by typed and inferred variables.
  - `recursion_and_forward_chain.ts` (`8` rows): bare direct self-call infers
    `never` (tag `7`), downstream `never` propagation, and forward unannotated
    call with a 2-hop inference chain.
  - `crlf_valid.ts` (`6` rows): CRLF line endings with typed/inferred
    declarations and calls.
  - `comments_only.ts` (`0` rows, `allow_empty_rows: true`): trivia only.
- **`bench/checker-corpus/errors/`** (`8` files, exact `TS<code> <line> <column>`
  diagnostics verified against pinned `tsc 7.1.2 --strict` and
  `manifest.json`):
  - `assignability_and_inference.errors.ts` (`5` diags: `TS2322`)
  - `binder_and_checker.errors.ts` (`16` diags: `TS2451`, `TS2300`, `TS2322`,
    `TS2345`, 3-way conflict dedup)
  - `calls_arity_and_types.errors.ts` (`6` diags: `TS2345`, `TS2554`, incl.
    forward calls)
  - `crlf_errors.errors.ts` (`5` diags: `TS2322`, `TS2365`, `TS2345`, `TS2304`
    on CRLF)
  - `cycles_and_nested_calls.errors.ts` (`9` diags: unannotated mutual
    recursion `TS7023` on both members, plus nested wrong-argument short-circuit
    vs `TS2554` arity checks)
  - `missing_names_and_params.errors.ts` (`5` diags: `TS2304`, `TS7006`,
    `TS2349`)
  - `operator_mistakes.errors.ts` (`8` diags: `TS2365`, `TS2362`, `TS2363`,
    `TS2367`)
  - `return_annotation.errors.ts` (`4` diags: `TS2322` on return annotations
    and inferred return propagation)
- **`tests/fixtures/`** (`15` files total, all checked by default):
  - Hand-verified `expected_rows` in `manifest.json` for `primitives.ts` (`6`),
    `functions.ts` (`10`), `forward.ts` (`3`), and `operators.ts` (`4`).
  - `es2026.ts` and `es2026.errors.ts` use `Error.isError`; they run by default
    and can be opted out explicitly with `--skip-es2026` if `tsrs-check` runs
    without `lib.es2026.d.ts`.
- **`bench/parser-corpus/invalid/`** (`19` malformed syntax rejections,
  exit `1`).
- **CLI contract checks**: missing file, alphabetic/negative `REPEATS`, and
  (with `--check-time`) `--check-time FILE.ts 0` must exit `1` with empty
  stdout, non-empty stderr, and no `check_ns`. Subset-only unsupported
  snippets (`const xs = [1];`, `let n: Date = 2;`) are checked on non-`tsrs`
  engines; malformed `function f() { return 1;` is checked on all engines.
- **Negative mutation checks** (enabled by default in `--diff-only`; opt-out
  `--skip-mutations`):
  - Literal type flip (`1 -> 2 -> 3`) verifying `type_tag` is not hardcoded.
  - Body/call/operator/missing-ident mutations (`TS2322`, `TS2345`, `TS2365`,
    `TS2304`) verified against `tsc 7.1.2`.
  - Tail-of-file `TS2322` mutation appended to a temp copy of each of the 5
    generated workloads (in `REPEATS=0`, `REPEATS=1`, and `--check-time=1`)
    proving full-file checking with no early exit or skipping.

`tsc 7.1.2` runs isolated per file in a temporary directory with the exact
strict flags from [`tests/differential.py`](../tests/differential.py) (plus
`--noEmit`). Pre-timing verification compares full non-empty `REPEATS=0` dumps
byte-for-byte and independently recomputes `REPEATS=1`, `REPEATS=3`, and
`REPEATS=repeats` checksums across all engines.

## Generated benchmark workloads

Deterministically generated under gitignored `build/checker-harness/workloads/`.
All 5 profiles use only the shared ASCII script subset (single initialized
`const`/`let`/`var`, primitive values, typed and inferred declarations, numeric
`+`/`*` and other arithmetic/comparisons, string addition, typed parameters,
explicit and inferred single-return functions with no newline after `return`,
forward calls only to explicitly typed functions, no libraries, no imports, and
unique global prefixes). All 5 pass pinned `tsc 7.1.2 --strict` (exit `0`) and
current `build/rts-o3` compiler mode (exit `0`, empty stderr):

| Profile | Size | Rows/pass | Repeats (16 MiB) | Shape |
| --- | ---: | ---: | ---: | --- |
| `typed_decls` | 262,481 B | 6,840 | 64 | Typed and inferred declarations with numeric `+`/`*`/`-`, comparisons, unary `!`, string addition, and a helper call (`td_`) |
| `inference_chains` | 262,341 B | 6,357 | 64 | Bounded-depth (~8) operator and type-inference chains mixing typed roots, arithmetic, comparisons, string concat, and inferred wrappers (`oi_`) |
| `functions_calls` | 262,347 B | 8,631 | 64 | Dense typed-parameter explicit- and inferred-return functions with nested calls (`fc_`) |
| `forward_returns` | 262,533 B | 7,452 | 64 | Forward call chains targeting explicitly typed callees plus downstream inferred wrappers (`fr_`) |
| `heldout_large` | 1,048,656 B | 25,552 | 16 | Independent larger held-out mix combining all 4 patterns with comments (`ho_`) |

## Verification status

- `python3 bench/bench_checker.py --self-test`: **PASS** (validators, fast vs
  naive checksums across `0, 1, 3, 17`, `--check-time` parser, diagnostic
  ordering/dedup/CRLF bounds, manifest structural validity, 5 deterministic
  workload generators).
- `python3 bench/bench_checker.py --diff-only --verify-tsc --check-time --cpu 7`
  on pinned `build/tsrs-check` (`08ef461754cf...`), `build/rts-o3`
  (`4de218bc94b9...`), and `build/rts-host` (`a9cae330435d...`): **PASS**
  (`12.684 s`)
  - `tsc 7.1.2`: **34/34 OK** (`6` valid corpus, `8` error corpus, `15`
    compiler fixtures incl. `es2026.ts`/`es2026.errors.ts`, `5` generated
    workloads).
  - Differential matrix: **valid `11/11`**, **errors `18/18`**,
    **syntax-invalid `19/19`**, **CLI contract `12/12`** (`4/4` per engine),
    **unsupported rejected `3/3`** (`const xs = [1];`,
    `function f() { return 1;`, `let n: Date = 2;`), with `--check-time` smoke
    checks.
  - Negative mutations: **12/12 OK** (`3` type flips, `4` body mutations, `5`
    workload tail mutations).
- Official 3-way benchmarks (`--bench-only --cpu 7 --warmups 2 --trials 9 --target-mib 16`): **PASS** (see tables below).

## Reproduction commands

```sh
# Build pinned TSRS reference driver (use --fetch on a first build if Cargo cache lacks locked deps)
./bench/build-tsrs-checker.sh --fetch   # first build with network prefetch of locked deps only
./bench/build-tsrs-checker.sh           # subsequent strictly offline builds

# Build host and native -O3 TsRT binaries (no fallback)
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh

# Self-test and full 3-way differential verification (no skips)
python3 bench/bench_checker.py --self-test
python3 bench/bench_checker.py --diff-only --verify-tsc --check-time --cpu 7

# Official 3-way benchmarks (separate uninstrumented wall vs opt-in --check-time)
python3 bench/bench_checker.py --bench-only --cpu 7 --warmups 2 --trials 9 --target-mib 16 --json build/checker-harness/final-wall.json
python3 bench/bench_checker.py --bench-only --check-time --cpu 7 --warmups 2 --trials 9 --target-mib 16 --json build/checker-harness/final-check-time.json
```

If a custom standalone `build/tsrs-check` runs without `lib.es2026.d.ts`, pass
`--skip-es2026` explicitly (and report that exclusion).

## Confirmed 3-Way Results (`ab76f29`, 16 MiB × 5 workloads)

- **Repo commit**: `ab76f293dc0f122dd5f4dd29c98ecc60a50b4b1a` (includes
  `4b39a05` TsRT checker and `--check`/`--check-time`, `1eb6493` TSRS
  reference driver, `5a3dd09` checker harness and corpus, `a69ff49`/`ab76f29`
  locked `Cargo.lock` sync from upstream).
- **TSRS pin**: `.tools/tsrs` at `9551cbe0ec390411cd563b46068ea008ab336dfb`
  (`cargo build --release --locked --offline`, `opt-level = 3`, `lto = "fat"`,
  `codegen-units = 1`, `mimalloc-safe`). `build/checker-ref/Cargo.lock` (`81`
  packages) matched `build/checker-ref-repro/Cargo.lock` exactly on `(name,
  version, checksum)` with zero non-local packages missing from
  `.tools/tsrs/Cargo.lock`.
- **Rattle build** (`build/rts-o3.meta`): `stage5-installed`,
  `rattle_revision=3237c1496bb7566637d2bacf51c67d8c984d4e56`,
  `build --unproved -O3 --whole-program --no-fallback --notes --threads 2`,
  `o3_declined_note=none`, `elapsed_s=1.864`.
- **Host build**: `rustc 1.100.1 (20ddd0171 2026-11-25) -O --edition=2021`.
- **Binaries & SHA-256** (verified identical before and after both runs):
  - `tsrs`: `build/tsrs-check` (`08ef461754cf4791ed48bacb19264f895f9b9146cfbb03671be779cc559a0e28`, byte-identical to `build/checker-ref-repro/tsrs-check-repro`)
  - `rattle`: `build/rts-o3` (`4de218bc94b925a058a108b16ca810211776bd71180b6120076f1f9865463ead`)
  - `host`: `build/rts-host` (`a9cae330435dc31b877a002ef76d332d2b5c7908d0637b26a92f837378b3a71b`)
- **Environment**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`,
  `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (`z440`), Python `3.14.10`,
  pinned CPU `7`, `rss_source=c_wait4_shim`, `2` warmups + `9` rotated trials,
  `16.0 MiB/run`.
- **Elapsed wall time**: `223.559 s` (`build/checker-harness/final-wall.json`)
  and `223.295 s` (`build/checker-harness/final-check-time.json`).

An earlier unpinned reference build (`d9444e4324ad...`, linked before `ab76f29`
re-pinned `Cargo.lock`) was archived only in gitignored
`build/checker-harness/initial/` and is excluded from all published results
below.

### Uninstrumented Full Wall (`parse + bind + check + observe/checksum`) & Peak RSS

Medians; IQRs in parentheses:

| Workload | Engine | MiB/s (IQR) | Mrow/s (IQR) | Wall ms (IQR) | CPU ms (u / s) | Peak RSS KiB (MiB, IQR) | ns/B | ns/row | vs `tsrs` | vs `host` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `typed_decls` | `tsrs` | 4.4 (0.0) | 0.12 (0.00) | 3,681.65 (25.91) | 3,663.38 (3,585.80 / 72.58) | 14,396 (14.06, 276) | 219.16 | 8,410.2 | 1.00x | 0.08x |
| | **`rattle`** | **52.4 (0.8)** | **1.43 (0.02)** | **305.86 (4.89)** | **304.44 (303.45 / 0.99)** | **3,188 (3.11, 0)** | **18.21** | **698.7** | **12.04x** | **1.00x** |
| | `host` | 52.4 (0.6) | 1.43 (0.02) | 305.84 (3.49) | 304.31 (301.45 / 2.97) | 5,216 (5.09, 180) | 18.21 | 698.6 | 12.04x | 1.00x |
| `inference_chains` | `tsrs` | 3.5 (0.0) | 0.09 (0.00) | 4,529.93 (32.20) | 4,501.87 (4,435.70 / 74.64) | 13,544 (13.23, 104) | 269.80 | 11,134.2 | 1.00x | 0.07x |
| | **`rattle`** | **52.4 (0.2)** | **1.33 (0.00)** | **305.80 (1.04)** | **304.12 (303.13 / 1.98)** | **3,188 (3.11, 0)** | **18.21** | **751.6** | **14.81x** | **1.01x** |
| | `host` | 51.7 (0.7) | 1.31 (0.02) | 309.98 (4.45) | 308.34 (304.81 / 1.99) | 5,288 (5.16, 40) | 18.46 | 761.9 | 14.61x | 1.00x |
| `functions_calls` | `tsrs` | 8.7 (0.1) | 0.30 (0.00) | 1,838.41 (16.96) | 1,829.09 (1,748.51 / 79.63) | 13,676 (13.36, 230) | 109.49 | 3,328.1 | 1.00x | 0.13x |
| | **`rattle`** | **69.1 (0.2)** | **2.38 (0.01)** | **231.65 (0.70)** | **230.50 (228.53 / 1.98)** | **3,412 (3.33, 0)** | **13.80** | **419.4** | **7.94x** | **1.05x** |
| | `host` | 65.6 (0.2) | 2.26 (0.01) | 243.92 (0.81) | 242.73 (241.57 / 1.99) | 5,392 (5.27, 90) | 14.53 | 441.6 | 7.54x | 1.00x |
| `forward_returns` | `tsrs` | 9.1 (0.1) | 0.27 (0.00) | 1,756.10 (12.57) | 1,746.51 (1,667.80 / 73.60) | 13,596 (13.28, 224) | 104.52 | 3,682.1 | 1.00x | 0.12x |
| | **`rattle`** | **82.3 (0.3)** | **2.45 (0.01)** | **194.66 (0.68)** | **193.53 (191.66 / 1.98)** | **3,188 (3.11, 0)** | **11.59** | **408.2** | **9.02x** | **1.07x** |
| | `host` | 76.6 (0.5) | 2.28 (0.01) | 209.06 (1.27) | 207.78 (206.01 / 1.99) | 5,088 (4.97, 126) | 12.44 | 438.3 | 8.40x | 1.00x |
| `heldout_large` | `tsrs` | 4.1 (0.0) | 0.10 (0.00) | 3,935.70 (22.70) | 3,916.54 (3,829.53 / 90.58) | 26,236 (25.62, 90) | 234.57 | 9,626.7 | 1.00x | 0.06x |
| | **`rattle`** | **69.2 (0.5)** | **1.77 (0.01)** | **231.08 (1.53)** | **229.79 (226.01 / 4.96)** | **11,252 (10.99, 0)** | **13.77** | **565.2** | **17.03x** | **1.06x** |
| | `host` | 65.1 (0.5) | 1.66 (0.01) | 245.90 (1.83) | 244.55 (236.63 / 7.95) | 12,992 (12.69, 58) | 14.66 | 601.5 | 16.01x | 1.00x |

### Opt-in Checker-Only Phase Timing (`--check-time`, no subtraction)

Medians; IQRs in parentheses (wall time and peak RSS come strictly from the uninstrumented table above):

| Workload | Engine | check ms (IQR) | Mrow/s (IQR) | MiB/s (IQR) | ns/B | ns/row | vs `tsrs` | vs `host` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `typed_decls` | `tsrs` | 3,040.31 (16.60) | 0.14 (0.00) | 5.3 (0.0) | 180.98 | 6,945.1 | 1.00x | 0.03x |
| | **`rattle`** | **81.57 (0.44)** | **5.37 (0.03)** | **196.4 (1.1)** | **4.86** | **186.3** | **37.27x** | **1.10x** |
| | `host` | 89.35 (0.14) | 4.90 (0.01) | 179.3 (0.3) | 5.32 | 204.1 | 34.03x | 1.00x |
| `inference_chains` | `tsrs` | 3,872.15 (18.70) | 0.11 (0.00) | 4.1 (0.0) | 230.62 | 9,517.4 | 1.00x | 0.03x |
| | **`rattle`** | **97.45 (0.64)** | **4.17 (0.03)** | **164.3 (1.1)** | **5.80** | **239.5** | **39.73x** | **1.09x** |
| | `host` | 106.61 (0.95) | 3.82 (0.03) | 150.2 (1.3) | 6.35 | 262.0 | 36.32x | 1.00x |
| `functions_calls` | `tsrs` | 1,208.23 (12.09) | 0.46 (0.00) | 13.3 (0.1) | 71.96 | 2,187.3 | 1.00x | 0.06x |
| | **`rattle`** | **65.95 (0.28)** | **8.38 (0.04)** | **242.8 (1.0)** | **3.93** | **119.4** | **18.32x** | **1.14x** |
| | `host` | 75.48 (0.39) | 7.32 (0.04) | 212.1 (1.1) | 4.50 | 136.7 | 16.01x | 1.00x |
| `forward_returns` | `tsrs` | 1,176.12 (12.38) | 0.41 (0.00) | 13.6 (0.1) | 70.00 | 2,466.0 | 1.00x | 0.05x |
| | **`rattle`** | **53.21 (0.30)** | **8.96 (0.05)** | **301.1 (1.7)** | **3.17** | **111.6** | **22.10x** | **1.18x** |
| | `host` | 62.93 (0.27) | 7.58 (0.03) | 254.6 (1.1) | 3.75 | 132.0 | 18.69x | 1.00x |
| `heldout_large` | `tsrs` | 3,319.29 (17.23) | 0.12 (0.00) | 4.8 (0.0) | 197.83 | 8,119.0 | 1.00x | 0.02x |
| | **`rattle`** | **59.19 (0.18)** | **6.91 (0.02)** | **270.3 (0.8)** | **3.53** | **144.8** | **56.08x** | **1.14x** |
| | `host` | 67.61 (0.27) | 6.05 (0.02) | 236.7 (0.9) | 4.03 | 165.4 | 49.10x | 1.00x |

All five workloads passed `dump_verified=True` with identical checksums across all engines (`typed_decls`: `12079508033643484288`, `inference_chains`: `10282896313683459456`, `functions_calls`: `17924073664620349824`, `forward_returns`: `13955112484260509568`, `heldout_large`: `18219045870182559024`).

## Scope & limitations

- **Not a general compiler or language advantage claim**: these measurements
  cover only the shared supported ASCII script subset (no classes, interfaces,
  modules, enums, control-flow narrowing, generics, destructuring, imports,
  emit, or lib checking). They do not generalize to full TypeScript programs or
  end-to-end compilation.
- **TSRS performs substantially broader semantic work**: `build/tsrs-check`
  runs an actual fresh `tsrs_checker` with diagnostics, minimal preloaded
  globals (supporting `Error.isError`), and full TypeScript semantic
  infrastructure (type relations, narrowing, caching, full AST/symbol/signature
  metadata). TsRT checks only its compact subset with literal types normalized
  to primitive families for observation.
- **Synthetic workloads**: all five profiles (including `heldout_large`) are
  deterministic synthetic ASCII scripts, not real-world repositories.
- **Unproved Rattle build**: `build/rts-o3` is compiled with `--unproved`; no
  Rattle proof theorem covers the resulting binary.
- **Phase timer separation**: `--check-time` adds monotonic clock reads
  outside the checking window; wall time and peak RSS come strictly from the
  separate uninstrumented run (no subtraction).
- **RSS accounting**: Linux deferred split-RSS accounting (`ru_maxrss`) batches
  at ~200–260 KiB granularity, and binary/allocator baselines differ (static
  Rattle binary vs dynamic `rustc` host vs `mimalloc` TSRS).
- Raw benchmark JSON files live under gitignored `build/checker-harness/`.

## Conformance library profile

Use `--conformance-lib` with `bench_checker.py` or `bench_emitter.py` to
enable the iterator declarations for differential checks. Both TSRS adapters
accept the same option and use the same declarations. For example, run
`python3 bench/bench_checker.py --suite legacy --diff-only --verify-tsc --conformance-lib`
after building the adapters. Use the same option with the members suite and
the emitter runner. The existing array spread fixtures run in both suites
with the same comparisons and expected diagnostic positions.

The historical adapter library supplies an indexed Array under `noLib`.
It has no Iterable declaration, so the oracle falls back to its array-only
check and reports TS2461 for noniterable values. The added iterator profile
supplies Iterable and the built-in array and string iterator signatures.
The strict ES2026 TypeScript and TSRS CLIs with their normal libraries report
TS2488 for those values. Both CLIs also report TS2488 when run with the
adapter's expanded declarations under `noLib`.

The timing runners continue to use the historical minimal library. Report
metadata records the differential and timing profiles. Differential timer
smoke checks validate the selected profile outside the timing comparisons.

The conformance checker also projects an anonymous function type with one call
signature and no properties, constructor or index signatures to its callable
type tag. This covers the callback parameter in the call-spread fixture. The
declaration checksum comparison still observes each row's kind, position and
type tag.

The phase harness checks that valid overloaded and mixed callable records still
report an unsupported projection. This tag records the callable family.
Standalone wrong-parameter and wrong-result mutations exercise the full type
relation. The TSRS walk retains anonymous function-type parameters and inline
arrow parameters, while the TsRT declaration walk does not enter those
initializers and type annotations. The full row comparison therefore reports
the additional TSRS rows in the call-spread fixture. Keep that result outside
the phase benchmark comparisons.
