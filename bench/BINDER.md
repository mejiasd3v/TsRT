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

## Corpus & upstream findings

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
  - `duplicate_function_impl.ts` (`TS2393` — binder merges with `flags=16`,
    `declaration_count=2`).
  - `var_redecl_diff_type.ts` (`TS2403` — binder merges with `flags=1`,
    `declaration_count=2`).
  - `uninit_const.ts` (`TS1155` — emitted in `tsrs_checker/src/grammarchecks.rs`,
    not parser or binder).
  - `type_mismatch_and_undef.ts` (`TS2304`, `TS2322`).
  - `implicit_any_param.ts` (`TS7006`).
  - `wrong_arity_and_call.ts` (`TS2349`, `TS2554`).
  - `uninit_var_used.ts` (`TS2454`).
- **`bench/binder-corpus/conflicts/`** (`22` files, exact `TS<code> <start> <length>`
  stderr lines and order verified against `build/tsrs-bind` and manifest):
  - `TS2451`: `let_let.ts`, `const_const.ts`, `let_const.ts`, `let_var.ts`,
    `let_multi_declarator_dup.ts`, `triple_let.ts`, `nested_block_conflict.ts`.
  - `TS2300`: `var_let.ts`, `fn_var.ts`, `var_fn.ts`, `fn_let.ts`, `let_fn.ts`,
    `dup_param.ts`, `dup_param_triple.ts`, `param_let_same_body.ts`,
    `block_var_vs_outer_let.ts`, `fn_body_let_after_var_block.ts`.
  - `TS1100`: `strict_let_eval.ts`, `var_eval.ts`, `let_arguments.ts`,
    `fn_eval.ts`, `param_arguments.ts`.
- **Reused suites**:
  - `tests/fixtures/*.ts` (`13` files; `*.errors.ts` are checker-only).
  - `bench/parser-corpus/*.ts` (`15` syntactically valid files).
  - `bench/parser-corpus/invalid/*.ts` (`19` malformed syntax rejections).

### Key upstream TSRS binder behaviors confirmed

- `bind_each_statement_functions_first` binds `FunctionDeclaration` nodes
  before other statements in `SourceFile` and `Block`, so `var_fn.ts` and
  `let_fn.ts` report the function's offset first (`TS2300 28 1` then
  `TS2300 4 1`).
- `report_duplicate_declaration` emits `TS2451` only when the existing symbol
  has `BlockScopedVariable`; otherwise it emits `TS2300`. Thus `let_var.ts`
  emits `TS2451` while `var_let.ts` emits `TS2300`.
- On conflicts, `report_duplicate_declaration` returns a new symbol without
  overwriting the existing table entry, so 3-way conflicts (`triple_let.ts`,
  `dup_param_triple.ts`) report the first declaration twice.
- Standalone `bind_source_file` runs without `lib.*.d.ts`, so `var_eval.ts`
  and `strict_let_eval.ts` report only `TS1100` (not the extra `TS2300`/`TS2451`
  seen in full `tsc 7.1.2` runs with default libs).
- Function-body `Block` has `ContainerFlags::None` (shares the
  `FunctionDeclaration`'s locals table), so `param_let_same_body.ts` conflicts
  with `TS2300`. Nested `Block` creates its own locals table, so block-scoped
  functions and variables are owned by `Block` (`242`) while `var` hoists to
  the enclosing `FunctionDeclaration` (`263`) or `SourceFile` (`307`).
- Every generated workload uses `lt_`/`ms_`/`nb_`/`md_`/`ho_` prefixes to
  avoid colliding with `lib.dom.d.ts` globals such as `top` when verified
  under `tsc 7.1.2 --strict`.

## Generated benchmark workloads

Deterministically generated under gitignored `build/binder-harness/workloads/`.
All profiles contain zero invalid duplicate declarations, stay inside the
shared parser subset, and pass pinned `tsc 7.1.2 --strict` with exit `0`:

| Profile | Target size | Shape |
| --- | ---: | --- |
| `large_table` | ~256 KiB | Large flat `SourceFile` symbol table with distinct names, varied prefixes/underscores, multi-declarators |
| `many_small_scopes` | ~256 KiB | Many small `FunctionDeclaration` scopes with typed parameters and local bindings |
| `nested_blocks` | ~256 KiB | Nested and sibling lexical `Block` scopes with shadowing and `var` hoisting |
| `merged_decls` | ~256 KiB | Valid merged `var` declarations across `SourceFile`, `FunctionDeclaration`, nested hoisted blocks, and parameters |
| `heldout_large` | ~1 MiB | Independent held-out mix combining all shapes plus comments/trivia (`ho_` prefix) |

## Measurement methodology

- **Default run (uninstrumented)**: full `parse + bind + owner verification +
  row checksum` per repeat, source read once per process, no disk writes per
  trial. Pinned CPU `7`, `2` warmups + `9` rotated trials, `16.0 MiB` per
  workload, `wait4(2)` via C shim (`bench/rusage_shim.c`), reporting medians
  and IQRs for wall ms, CPU ms, MiB/s, Mrow/s, ns/B, ns/row, and peak RSS.
- **Separate `--bind-time` run (opt-in)**: identical workloads, repeats,
  warmups, rotated trials, and pinned CPU `7`; reports binder-only median/IQR
  `bind_ms`, `Mrow/s`, `MiB/s`, `ns/B`, `ns/row`, and speedup vs reference.
  Wall time and peak RSS are not taken from instrumented runs and no
  subtraction is performed.
- Optional `--calibrate --min-wall-ms MS` scales repeat counts upward when the
  fastest engine finishes below `MS`.
- Pre-timing verification compares full `REPEATS=0` 9-field dumps byte-for-byte
  (up to `--verify-dump-max-mib`, default `4.0` MiB), enforces non-empty rows,
  and checks `REPEATS=1`, `REPEATS=3`, and `REPEATS=repeats` checksums across
  all engines; every warmup and timed trial re-checks the summary line.

## Commands

```sh
# Pure Python unit self-test
python3 bench/bench_binder.py --self-test

# Verify corpus manifest and generated workloads with pinned tsc 7.1.2 --strict
python3 bench/bench_binder.py --diff-only --verify-tsc --cpu 7

# Full 3-way differential check (standard + --bind-time smoke)
python3 bench/bench_binder.py --diff-only --cpu 7
python3 bench/bench_binder.py --diff-only --bind-time --cpu 7

# Uninstrumented 3-way full wall/RSS benchmark (16 MiB/run, 2 warmups, 9 rotated trials, CPU 7)
python3 bench/bench_binder.py --cpu 7 --json build/binder-harness/results-wall.json

# Opt-in 3-way binder-only phase timing benchmark (same inputs, repeats, CPU 7)
python3 bench/bench_binder.py --bind-time --cpu 7 --json build/binder-harness/results-bind-time.json
```

Raw benchmark JSON files live under gitignored `build/binder-harness/`.
Performance figures are intentionally omitted here until independent probe
verification is complete.

## Limitations

- Measures the shared supported script subset (no classes, interfaces, modules,
  enums, control-flow narrowing, destructuring, generics, or lib files).
- `tsrs-bind` runs upstream `tsrs_binder::bind_source_file` including flow
  node creation and full AST metadata; TsRT uses its compact flat-arena AST
  and binder tables.
- Per-repeat `--bind-time` adds `Instant::now()` / clock reads outside the
  bind call (twice per iteration) to isolate bind-only time, so wall/RSS must
  always be read from the separate uninstrumented run.
- Peak RSS (`ru_maxrss`) reflects Linux deferred split-RSS accounting and
  different binary/allocator baselines (static Rattle vs dynamic host `rustc`
  vs `mimalloc` TSRS).
