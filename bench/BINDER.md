# Binder Benchmark & Differential Harness

Pure Python stdlib differential binder checker and benchmark runner for
comparing the TsRT and TSRS binders. Reuses [`bench/bench.py`](bench.py)'s
timing, CPU pinning, IQR helper, and C `wait4(2)` RSS shim
([`bench/rusage_shim.c`](rusage_shim.c)), plus
[`bench/bench_parser.py`](bench_parser.py)'s controlled syntax-rejection check,
without modifying either file.

## Executable contract

Standard mode (`parse + bind + owner verification + row checksum`):

```text
# Upstream TSRS reference (no --bind flag)
build/tsrs-bind FILE.ts 0
build/tsrs-bind FILE.ts REPEATS

# TsRT native -O3 and host rustc -O
build/rts-o3 --bind FILE.ts 0
build/rts-o3 --bind FILE.ts REPEATS
build/rts-host --bind FILE.ts 0
build/rts-host --bind FILE.ts REPEATS
```

- `REPEATS=0` prints one LF-terminated space-delimited unsigned decimal line
  per named declaration (`FunctionDeclaration`, `Parameter`,
  `VariableDeclaration` only) in AST preorder (`9` fields):
  `declaration_kind name_pos name_end scope_kind scope_pos scope_end symbol_flags first_name_pos declaration_count`
  - All kinds use raw numeric TSRS `SyntaxKind` discriminants (`Parameter=170`,
    `Block=242`, `VariableDeclaration=261`, `FunctionDeclaration=263`,
    `SourceFile=307`).
  - All positions use full-start UTF-8 byte offsets including leading trivia;
    ends are exclusive UTF-8 byte offsets (matching `--parse`).
  - Scope is the actual defining symbol-table owner (`SourceFile` for top-level
    declarations and hoisted top-level `var`, `FunctionDeclaration` for
    parameters and function-body locals including hoisted `var`, nested `Block`
    for block-scoped `let`/`const` and block-local `FunctionDeclaration`).
  - `symbol_flags` uses actual bound TSRS `SymbolFlags` bits
    (`FunctionScopedVariable=1` for `var`/parameters,
    `BlockScopedVariable=2` for `let`/`const`, `Function=16` for functions).
  - `first_name_pos` and `declaration_count` come from the merged symbol's
    declarations list.
  - On every dump and timed row, `tsrs-bind` verifies
    `owner.locals().lookup(symbol.name())` equals the declaration's symbol;
    TsRT enforces the equivalent check for fairness.
- Positive `REPEATS` reads `FILE.ts` once, parses and binds `REPEATS` times
  in-process, seeds `checksum = 0u64` once, updates wrapping
  `checksum = checksum * 31 + field` for all 9 fields of every row continuously
  across all passes, and prints `<total_rows> <checksum>\n`.
- **Syntax error**: exit `1`, non-empty stderr, empty stdout (no
  panic/usage/IO markers).
- **Bind diagnostic**: exit `1`, empty stdout, one `TS<code> <start> <length>`
  line per diagnostic on stderr (unsigned decimal UTF-8 byte offsets, exact
  order matched across engines).

### Opt-in binder-only phase timing (`--bind-time`)

All three binaries share the identical opt-in CLI for isolating binder time:

```text
build/tsrs-bind --bind-time FILE.ts REPEATS   # REPEATS >= 1
build/rts-o3    --bind-time FILE.ts REPEATS
build/rts-host  --bind-time FILE.ts REPEATS
```

- Each fresh parse runs outside the clock.
- Monotonic timer starts immediately before bind and stops immediately after
  bind; `bind_ns` is the strictly positive `u64` sum across all `REPEATS`.
- Owner verification and checksum accumulation run outside the timing window.
- Stdout matches regular `REPEATS` exactly (`<total_rows> <checksum>\n`).
- On success only, stderr contains exactly `^bind_ns [1-9][0-9]*\n$`.
- The harness rejects bogus timing lines, non-positive/overflowing values,
  `bind_ns >= wall_ns`, unexpected stderr in standard mode, or stdout
  mismatches.
- Wall time and peak RSS remain reported exclusively from the separate
  uninstrumented run (no subtraction).

## Default engines

| Name | Default path |
| --- | --- |
| `tsrs` | `build/tsrs-bind` |
| `rattle` | `build/rts-o3` |
| `host` | `build/rts-host` |

Missing comparison engines fail with non-zero exit status instead of being
skipped silently. Every run re-checks engine SHA-256 hashes at exit to confirm
binaries were not modified during testing.

## Corpus & differential checks

Categorized under [`bench/binder-corpus/`](binder-corpus/) with metadata in
[`bench/binder-corpus/manifest.json`](binder-corpus/manifest.json), plus reused
`tests/fixtures/*.ts`, `bench/parser-corpus/*.ts`, and
`bench/parser-corpus/invalid/*.ts`:

- **`bench/binder-corpus/valid/`** (`18` files, `0` syntax errors, `0` bind
  diagnostics, `tsc 7.1.2 --strict` exit `0`):
  `empty.ts`, `comments_only.ts`, `empty_block.ts`, `basic_decls.ts`,
  `multiple_declarators.ts`, `shadowing_scopes.ts`,
  `function_and_nested_blocks.ts`, `nested_functions.ts`,
  `var_hoisting_function.ts`, `var_hoisting_deep_block.ts`,
  `var_merging_same_scope.ts`, `var_merging_multi_declarator.ts`,
  `var_merging_hoisted_and_param.ts`, `param_reuse_across_functions.ts`,
  `block_function_vs_outer_var.ts`, `common_prefixes_underscores.ts`,
  `comments_trivia_offsets.ts`, `uninit_var_let_unused.ts`.
- **`bench/binder-corpus/checker-only/`** (`7` files, `0` bind diagnostics —
  binder exits `0` and emits rows; `tsc 7.1.2 --strict` emits checker-only
  errors):
  `duplicate_function_impl.ts` (`TS2393`, merged `flags=16`, `count=2`),
  `var_redecl_diff_type.ts` (`TS2403`, merged `flags=1`, `count=2`),
  `uninit_const.ts` (`TS1155`, checker grammar check),
  `type_mismatch_and_undef.ts` (`TS2304`, `TS2322`),
  `implicit_any_param.ts` (`TS7006`),
  `wrong_arity_and_call.ts` (`TS2349`, `TS2554`),
  `uninit_var_used.ts` (`TS2454`).
- **`bench/binder-corpus/conflicts/`** (`22` files, exact ordered
  `TS<code> <start> <length>` stderr lines verified against `build/tsrs-bind`
  and `manifest.json`):
  - `TS2451`: `let_let.ts`, `const_const.ts`, `let_const.ts`, `let_var.ts`,
    `let_multi_declarator_dup.ts`, `triple_let.ts`, `nested_block_conflict.ts`.
  - `TS2300`: `var_let.ts`, `fn_var.ts`, `var_fn.ts`, `fn_let.ts`, `let_fn.ts`,
    `dup_param.ts`, `dup_param_triple.ts`, `param_let_same_body.ts`,
    `block_var_vs_outer_let.ts`, `fn_body_let_after_var_block.ts`.
  - `TS1100`: `strict_let_eval.ts`, `var_eval.ts`, `let_arguments.ts`,
    `fn_eval.ts`, `param_arguments.ts`.
- **`tests/fixtures/`** (`15` files total, none ignored):
  - `13` binder-clean fixtures (`*.errors.ts` here are checker-only).
  - `2` explicitly classified `fixture_conflicts` in `manifest.json` (`24`
    total conflicts with `bench/binder-corpus/conflicts/`):
    - `duplicate_params.errors.ts` (binder `TS2300`; `tsc` also reports
      checker-only `TS2322`/`TS2345`/`TS7006`).
    - `redeclare.errors.ts` (binder `TS2300`/`TS2451`; `tsc` also reports
      checker-only `TS2322`).
- **`bench/parser-corpus/*.ts`** (`15` syntactically valid files, binder-clean).
- **`bench/parser-corpus/invalid/*.ts`** (`19` malformed syntax rejections).

Total binder matrix: **`53` valid/checker-only**, **`24` conflicts**,
**`19` syntax-invalid**, plus **`54/54` `tsc 7.1.2 --strict` checks** (all `47`
corpus files, `2` conflict fixtures, and `5` generated workloads).

### Key upstream TSRS binder behaviors confirmed

- `bind_each_statement_functions_first` binds `FunctionDeclaration` nodes
  before other statements in `SourceFile` and `Block`, so `var_fn.ts` and
  `let_fn.ts` emit the function's offset first (`TS2300 28 1` then
  `TS2300 4 1`).
- `report_duplicate_declaration` emits `TS2451` only when the existing symbol
  has `BlockScopedVariable`; otherwise it emits `TS2300` (`let_var.ts` →
  `TS2451`, `var_let.ts` → `TS2300`).
- On conflicts, `report_duplicate_declaration` returns a new symbol without
  overwriting the existing table entry, so 3-way conflicts (`triple_let.ts`,
  `dup_param_triple.ts`, `duplicate_params.errors.ts`, `redeclare.errors.ts`)
  report the first declaration twice.
- Standalone `bind_source_file` runs without `lib.*.d.ts`, so `var_eval.ts`
  and `strict_let_eval.ts` emit only `TS1100` (not the extra `TS2300`/`TS2451`
  seen in full `tsc 7.1.2` runs with default libs).
- Function-body `Block` has `ContainerFlags::None` (shares the
  `FunctionDeclaration`'s locals table), so `param_let_same_body.ts` emits
  `TS2300`. Nested `Block` owns its locals (`242`), while `var` hoists to the
  enclosing `FunctionDeclaration` (`263`) or `SourceFile` (`307`).

## Generated benchmark workloads

Deterministically generated under gitignored `build/binder-harness/workloads/`.
All profiles contain zero invalid duplicate declarations, stay inside the
shared parser subset, avoid `lib.dom.d.ts` global collisions
(`lt_`/`ms_`/`nb_`/`md_`/`ho_` prefixes), and pass pinned `tsc 7.1.2 --strict`
with exit `0`:

| Profile | Size | Rows/pass | Repeats | Total | Shape |
| --- | ---: | ---: | ---: | ---: | --- |
| `large_table` | 262,467 B | 5,409 | 64 | 16.0 MiB | Large flat `SourceFile` symbol table with distinct names, varied prefixes/underscores, multi-declarators |
| `many_small_scopes` | 262,480 B | 7,470 | 64 | 16.0 MiB | Many small `FunctionDeclaration` scopes with typed parameters and local bindings |
| `nested_blocks` | 262,576 B | 5,184 | 64 | 16.0 MiB | Nested and sibling lexical `Block` scopes with shadowing and `var` hoisting |
| `merged_decls` | 262,643 B | 6,720 | 64 | 16.0 MiB | Valid merged `var` declarations across `SourceFile`, `FunctionDeclaration`, nested hoisted blocks, and parameters |
| `heldout_large` | 1,048,762 B | 22,435 | 16 | 16.0 MiB | Independent held-out mix combining all shapes plus comments/trivia (`ho_` prefix) |

## Commands

```sh
# Rebuild host and native -O3 binaries (no fallback)
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh

# Pre-benchmark verification
python3 tests/differential.py --compiler build/rts-o3
python3 tests/test_keywords.py --engine build/rts-o3 --tsrs build/tsrs-scan
python3 tests/test_comments.py --engine build/rts-o3 --tsrs build/tsrs-scan
python3 bench/bench.py --tsrs build/tsrs-scan --host build/rts-host --engine rattle-o3=build/rts-o3 --reference tsrs --diff-only --arena-check --cpu 7
python3 bench/bench_parser.py --diff-only --cpu 7
python3 bench/bench_binder.py --self-test
python3 bench/bench_binder.py --diff-only --verify-tsc --bind-time --cpu 7

# Full 3-way benchmarks (16 MiB/run, 2 warmups, 9 rotated trials, CPU 7)
python3 bench/bench_binder.py --bench-only --cpu 7 --warmups 2 --trials 9 --target-mib 16 --json build/binder-harness/final-wall.json
python3 bench/bench_binder.py --bench-only --bind-time --cpu 7 --warmups 2 --trials 9 --target-mib 16 --json build/binder-harness/final-bind-time.json
```

Raw benchmark JSON files live under gitignored `build/binder-harness/`.

## Confirmed 3-Way Results (`0cc1f59`, 16 MiB × 5 workloads)

- **Repo commit**: `0cc1f59acb44977ff0adb575c45535e12916fae9` (includes `ada8931` CLI binder diagnostics and `0cc1f59` harness fixture classification)
- **TSRS pin**: `.tools/tsrs` at `9551cbe0ec390411cd563b46068ea008ab336dfb` (`cargo build --release --locked`, `opt-level = 3`, `lto = "fat"`, `codegen-units = 1`, `mimalloc-safe`)
- **Rattle build**: `3237c1496bb7566637d2bacf51c67d8c984d4e56` (`stage5-installed`, `build --unproved -O3 --whole-program --no-fallback --notes --threads 2`, `o3_declined_note=none`, `elapsed_s=1.720`)
- **Host build**: `rustc 1.100.1 (20ddd0171 2026-11-25) -O --edition=2021`
- **Binaries & SHA-256** (verified identical before and after both runs):
  - `tsrs`: `build/tsrs-bind` (`f6e7ed41f87be6b7773766d224836b581ea50ec7eed46e7b4d794f16a6df772e`)
  - `rattle`: `build/rts-o3` (`ce44716dd9c8e0b4db20c87348fb36d90518ee9364d6453acc706b251c21e8a5`)
  - `host`: `build/rts-host` (`977f9c0a2d67aa7b35526f8ad1bfa2b4d136ab0e885d2faa469cb8f65566056c`)
  - Parser ref: `build/tsrs-parse` (`cf6117ba23709b4ba993c24ecff86d60e6297d796c2d84f5d3b01535b0fb01b5`)
  - Scanner ref: `build/tsrs-scan` (`48a83065416f1ab9ec51bdf9fecf3f34e6026e45cb0f7f0d8098cfd5a66722d4`)
- **Environment**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`, `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (`z440`), Python `3.14.10`, pinned CPU `7`, `rss_source=c_wait4_shim`, `2` warmups + `9` rotated trials, `16.0 MiB/run`.
- **Elapsed wall time**: `48.457 s` (`final-wall.json`) and `48.359 s` (`final-bind-time.json`).

### Pre-benchmark verification

- `tests/differential.py --compiler build/rts-o3`: **PASS** (`15` fixtures, `0` failures; `3` unsupported checked).
- `tests/test_keywords.py --engine build/rts-o3 --tsrs build/tsrs-scan`: **PASS** (`1,858` cases).
- `tests/test_comments.py --engine build/rts-o3 --tsrs build/tsrs-scan`: **PASS** (`34` checks).
- `bench/bench.py --diff-only --arena-check --cpu 7`: **PASS** (`23/23` scanner files; `arena_alloc.ts` RSS delta `tsrs -12 KiB`, `host -16 KiB`, `rattle-o3 +12 KiB`).
- `bench/bench_parser.py --diff-only --cpu 7`: **PASS** (`valid 30/30`, `invalid 19/19`).
- `bench/bench_binder.py --self-test`: **PASS**.
- `bench/bench_binder.py --diff-only --verify-tsc --bind-time --cpu 7`: **PASS** (`tsc 7.1.2` `54/54`; `valid/checker 53/53`, `conflicts 24/24`, `syntax-invalid 19/19`).

### Uninstrumented Full Wall (`parse + bind + owner verify + checksum`) & Peak RSS

Medians; IQRs in parentheses:

| Workload | Engine | MiB/s (IQR) | Mrow/s (IQR) | Wall ms (IQR) | CPU ms (u / s) | Peak RSS KiB (MiB, IQR) | ns/B | ns/row | vs `tsrs` | vs `host` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `large_table` | `tsrs` | 32.9 (0.3) | 0.71 (0.01) | 487.66 (4.02) | 484.98 (443.64 / 41.79) | 7,920 (7.73, 244) | 29.03 | 1,408.7 | 1.00x | 0.28x |
| | **`rattle`** | **119.7 (0.6)** | **2.59 (0.01)** | **133.78 (0.67)** | **132.98 (131.04 / 1.98)** | **2,524 (2.46, 0)** | **7.96** | **386.5** | **3.65x** | **1.01x** |
| | `host` | 118.0 (0.5) | 2.55 (0.01) | 135.79 (0.57) | 135.01 (133.02 / 1.99) | 4,508 (4.40, 18) | 8.08 | 392.2 | 3.59x | 1.00x |
| `many_small_scopes` | `tsrs` | 30.1 (0.3) | 0.90 (0.01) | 532.11 (4.51) | 529.41 (493.90 / 35.84) | 7,900 (7.71, 118) | 31.68 | 1,113.0 | 1.00x | 0.25x |
| | **`rattle`** | **126.7 (0.3)** | **3.78 (0.01)** | **126.44 (0.31)** | **125.73 (124.52 / 1.00)** | **2,748 (2.68, 0)** | **7.53** | **264.5** | **4.21x** | **1.06x** |
| | `host` | 120.0 (0.2) | 3.58 (0.01) | 133.53 (0.19) | 132.79 (130.81 / 1.99) | 4,544 (4.44, 14) | 7.95 | 279.3 | 3.98x | 1.00x |
| `nested_blocks` | `tsrs` | 35.1 (0.1) | 0.73 (0.00) | 456.53 (1.19) | 454.02 (418.73 / 36.80) | 7,560 (7.38, 68) | 27.17 | 1,376.0 | 1.00x | 0.26x |
| | **`rattle`** | **141.9 (0.7)** | **2.94 (0.01)** | **112.92 (0.56)** | **112.20 (110.92 / 1.97)** | **2,524 (2.46, 0)** | **6.72** | **340.3** | **4.04x** | **1.04x** |
| | `host` | 135.9 (0.3) | 2.81 (0.01) | 117.94 (0.27) | 117.19 (115.14 / 1.98) | 4,476 (4.37, 8) | 7.02 | 355.5 | 3.87x | 1.00x |
| `merged_decls` | `tsrs` | 30.0 (0.4) | 0.81 (0.01) | 533.65 (6.74) | 530.42 (491.23 / 39.73) | 7,816 (7.63, 134) | 31.75 | 1,240.8 | 1.00x | 0.30x |
| | **`rattle`** | **104.9 (0.1)** | **2.81 (0.00)** | **152.87 (0.11)** | **152.00 (151.15 / 0.99)** | **2,300 (2.25, 0)** | **9.09** | **355.5** | **3.49x** | **1.04x** |
| | `host` | 101.1 (0.3) | 2.71 (0.01) | 158.62 (0.40) | 157.73 (156.14 / 1.98) | 4,372 (4.27, 6) | 9.44 | 368.8 | 3.36x | 1.00x |
| `heldout_large` | `tsrs` | 31.3 (0.9) | 0.70 (0.02) | 510.66 (15.43) | 508.16 (455.50 / 56.69) | 16,180 (15.80, 76) | 30.43 | 1,422.6 | 1.00x | 0.28x |
| | **`rattle`** | **115.8 (0.3)** | **2.60 (0.01)** | **138.15 (0.37)** | **137.37 (134.39 / 2.98)** | **10,588 (10.34, 0)** | **8.23** | **384.9** | **3.70x** | **1.05x** |
| | `host` | 110.1 (0.5) | 2.47 (0.01) | 145.32 (0.68) | 144.49 (139.42 / 4.96) | 10,680 (10.43, 18) | 8.66 | 404.8 | 3.51x | 1.00x |

### Opt-in Binder-Only Phase Timing (`--bind-time`, no subtraction)

Medians; IQRs in parentheses (wall time and peak RSS come strictly from the uninstrumented table above):

| Workload | Engine | bind ms (IQR) | Mrow/s (IQR) | MiB/s (IQR) | ns/B | ns/row | vs `tsrs` | vs `host` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `large_table` | `tsrs` | 149.30 (0.73) | 2.32 (0.01) | 107.3 (0.5) | 8.89 | 431.3 | 1.00x | 0.22x |
| | **`rattle`** | **31.98 (0.11)** | **10.83 (0.04)** | **501.0 (1.8)** | **1.90** | **92.4** | **4.67x** | **1.01x** |
| | `host` | 32.43 (0.16) | 10.67 (0.05) | 493.9 (2.4) | 1.93 | 93.7 | 4.60x | 1.00x |
| `many_small_scopes` | `tsrs` | 170.73 (1.34) | 2.80 (0.02) | 93.8 (0.7) | 10.16 | 357.1 | 1.00x | 0.14x |
| | **`rattle`** | **23.78 (0.14)** | **20.10 (0.12)** | **673.6 (3.9)** | **1.42** | **49.7** | **7.18x** | **1.04x** |
| | `host` | 24.69 (0.07) | 19.37 (0.05) | 648.9 (1.8) | 1.47 | 51.6 | 6.92x | 1.00x |
| `nested_blocks` | `tsrs` | 137.90 (0.55) | 2.41 (0.01) | 116.2 (0.5) | 8.21 | 415.6 | 1.00x | 0.16x |
| | **`rattle`** | **21.91 (0.08)** | **15.14 (0.05)** | **731.5 (2.5)** | **1.30** | **66.0** | **6.29x** | **1.02x** |
| | `host` | 22.31 (0.14) | 14.87 (0.09) | 718.2 (4.5) | 1.33 | 67.3 | 6.18x | 1.00x |
| `merged_decls` | `tsrs` | 169.51 (0.90) | 2.54 (0.01) | 94.6 (0.5) | 10.08 | 394.1 | 1.00x | 0.21x |
| | **`rattle`** | **35.37 (0.03)** | **12.16 (0.01)** | **453.2 (0.4)** | **2.10** | **82.2** | **4.79x** | **1.03x** |
| | `host` | 36.36 (0.17) | 11.83 (0.05) | 440.9 (2.0) | 2.16 | 84.5 | 4.66x | 1.00x |
| `heldout_large` | `tsrs` | 150.19 (0.90) | 2.39 (0.01) | 106.5 (0.6) | 8.95 | 418.4 | 1.00x | 0.23x |
| | **`rattle`** | **33.68 (0.47)** | **10.66 (0.14)** | **475.1 (6.4)** | **2.01** | **93.8** | **4.46x** | **1.02x** |
| | `host` | 34.26 (0.14) | 10.48 (0.04) | 467.1 (1.9) | 2.04 | 95.4 | 4.38x | 1.00x |

All five workloads passed `dump_verified=True` with identical checksums across all engines (`large_table`: `11494079778679686144`, `many_small_scopes`: `6306902861824898176`, `nested_blocks`: `18288029626522091392`, `merged_decls`: `10886590193287903424`, `heldout_large`: `357628711672065792`).

## Limitations & Scope

- **Not a general compiler speedup claim**: these measurements cover only the
  shared supported script subset (no classes, interfaces, modules, enums,
  control-flow narrowing, destructuring, generics, type checking, emit, or lib
  files). They do not generalize to full TypeScript programs or end-to-end
  compilation.
- **TSRS performs substantially broader work**: upstream
  `tsrs_binder::bind_source_file` also constructs control-flow graphs, full
  AST metadata (parent pointers, node/emit flags, container chains), and
  supports the full TypeScript language. TsRT binds only its compact flat-arena
  AST and scoped symbol tables.
- **Synthetic workload**: all benchmark profiles (including `heldout_large`)
  are deterministic synthetic ASCII scripts inside the shared subset, not
  real-world TypeScript repositories.
- **Unproved build**: `build/rts-o3` is compiled with `--unproved`; no Rattle
  proof theorem covers the resulting binary.
- **Phase timer overhead**: `--bind-time` adds two monotonic clock reads per
  repeat outside the bind call, so wall time and peak RSS must always be read
  from the separate uninstrumented run.
- **RSS accounting**: Linux deferred split-RSS accounting (`ru_maxrss`) batches
  at ~200–260 KiB granularity, and binary/allocator baselines differ (static
  Rattle binary vs dynamic `rustc` host vs `mimalloc` TSRS).
