# Parser Benchmark & Differential AST Harness

Pure Python stdlib differential AST checker and benchmark runner for comparing
the TsRT and TSRS parsers. Reuses [`bench/bench.py`](bench.py)'s timing, CPU
pinning, IQR helper, and C `wait4(2)` RSS shim ([`bench/rusage_shim.c`](rusage_shim.c))
without modifying the scanner benchmark.

## Executable contract

Every parser executable implements:

```text
EXE --parse FILE.ts 0         # dump one line per AST node (preorder via TSRS for_each_child)
EXE --parse FILE.ts REPEATS   # read file once, parse to AST REPEATS times in-process,
                              # traverse each AST (reset/free each iteration), and print:
                              # "<total_nodes> <cumulative_u64_checksum>"
```

- `REPEATS=0` prints one ASCII decimal line per AST node in preorder:
  `kind pos end depth` (space-separated, 0-based raw TSRS `Kind`, full-start
  UTF-8 byte offset `pos` including leading trivia, exclusive byte `end`, root
  `SourceFile` at `depth=0`, ordinary children including operators and
  `EndOfFile`, no synthetic `NodeArray` nodes).
- Positive `REPEATS` seeds `checksum = 0u64` once and accumulates wrapping
  `checksum = checksum * 31 + value` for each of `kind`, `pos`, `end`, `depth`
  of every preorder node across all `REPEATS` parses.
- Exit status is `0` on success. Engines reject malformed syntax with a
  controlled non-zero exit (`exit 1`, diagnostic on stderr, empty stdout, no
  panic/usage/IO markers) in both dump (`REPEATS=0`) and repeated (`REPEATS=3`)
  mode. Error wording is not compared.

## Default engines

| Name | Default path |
| --- | --- |
| `tsrs` | `build/tsrs-parse` |
| `rattle` | `build/rts-o3` |
| `host` | `build/rts-host` |

## Commands

```sh
# Rebuild host and native -O3 binaries (no fallback)
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh

# Pre-benchmark correctness checks
python3 tests/differential.py --compiler build/rts-o3
python3 tests/test_keywords.py --engine build/rts-o3 --tsrs build/tsrs-scan
python3 tests/test_comments.py --engine build/rts-o3 --tsrs build/tsrs-scan
python3 bench/bench.py --tsrs build/tsrs-scan --host build/rts-host --engine rattle-o3=build/rts-o3 --reference tsrs --diff-only --arena-check --cpu 7
python3 bench/bench_parser.py --diff-only --cpu 7

# Matched 3-way parser benchmark (16 MiB/run, 2 warmups, 9 rotated trials, CPU 7)
python3 bench/bench_parser.py --cpu 7 --json build/bench-parser-results.json
```

Missing comparison engines fail with a non-zero exit status instead of being
skipped silently. Raw benchmark JSON lives under gitignored `build/`
(`build/bench-parser-results.json`).

## Corpus & differential checks

- **`tests/fixtures/*.ts`** (13 files, including `*.errors.ts` semantic-error
  fixtures, which are syntactically valid).
- **`bench/parser-corpus/*.ts`** (15 focused valid cases):
  `asi.ts`, `comments.ts`, `comments_only.ts`, `crlf.ts`, `empty.ts`,
  `exponentiation.ts`, `gte.ts`, `line_sep_asi.ts`, `nested_calls.ts`,
  `precedence.ts`, `strings_concat.ts`, `trailing_commas.ts`,
  `typed_functions.ts`, `unary.ts`, `whitespace.ts`.
- **`bench/parser-corpus/invalid/*.ts`** (19 malformed syntax cases):
  `call_empty_comma.ts`, `double_comma_call.ts`, `missing_brace.ts`,
  `missing_init.ts`, `missing_paren.ts`, `missing_rhs.ts`,
  `missing_semicolon_same_line.ts`, `param_empty_comma.ts`,
  `pow_unary_neg.ts`, `pow_unary_nested.ts`, `pow_unary_not.ts`,
  `pow_unary_paren_operand.ts`, `pow_unary_pos.ts`,
  `pow_unary_rhs_chain.ts`, `pow_unary_tilde.ts`, `unclosed_call.ts`,
  `unexpected_token.ts`, `unterminated_block_comment.ts`,
  `unterminated_string.ts`. Launcher exec failures (`126`/`127`) are treated
  as failures, never as syntax rejections.

Before timing any workload, `bench_parser.py` compares full `REPEATS=0` AST
dumps byte-for-byte (up to `--verify-dump-max-mib`, default `4.0` MiB) and
verifies `REPEATS=1` and `REPEATS=repeats` `(total_nodes, checksum)` across
every engine, then re-validates every warmup and timed trial.

## Generated benchmark profiles

Stored deterministically under gitignored `build/bench-parser-workloads/`. All
profiles stay inside the shared supported TypeScript subset and pass
`tsc --strict`:

| Profile | Size | Nodes/pass | Repeats | Total | Shape |
| --- | ---: | ---: | ---: | ---: | --- |
| `statements` | 262,233 B | 67,118 | 64 | 16.0 MiB | `const`/`let`/`var`, annotations, arithmetic, comparisons, string concat, unary, expression statements |
| `expressions` | 262,164 B | 93,242 | 64 | 16.0 MiB | Nested precedence expressions, parentheses, unary chains, comparisons, string concatenation |
| `functions_calls` | 262,443 B | 53,192 | 64 | 16.0 MiB | Named typed functions (1–3 params, typed return), forward calls, nested multi-arg call trees |
| `mixed_comments` | 262,324 B | 39,648 | 64 | 16.0 MiB | Mixed declarations, functions, calls, ASI, and inline/line/block comments |
| `heldout_large` | 1,048,983 B | 238,851 | 16 | 16.0 MiB | Longer held-out mix with independent templates, identifier prefix (`ho_`), and varied literals |

## Confirmed 3-Way Results (`2937ff5`, 16 MiB × 5 workloads)

- **Repo commit**: `2937ff5a00fe7b2407b6c60c82be5f7357b314b0` (clean source; includes `4ac2c73` and `5ff3a34`)
- **TSRS pin**: `.tools/tsrs` at `9551cbe0ec390411cd563b46068ea008ab336dfb` (`cargo build --release --locked`, `opt-level = 3`, `lto = "fat"`, `codegen-units = 1`, `mimalloc-safe`)
- **Rattle build**: `3237c1496bb7566637d2bacf51c67d8c984d4e56` (`stage5-installed`, `build --unproved -O3 --whole-program --no-fallback --notes --threads 2`, `o3_declined_note=none`, `elapsed_s=1.659`)
- **Host build**: `rustc 1.100.1 (20ddd0171 2026-11-25) -O --edition=2021`
- **Binaries & SHA-256** (verified identical before and after benchmark):
  - `tsrs`: `build/tsrs-parse` (`cf6117ba23709b4ba993c24ecff86d60e6297d796c2d84f5d3b01535b0fb01b5`)
  - `rattle`: `build/rts-o3` (`bbb20b493a60f433b3d1d2f0710a3b003d4448d361e1a9dbc5a507508d1abd39`)
  - `host`: `build/rts-host` (`12aeb52664bbf8063dc109070b90fff2cc5b6631d702d0cb40ee90dc53a542e8`)
  - Scanner ref: `build/tsrs-scan` (`48a83065416f1ab9ec51bdf9fecf3f34e6026e45cb0f7f0d8098cfd5a66722d4`)
- **Environment**: `Linux-7.3.6-17-omarchy-x86_64-with-glibc2.44`, `Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz` (z440), Python `3.14.10`, pinned CPU `7`, `rss_source=c_wait4_shim`, `2` warmups + `9` rotated trials, `16.0 MiB/run`.
- **Wall time**: `40.958 s` total command wall time (`28.266 s` sum of 135 timed trials).

### Pre-benchmark verification

- `tests/differential.py --compiler build/rts-o3`: **PASS** (`13` fixtures, `0` failures; `3` unsupported checked).
- `tests/test_keywords.py --engine build/rts-o3 --tsrs build/tsrs-scan`: **PASS** (`1,858` cases).
- `tests/test_comments.py --engine build/rts-o3 --tsrs build/tsrs-scan`: **PASS** (`34` checks).
- `bench/bench.py --diff-only --arena-check --cpu 7`: **PASS** (`21/21` scanner fixtures; `arena_alloc.ts` RSS delta `tsrs +12 KiB`, `host -28 KiB`, `rattle-o3 +20 KiB`).
- `bench/bench_parser.py --diff-only --cpu 7`: **PASS** (`valid 28/28`, `invalid 19/19`).
- Deterministic parser stress probes (`193` cases against `build/rts-o3`): `135` exact match, `32` reject match, `18` known subset gaps rejected, `0` AST diffs, `0` accepted bad syntax, `0` checksum mismatches, `1` strict contextual-`let` rejection (`let let = 1;`).

### Throughput, Latency, Cost & Peak RSS (medians; IQRs in parentheses)

| Workload | Engine | MiB/s (IQR) | Mnode/s (IQR) | Wall ms (IQR) | CPU ms (user / sys) | Peak RSS KiB (MiB, IQR) | ns/B | ns/node | vs `tsrs` | vs `host` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `statements` | `tsrs` | 41.5 (0.7) | 11.15 (0.20) | 385.23 (7.01) | 383.18 (341.46 / 43.73) | 7,648 (7.47, 170) | 22.95 | 89.7 | 1.00x | 0.32x |
| | **`rattle`** | **130.0 (0.8)** | **34.89 (0.21)** | **123.13 (0.72)** | **122.34 (121.68 / 0.99)** | **2,032 (1.98, 0)** | **7.34** | **28.7** | **3.13x** | **1.00x** |
| | `host` | 130.4 (0.9) | 35.00 (0.25) | 122.75 (0.87) | 121.98 (120.48 / 0.99) | 4,200 (4.10, 42) | 7.31 | 28.6 | 3.14x | 1.00x |
| `expressions` | `tsrs` | 28.2 (0.8) | 10.50 (0.28) | 568.39 (15.51) | 565.13 (506.55 / 62.59) | 11,640 (11.37, 192) | 33.88 | 95.2 | 1.00x | 0.28x |
| | **`rattle`** | **94.0 (0.3)** | **35.06 (0.10)** | **170.20 (0.48)** | **169.26 (169.11 / 0.00)** | **2,704 (2.64, 0)** | **10.14** | **28.5** | **3.34x** | **0.93x** |
| | `host` | 101.1 (0.7) | 37.69 (0.26) | 158.34 (1.09) | 157.34 (154.85 / 1.99) | 4,712 (4.60, 24) | 9.44 | 26.5 | 3.59x | 1.00x |
| `functions_calls` | `tsrs` | 45.3 (0.6) | 9.63 (0.13) | 353.53 (4.97) | 351.40 (312.45 / 38.78) | 7,248 (7.08, 94) | 21.05 | 103.8 | 1.00x | 0.31x |
| | **`rattle`** | **154.0 (0.5)** | **32.73 (0.11)** | **104.00 (0.36)** | **103.32 (103.12 / 0.00)** | **1,808 (1.77, 0)** | **6.19** | **30.5** | **3.40x** | **1.06x** |
| | `host` | 145.8 (0.4) | 30.99 (0.09) | 109.86 (0.31) | 109.20 (107.34 / 1.98) | 3,760 (3.67, 66) | 6.54 | 32.3 | 3.22x | 1.00x |
| `mixed_comments` | `tsrs` | 64.5 (0.8) | 10.23 (0.12) | 248.15 (3.01) | 246.54 (226.58 / 21.88) | 6,576 (6.42, 92) | 14.78 | 97.8 | 1.00x | 0.34x |
| | **`rattle`** | **195.2 (0.6)** | **30.94 (0.10)** | **82.01 (0.26)** | **81.50 (80.56 / 0.99)** | **1,360 (1.33, 0)** | **4.89** | **32.3** | **3.03x** | **1.02x** |
| | `host` | 191.0 (0.7) | 30.28 (0.12) | 83.81 (0.33) | 83.23 (81.38 / 1.98) | 3,528 (3.45, 50) | 4.99 | 33.0 | 2.96x | 1.00x |
| `heldout_large` | `tsrs` | 41.3 (0.5) | 9.86 (0.11) | 387.49 (4.38) | 385.08 (328.85 / 57.58) | 15,908 (15.54, 184) | 23.09 | 101.4 | 1.00x | 0.30x |
| | **`rattle`** | **138.6 (0.3)** | **33.10 (0.06)** | **115.45 (0.22)** | **114.73 (111.75 / 2.96)** | **6,736 (6.58, 0)** | **6.88** | **30.2** | **3.36x** | **1.02x** |
| | `host` | 135.9 (0.6) | 32.44 (0.14) | 117.81 (0.52) | 117.07 (112.30 / 4.97) | 9,000 (8.79, 62) | 7.02 | 30.8 | 3.29x | 1.00x |

All five workloads passed `dump_verified=True` with identical checksums across all engines (`statements`: `18035882398464534464`, `expressions`: `1769853476562212160`, `functions_calls`: `1229271788415472832`, `mixed_comments`: `10684763909147025728`, `heldout_large`: `4319631289894049888`).

## Limitations & Scope

- **Narrower syntax & AST**: `rattle` and `host` parse the shared supported subset into a compact 24-byte flat-arena AST (`kind`, `flags`, `pos`, `end`, intrusive links, `data`) rather than full TypeScript syntax/AST. Known unsupported syntax includes strict contextual `let` (`let let = 1;`), classes, interfaces, generics, modules, JSX, control flow, templates, regexes, assignment, ternary, comma expressions, object/array literals, indexing, `++`/`--`, bigint literals, literal/array/`null` type nodes, optional/default/rest parameters, and non-ASCII identifiers (only U+2028/U+2029 terminate ASCII identifiers and private identifiers).
- **TSRS parser metadata & source copy**: upstream TSRS populates full AST metadata (parent pointers, `SubtreeFacts`, JSDoc/directive/pragma/import hooks). Inside a `Region`, `parse_source_file_embedded` delegates to `parse_source_file` (copying source text into the region each repeat since `parse_source_file_static` is private) and records slots in a fixed `1 << 20` non-reusable `SOURCE_TEXTS` array (cleared on region drop via `on_free`).
- **Parse + walk scope**: benchmarks measure scanning + parsing + AST construction + full preorder traversal per repeat (no binding, type checking, or emit); throughput is not directly comparable to scanner-only `bench/bench.py` numbers.
- **RSS accounting**: Linux deferred split-RSS accounting (`ru_maxrss`) batches at ~200–260 KiB granularity, and binary/allocator baselines differ (static Rattle binary vs dynamic `rustc` host vs `mimalloc` TSRS).
- **Unproved build**: `build/rts-o3` is compiled with `--unproved`; no Rattle proof theorem covers it.
- **Synthetic workload**: `heldout_large` is synthetic ASCII in the shared supported subset, not an arbitrary real-world TypeScript codebase.
