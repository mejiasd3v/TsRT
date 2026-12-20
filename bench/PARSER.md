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
  `kind pos end depth` (space-separated, raw TSRS `Kind`, full-start UTF-8 byte
  offset `pos` including leading trivia, exclusive byte `end`, root
  `SourceFile` at `depth=0`, ordinary children including operators and
  `EndOfFile`, no synthetic `NodeArray` nodes).
- Positive `REPEATS` seeds `checksum = 0u64` once and accumulates wrapping
  `checksum = checksum * 31 + value` for each of `kind`, `pos`, `end`, `depth`
  of every preorder node across all `REPEATS` parses.
- Exit status is `0` on success. Engines must reject malformed syntax with a
  controlled failure (`exit 1`, non-empty diagnostic on stderr, empty stdout,
  no panic/usage/IO markers) in both dump (`REPEATS=0`) and repeated mode
  (`REPEATS=3`). Error wording is not compared.

## Default engines

| Name | Default path |
| --- | --- |
| `tsrs` | `build/tsrs-parse` |
| `rattle` | `build/rts-o3` |
| `host` | `build/rts-host` |

## Commands

```sh
# Explicit TSRS-only AST differential check
python3 bench/bench_parser.py --tsrs-only --diff-only

# Two-way differential check
python3 bench/bench_parser.py --tsrs build/tsrs-parse --host build/rts-host --diff-only

# Full 3-way differential + benchmark run (defaults: 16 MiB/run, 2 warmups, 9 trials, --cpu auto)
python3 bench/bench_parser.py --json build/bench-parser-results.json

# Custom engine set or sizing
python3 bench/bench_parser.py \
    --engine tsrs=build/tsrs-parse \
    --engine host=build/rts-host \
    --engine rattle=build/rts-o3 \
    --target-mib 16 --warmups 2 --trials 9 --cpu auto \
    --json build/bench-parser-results.json
```

Missing comparison engines fail with a non-zero exit status instead of being
skipped silently.

## Corpus & differential checks

- **`tests/fixtures/*.ts`** (all 13 files, including `*.errors.ts` semantic-error
  fixtures, which are syntactically valid).
- **`bench/parser-corpus/*.ts`** (12 focused valid cases, verified `tsc=0` and
  `rts-host=0`):
  - `empty.ts`, `comments_only.ts`
  - `whitespace.ts`, `crlf.ts`
  - `comments.ts` (line, block, multiline, inline, trailing before EOF)
  - `asi.ts` (automatic semicolon insertion across newlines)
  - `precedence.ts` (`+ - * / %`, parentheses, left-associativity, `== != === !== < <= > >=`)
  - `typed_functions.ts` (0/1/2/3 typed params, typed return, forward call)
  - `nested_calls.ts` (deep nested calls, calls inside binary expressions)
  - `unary.ts` (`-`, `+`, `!`, `- -1`, `+ +2`, `-(a + b) * -c`, `!(a >= b)`, `!!flag`)
  - `gte.ts` (`>=` vs `>` with/without whitespace and comments)
  - `strings_concat.ts` (string literal concatenation in both orders, empty string)
- **`bench/parser-corpus/invalid/*.ts`** (10 malformed syntax cases, verified
  rejected by both `tsc` and `rts-host`): `double_comma_call.ts`,
  `missing_brace.ts`, `missing_init.ts`, `missing_paren.ts`, `missing_rhs.ts`,
  `missing_semicolon_same_line.ts`, `unclosed_call.ts`, `unexpected_token.ts`,
  `unterminated_block_comment.ts`, `unterminated_string.ts`.
  Launcher exec failures (`exit` `126`/`127`) are treated as failures, never as
  syntax rejections.

Before timing any workload, `bench_parser.py` compares full `REPEATS=0` AST
dumps byte-for-byte (including kinds, full-start offsets, ends, and depths) for
files up to `--verify-dump-max-mib` (default `4.0` MiB, covering every generated
profile) and verifies `REPEATS=1` and `REPEATS=repeats` `(total_nodes, checksum)`
across every engine **before** warmups or timed trials, then re-validates every
warmup and timed trial.

## Generated benchmark profiles

Stored deterministically under `build/bench-parser-workloads/` (gitignored).
All profiles stay strictly inside the shared supported TypeScript subset
(initialized `const`/`let`/`var`, `number`/`string`/`boolean` annotations, named
functions with single `return` and typed params, binary arithmetic, comparisons,
literal concatenation, unary ops, parentheses, calls, comments), use globally
unique generated names with no duplicate declarations, and pass `tsc --strict`:

| Profile | Size | Shape |
| --- | ---: | --- |
| `statements` | ~256 KiB | `const`/`let`/`var`, annotations, arithmetic, comparisons, string concat, unary, expression statements |
| `expressions` | ~256 KiB | Nested precedence expressions, parentheses, unary chains, comparisons, string concatenation |
| `functions_calls` | ~256 KiB | Named typed functions (1–3 params, typed return), forward calls, nested multi-arg call trees |
| `mixed_comments` | ~256 KiB | Mixed declarations, functions, calls, ASI, and inline/line/block comments (not scanner-only) |
| `heldout_large` | ~1 MiB | Longer held-out mix with independent templates, identifier prefix (`ho_`), and varied literals |

## Methodology

- **Scope measured**: scanner + parser + full AST construction + preorder
  traversal per repeat (`REPEATS` chosen to parse ~`--target-mib` MiB per
  process invocation to amortize startup). No binding, type checking, or emit.
- **Timing & RSS**: `CLOCK_MONOTONIC` wall time, `wait4` user/sys CPU time, and
  child peak `ru_maxrss` via `bench/rusage_shim.c` (`rss_source: "c_wait4_shim"`).
  Records medians and IQRs for wall ms, CPU ms, MiB/s, Mnode/s, and peak RSS KiB.
- **Controls**: Linux CPU pinning (`--cpu auto` prefers a non-0 core via
  `os.sched_setaffinity`), warmups, and rotating engine order per round.
- **Output**: stdout summary table plus structured JSON (`--json PATH`).

## Limitations

- **Token vs AST**: this harness benchmarks full AST construction and preorder
  traversal (including trivia full-start offsets, exclusive ends, and depths),
  not raw skip-trivia token scanning. Throughput in MiB/s is not directly
  comparable to `bench/bench.py` scanner numbers.
- **Shared subset only**: generated profiles and focused corpus cases target
  the shared supported subset (`const`/`let`/`var`, primitive annotations,
  single-return named functions, expressions, calls, comments, ASI) rather than
  full TypeScript syntax (classes, interfaces, generics, modules, JSX, control
  flow, templates, regexes, Unicode identifiers).
- **Syntax rejection check**: malformed cases check non-zero exit status on
  `REPEATS=0` only (excluding `126`/`127` exec errors) and do not compare error
  wording, error positions, or error recovery ASTs.
- **Pre-timing dump check**: validates structural invariants (`kind >= 0`,
  `0 <= pos <= end <= file_len`, root `depth=0`, `1 <= depth <= prev_depth + 1`)
  and byte-for-byte equality with the reference engine, so subtle TSRS AST
  conventions are inherited from the reference dump.
- **RSS accounting**: Linux deferred split-RSS accounting (`ru_maxrss`) can
  produce ~200–260 KiB batch granularity and static-PIE vs dynamic-link floors;
  compare RSS trends cautiously across engines.
- **Held-out & host variance**: `heldout_large` is still synthetic ASCII in the
  same supported subset, not an arbitrary real-world TypeScript codebase.
  Shared-host frequency scaling (`schedutil`) can widen IQRs slightly.

## TSRS baseline & initial 3-way diff check

Verified locally on z440 (`Intel(R) Xeon(R) CPU E5-2690 v4 @ 2.60GHz`, CPU `1`,
`c_wait4_shim`):

- `python3 bench/bench_parser.py --tsrs-only --diff-only` (default
  `build/tsrs-parse`, `sha256=cf6117ba2370`): **PASS** (`valid 25/25`,
  `invalid 10/10`, controlled `exit=1` rejection in both `dump` and
  `repeats=3` mode).
- `python3 bench/bench_parser.py --diff-only` (`tsrs` `cf6117ba2370`, `rattle`
  `build/rts-o3` `4edb008d46a6`, `host` `build/rts-host` `98016e5b6675`):
  **valid 25/25** byte-for-byte AST dump + checksum match; **invalid 9/10** —
  `bench/parser-corpus/invalid/unterminated_string.ts` was rejected by
  `tsrs` (`exit=1`) but accepted with `exit=0` by both `build/rts-o3` and
  `build/rts-host` (reported to parent; `src/` untouched here).
- `bench/bench_parser.py --tsrs-only --tsrs build/tsrs-target/release/examples/tsrs_parse_bench --bench-only --warmups 1 --trials 5 --target-mib 16`
  (same `sha256=cf6117ba2370`): all 5 workloads passed with `dump_verified=True`
  (parse + preorder AST traversal, `r=64` for 256 KiB profiles and `r=16` for
  1 MiB `heldout_large`): `~28.0–64.6 MiB/s`, `~9.50–11.17 Mnode/s`, peak RSS
  `6.36–15.52 MiB`.
