# TsRT

TsRT (TypeScript Rattle) is an experimental TypeScript compiler written in
[Rattle](https://github.com/anthropics/rattle). The initial target is a small
subset of TypeScript 7.1 scripts. The [differential tests](tests/README.md)
use Microsoft's TypeScript 7.1.2 compiler as an independent reference.

## Current scope

The compiler lives in [src/main.rt](src/main.rt), [src/binder.rt](src/binder.rt),
[src/parser.rt](src/parser.rt) and [src/scanner.rt](src/scanner.rt), using
Rattle's Rust dialect with no TypeScript runtime dependency:

- `src/scanner.rt` is a bounded ASCII port of upstream `tsrs`'s plain scanner.
- `src/parser.rt` is a compact flat-arena recursive-descent / precedence-climbing
  port of core `tsrs_parser` built directly atop `src/scanner.rt`.
- `src/binder.rt` is a flat-arena port of core `tsrs_binder` built directly atop
  `src/parser.rt` with real per-scope open-addressing hash tables.
- `src/main.rt` consumes the parsed AST and bound `BoundProgram` directly (no
  separate `lex()` pass or independent parser) to collect function signatures,
  resolve symbols, type-check, report diagnostics, and emit JavaScript.

### Compiler mode (`build/rts FILE.ts`)

Run `build/rts path.ts` (or `build/rts-o3 path.ts`) on a trusted local fixture
(single-argument mode requires a `.ts` suffix). JavaScript goes to stdout.
Semantic errors go to stderr as `line:column TSnumber` and exit with status 2
after emission. Success returns 0. Unsupported syntax or a CLI error returns 1
with no JavaScript.

Supported compiler checking and emit subset:

- Single initialized `const`, `let` and `var` declarations with optional
  `number`, `boolean` or `string` types.
- Named functions with a single `return` statement (no newline after `return`),
  primitive parameters (optional annotations; trailing commas allowed),
  inferred or annotated return types, nested calls (trailing commas allowed)
  and primitive expressions.
- Simple decimal numbers (no leading zero, no leading/trailing dot, no
  separators, exponents, radix prefixes or `n` suffix), unescaped printable
  ASCII strings, booleans, grouping, prefix `! - +`, arithmetic (`+ - * / %`),
  comparisons (`< <= > >= == != === !==`), and string concatenation.
- ES2026 `Error.isError(value)` calls, including arity and boolean result checks.
- Line comments (`//`), block comments (`/* ... */`), leading `#!` shebangs,
  semicolons, and ASI as handled by the scanner and parser.

**Binder, parser, and scanner support are broader than compilation.** Compiler
mode runs `binder::bind` on the parsed AST, resolves function, parameter, and
top-level variable lookups through the bound per-scope tables, and emits
selected binder diagnostics directly as semantic errors (exit status 2 after
JavaScript emission, matching `tsc 7.1.2`):

- Simple top-level duplicate `let`/`const` declarations and `let` followed by
  `var` (`TS2451`, first declaration's type wins for downstream checks).
- `var` followed by `let` and duplicate function parameters (`TS2300`, first
  parameter's type wins in the body; positional call checking and `TS7006`
  still apply; repeated `(line, column, code)` diagnostics are deduplicated).

Other bind diagnostics and merges remain explicitly rejected as `unsupported`
with exit status 1 and no partial JavaScript: strict-mode `eval`/`arguments`
names (`TS1100`, where `tsc` also reports lib conflicts), merged `var`
declarations (`var`+`var`, `TS2403`), duplicate `function` implementations
(`TS2393`), and `function` conflicting with `var`/`let`/`const` in either order.
Constructs parsed into the AST or tokenized outside the compiler subset (such as
nested blocks, extra binary operators like `**`, shifts, bitwise or logical
operators, prefix `~`, `null`, `TypeReference` annotations, additional keyword
types, empty statements, multi-declarator lists, uninitialized variable
declarations, bare `return`, general property access, and tokens outside the
parser grammar) are likewise rejected as `unsupported` with exit status 1 and no
partial JavaScript. Forward or recursive calls require an annotated return type.
TsRT lacks full scope and literal-type analysis, a standard library, syntax
error recovery, and a general formatter. Only use trusted test files.

### Binder CLI (`build/rts --bind FILE.ts REPEATS` / `--bind-time`)

The binary exposes binder modes using `src/binder.rt` atop `src/parser.rt` and
`src/scanner.rt`:

```sh
build/rts --bind FILE.ts 0              # dump one line per named declaration in AST preorder:
                                        # "<declaration_kind> <name_pos> <name_end> <scope_kind> <scope_pos> <scope_end> <symbol_flags> <first_name_pos> <declaration_count>"
build/rts --bind FILE.ts REPEATS        # read once, fresh parse + bind + verify REPEATS times
                                        # in-process (no timer calls), print:
                                        # "<total_rows> <wrapping_u64_checksum>"
build/rts --bind-time FILE.ts REPEATS   # REPEATS >= 1 only; same stdout as --bind, times only
                                        # binder::bind per iteration with std::time::Instant
                                        # (CLOCK_MONOTONIC) and prints "bind_ns <total>" on
                                        # stderr on success only
```

Rows cover named `FunctionDeclaration`, `Parameter`, and `VariableDeclaration`
nodes in AST preorder using raw numeric TSRS `Kind`, full-start UTF-8 byte
offsets (including leading trivia), exclusive byte ends, owning scope table
metadata, bound `SymbolFlags` bits, and the merged symbol's `first_name_pos` and
`declaration_count`. Every dumped and timed row verifies that looking up the
symbol name in its owner scope table returns that symbol. Positive `REPEATS`
seeds `checksum = 0u64` once and accumulates
`checksum = checksum.wrapping_mul(31).wrapping_add(value)` across all 9 fields
in row order across all iterations; each iteration drops its AST and
`BoundProgram`.

In `--bind-time`, parsing, bind diagnostic checks, and row/checksum verification
run outside the clock on every iteration, and elapsed nanoseconds are
accumulated with checked `u64` arithmetic. On syntax errors, all binder modes
exit with status 1, empty stdout, and a non-empty stderr diagnostic (no
`bind_ns`). On bind diagnostics (`TS1100`, `TS2300`, `TS2451`), they exit with
status 1, empty stdout, and `TS<code> <start> <length>` (unsigned decimal byte
offsets) per line on stderr (no `bind_ns`). `--bind-time` rejects `REPEATS = 0`
with status 1, empty stdout, and no `bind_ns`.

Use `./bench/build-tsrs-binder.sh` to build the upstream reference driver
(`build/tsrs-bind`), and see [bench/BINDER.md](bench/BINDER.md) for full binder
differential/benchmark instructions and measurements. No performance conclusions
are reported here.

### Parser CLI (`build/rts --parse FILE.ts REPEATS`)

The binary exposes a parser mode using `src/parser.rt` atop `src/scanner.rt`:

```sh
build/rts --parse FILE.ts 0         # dump one line per AST node (preorder):
                                    # "<kind> <pos> <end> <depth>"
build/rts --parse FILE.ts REPEATS   # read once, independently parse to AST and
                                    # traverse REPEATS times in-process, print:
                                    # "<total_nodes> <wrapping_u64_checksum>"
```

Traversal follows TSRS `for_each_child` preorder (starting at `SourceFile` with
`depth = 0`, including binary operator tokens and `EndOfFile`, excluding
`PrefixUnaryExpression` operator tokens and synthetic `NodeArray`/`SyntaxList`
nodes). `kind` is the 0-based raw TSRS `Kind`, `pos` is the full-start UTF-8
byte offset (including leading trivia), and `end` is the exclusive byte end.
Positive `REPEATS` seeds `checksum = 0u64` once and accumulates
`checksum = checksum.wrapping_mul(31).wrapping_add(value)` for each of `kind`,
`pos`, `end`, `depth` across all preorder nodes and iterations. Malformed or
unsupported input exits with status 1, empty stdout, and
`line:column unsupported: ...` on stderr.

See [bench/PARSER.md](bench/PARSER.md) for the parser differential harness,
corpus, matched AST fields, and measurements. No performance conclusions are
reported here.

### Scanner CLI (`build/rts FILE.ts REPEATS`)

The same binary exposes a streaming scanner mode using the compiler's
`Scanner` with no token collection and no rescans (for example, `>` is always a
single `GreaterThanToken`, trivia is skipped):

```sh
build/rts FILE.ts 0         # dump one line per non-EOF token: "<kind> <start> <end>"
build/rts FILE.ts REPEATS   # scan REPEATS times in-process (positive integer)
                            # print "<total_non_eof_tokens> <wrapping_u64_checksum>"
```

Positions are decimal UTF-8 byte offsets. The checksum starts at `0u64` and for
each non-EOF token updates left-to-right as
`checksum.wrapping_mul(31).wrapping_add(kind as u64).wrapping_mul(31).wrapping_add(token_start as u64).wrapping_mul(31).wrapping_add(token_end as u64)`.
`REPEATS = 0` streams lines to stdout; `REPEATS > 0` emits stdout only after
all repeats succeed. Unsupported input exits with status 1 and
`line:column unsupported: ...` on stderr.

See [bench/README.md](bench/README.md) for the TSRS scanner reference driver,
corpus, differential runner and measurement methodology.

## TSRS port and attribution

[src/scanner.rt](src/scanner.rt), [src/parser.rt](src/parser.rt), and
[src/binder.rt](src/binder.rt) are adapted from
[oxc-project/tsrs](https://github.com/oxc-project/tsrs) at commit
[`9551cbe0ec390411cd563b46068ea008ab336dfb`](https://github.com/oxc-project/tsrs/tree/9551cbe0ec390411cd563b46068ea008ab336dfb)
(`crates/tsrs_scanner/src/scanner.rs`,
`crates/tsrs_parser/src/parser_{1,2,3}.rs`,
`crates/tsrs_binder/src/binder.rs`, and
`crates/tsrs_ast/src/{kind.rs,precedence.rs,generated.rs,symbolflags.rs}`,
Apache-2.0). Upstream license and notices are kept in
[third_party/tsrs/LICENSE](third_party/tsrs/LICENSE) and
[third_party/tsrs/NOTICE](third_party/tsrs/NOTICE).

### Binder scope and limitations

Ported core script binder (`src/binder.rt`):

- Real per-scope open-addressing hash tables backed by a flat `slot_pool`
  (collision-safe exact byte-slice comparison; empty blocks allocate zero slots)
  plus checker-ready `BoundProgram` storage (`scopes`, `symbols`, `extra_decls`,
  `decl_symbols`, `diagnostics`).
- Scope and declaration semantics matching TSRS for the parser's script subset:
  `SourceFile` scope, `FunctionDeclaration` scopes for parameters and direct
  function-body locals (`ContainerFlags::None` on function body `Block`), nested
  lexical `Block` scopes (including block-scoped `function` declarations),
  `var` hoisting to the nearest `SourceFile` or `FunctionDeclaration`,
  functions-first binding order in `SourceFile` and `Block`, shadowing, and
  declaration merging (`var`+`var`, `Parameter`+`var`, `function`+`function`)
  with exact `SymbolFlags` (`FunctionScopedVariable`, `BlockScopedVariable`,
  `Function`).
- Reports bind diagnostics with non-trivia byte spans and upstream ordering:
  `TS1100` (`eval`/`arguments` declaration names), `TS2451` (conflicts with an
  existing `BlockScopedVariable`), and `TS2300` (other duplicate conflicts).
  Conflicting declarations receive a fresh symbol not inserted into the scope
  table.

Limitations relative to TSRS:

- No control-flow graph (CFG) construction, no modules/exports, classes,
  interfaces, enums, namespaces, destructuring binding patterns, JSDoc, or error
  recovery. Expression, return, and empty statements are skipped during binding
  because the parser subset cannot place declarations or bind diagnostics inside
  them.
- TSRS performs substantially more work per bind (CFG nodes, parent pointers,
  full AST/symbol metadata, module/export/member tables, and expression-subtree
  checks), so binder comparisons cover only the matched script subset.
- Compiler mode remains narrower than the binder: nested blocks, multi-declarator
  lists, uninitialized variables, `eval`/`arguments` (`TS1100`), merged `var`
  and `function` redeclarations, and `function`/variable conflicts are rejected
  as `unsupported` rather than compiled. Simple top-level `let`/`const`/`var`
  conflicts (`TS2451`/`TS2300`) and duplicate parameters (`TS2300`) are emitted
  as semantic errors (exit status 2) after JS output.

### Parser scope and limitations

Ported core grammar (`src/parser.rt`):

- Statements and declarations: `SourceFile`, `VariableStatement`,
  `VariableDeclarationList` (`var`, `let`, `const`), `VariableDeclaration`
  (comma-delimited declarators, optional type, optional initializer),
  `FunctionDeclaration` (optional return type, formal `Parameter` list with
  optional types and trailing commas), `Block`, `ReturnStatement`,
  `ExpressionStatement`, and `EmptyStatement`.
- Types: keyword types (`any`, `unknown`, `string`, `number`, `bigint`,
  `symbol`, `boolean`, `undefined`, `never`, `object`, `void`) and
  identifier-only `TypeReference`.
- Expressions: parenthesized grouping, prefix unary (`+`, `-`, `!`, `~`),
  precedence-climbing binary operators (`||`, `??`, `&&`, `|`, `^`, `&`, `==`,
  `!=`, `===`, `!==`, `<`, `>`, `<=`, `>=`, `<<`, `>>`, `>>>`, `+`, `-`, `*`,
  `/`, `%`, right-associative `**`) with parser-driven
  `re_scan_greater_than_token()`, chained property access (allowing keyword
  names), nested calls (with trailing commas), identifiers (including contextual
  keywords), numeric/string literals, and `true`/`false`/`null`.
- Trivia/ASI: comments, whitespace, line breaks, semicolons, and ASI matching
  TSRS `can_parse_semicolon()`. Rejects unparenthesized prefix unary on the left
  of `**`, unterminated strings, `++`/`--`, and syntax outside the subset with
  no error-recovery swallowing.

Limitations relative to TSRS:

- TSRS supports a substantially fuller TypeScript/JavaScript grammar (control
  flow, classes, interfaces, objects, arrays, assignments, conditionals,
  modules, generics, templates, JSX, JSDoc, regexes, etc.) and much richer AST
  metadata (parent pointers, full node flags, cooked literal/identifier values,
  full diagnostics, and error recovery).
- TsRT stores a compact 24-byte arena `Node` (`kind`, `flags`, `pos`, `end`,
  `first_child`, `next_sibling`, `data`) with no synthetic list nodes.
  Parser benchmarks compare matched AST fields (`kind`, `pos`, `end`, `depth`)
  rather than full TSRS AST payloads or metadata.

### Scanner scope and limits

Ported scope (plain `scan`, `skip_trivia = true`, `Standard` variant):

- All 167 `Kind` numeric discriminants (`0..=166`), exact byte spans, and all
  85 keywords via the upstream perfect hash (`0x9E68_67BF`) with literal lookup
  tables.
- ASCII identifiers (`[A-Za-z_$][A-Za-z0-9_$]*`), private identifiers (`#...`),
  ASCII whitespace, line breaks (`\r`, `\n`, UTF-8 U+2028/U+2029), leading `#!`
  shebang at byte 0, and `//` / `/* ... */` comments (raw UTF-8 bytes allowed
  inside comments).
- `'` and `"` string literals with upstream-matching ASCII escape span
  advancement and flags; decimal, fractional, exponent, `0x`/`0b`/`0o`,
  `_`-separator, leading-zero, and BigInt (`n`) numeric spans; all
  `Standard`-variant punctuators/operators; `re_scan_greater_than_token()`
  (called only by the parser, not scanner bench mode); lazy line/column helper.

Explicit scanner limits: returns `ScanError` (`unsupported`) for non-ASCII
bytes outside comments (other than U+2028/U+2029 line breaks), template
literals (`` ` ``), Unicode identifier escapes (`\`), unterminated `/* ... */`
comments, lone `#`, `#!` after byte 0, invalid/control ASCII bytes, and sources
larger than `u32::MAX` bytes. Omits cooked values, JSX/JSDoc/regex rescanning,
conflict markers, `@ts-*` directives, `mark`/`rewind`, remaining `re_scan_*` /
`skip_trivia_ex` helpers, and SIMD scanning.

## Build and tests

All Rattle builds currently pass `--unproved`, so no proof covers the resulting
binaries. Use x86-64 Linux with AVX2, Git 2.49+, Bash, GNU tools, gcc, rustup,
and a space-free checkout path.

### Stage 0 build and `-O3` build

`scripts/build.sh` fetches the pinned Rattle revision, builds AnTT with the
upstream nightly and musl target, and runs the stage 0 compiler to produce
`build/rts`. Allow substantial time and disk space (cached under `.tools/`).
Once an `-O3`-capable Rattle compiler is available under `.tools/rattle`,
`scripts/build-o3.sh` builds `build/rts-o3` at whole-program `-O3`:

```sh
./scripts/build.sh
THREADS=2 ./scripts/build-o3.sh
./build/rts-o3 tests/fixtures/functions.ts
./build/rts-o3 --bind tests/fixtures/functions.ts 0
./build/rts-o3 --bind-time tests/fixtures/functions.ts 1
./build/rts-o3 --parse tests/fixtures/primitives.ts 0
./build/rts-o3 tests/fixtures/primitives.ts 0
```

### Verification commands

```sh
(cd tests && nub ci)
./scripts/test-host.sh
python3 tests/differential.py --compiler build/rts-o3
python3 tests/test_comments.py
python3 tests/test_keywords.py
python3 bench/bench_parser.py --diff-only
```

`scripts/test-host.sh` stages `src/*.rt` as `.rs` (stripping
`#![dialect(Rust)]`), compiles with `rustc -O --edition=2021` (toolchain
`1.100.1`) to `build/rts-host`, and runs the compiler differential tests. It
checks behavior on the shared subset only and cannot verify Rattle acceptance,
memory safety, or any proof.
