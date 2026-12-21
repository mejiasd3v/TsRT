# TsRT

TsRT (TypeScript Rattle) is an experimental TypeScript compiler written in
[Rattle](https://github.com/anthropics/rattle). The initial target is a small
subset of TypeScript 7.1 scripts. The [differential tests](tests/README.md)
use Microsoft's TypeScript 7.1.2 compiler as an independent reference.

The verified release status covers project checking, the supported subset,
current regression counts, and the benchmark boundaries. [Release status](STATUS.md)

## Current scope

The compiler lives in [src/main.rt](src/main.rt), [src/emitter.rt](src/emitter.rt),
[src/checker.rt](src/checker.rt), [src/binder.rt](src/binder.rt),
[src/parser.rt](src/parser.rt) and [src/scanner.rt](src/scanner.rt), using
Rattle's Rust dialect with no TypeScript runtime dependency:

- `src/scanner.rt` is a bounded ASCII port of upstream `tsrs`'s plain scanner.
- `src/parser.rt` is a compact flat-arena recursive-descent / precedence-climbing
  port of core `tsrs_parser` built directly atop `src/scanner.rt`.
- `src/binder.rt` is a flat-arena port of core `tsrs_binder` built directly atop
  `src/parser.rt` with real per-scope open-addressing hash tables.
- `src/checker.rt` is a compact flat-array port of core `tsrs_checker` built
  directly atop `src/parser.rt` and `src/binder.rt`, reusing bound scopes and
  declaration identities with no re-binding or JS serialization.
- `src/emitter.rt` is a writer-based native JavaScript emitter and printer port
  of core `tsrs_printer`/`tsrs_transformers` built directly atop `src/parser.rt`
  (single pre-sized `String` buffer, type erasure, strict prologue, comment
  preservation, and LF normalization).
- `src/main.rt` runs `parser::parse`, `binder::bind`, `checker::check`, and
  `emitter::emit` (no duplicate semantic pass or separate `lex()`), and
  dispatches the `--emit`, `--emit-time`, `--check`, `--check-time`, `--bind`,
  `--bind-time`, `--parse`, and scanner CLI modes.

### Compiler mode (`build/rts FILE.ts`)

Run `build/rts path.ts` (or `build/rts-o3 path.ts`) on a trusted local fixture
(single-argument mode requires a `.ts` suffix). JavaScript goes to stdout.
Semantic errors go to stderr as `line:column TSnumber` (1-based, sorted and
deduplicated) and exit with status 2 after emission. Success returns 0. Syntax
errors, unsupported constructs, or invalid CLI return 1 with empty stdout and
non-empty stderr.

Compiler and emitter modes remove one leading UTF-8 byte order mark (BOM)
before parsing. Diagnostics count decoded UTF-16 code units and omit the BOM
from first-line columns. Scanner, parser, binder and checker dumps count its
three bytes in raw offsets. Invalid UTF-8 and repeated leading BOMs are rejected.

The original compiler milestone checked and emitted this subset.

- Single or multi-declarator `const`, `let`, and `var` declarations (initialized
  and uninitialized, with `TS1155`/`TS2454` checks). Annotations can use
  `number`, `boolean`, `string`, `symbol`, `void`, `any`, `never`, `unknown`,
  `null`, `undefined`, named types, object types, arrays, fixed tuples and unions.
  `(A | B)[]` is an array of union elements. `A | B[]` has an array as one
  union arm.
- Fixed tuples such as `[number, string]` and `[]` have position-specific
  element types and known lengths. An array literal can take its tuple type
  from an annotation, a call parameter or a return type. Tuples can nest and
  appear in arrays and generic arguments.
- Interfaces and inline object types with required or optional identifier
  properties (`value?: T`) and typed method signatures (`read(id: number): T`).
  Reading an optional member includes `undefined` in its type. A method can be
  optional or declare its own unconstrained type parameters. Interfaces can
  extend a single named base with type arguments, and non-generic interfaces
  can merge. Type aliases support forward references, recursive object and
  array types, and circular alias diagnostics (`TS2456`).
- Object literals (normal `x: expr` and shorthand `x`, optional trailing comma,
  duplicate `TS1117`, excess `TS2353`, missing `TS2741`/`TS2739`), array
  literals with inferred or contextual element types, property access `.prop`
  (`TS2339`), array and string `.length`, numeric/numeric-string element access
  `xs[i]` (`TS2538`/`TS7015`/`TS7053`), and selected built-in methods on
  primitive and boxed values.
- Named functions (including multi-statement bodies, locals, nested functions,
  empty bodies, bare or expression `return`, and trailing commas in parameters
  and calls), with inferred or annotated return types, including unions.
  Supports forward calls, direct self-calls returning `never`, and circular
  unannotated return chains (`TS7023`).
- Unconstrained type parameters on named functions, interfaces and type
  aliases. Type references and explicit call type arguments can nest, as in
  `identity<Box<Box<number>>>(input)`. Calls also infer type arguments from
  supported argument shapes and the expected return type.
- `if`/`else` with braced or single-statement branches, early returns, and
  lexical blocks with shadowing and `var` hoisting. Equality and inequality
  guards on `typeof`, `null`, `undefined` and literal discriminants can narrow
  identifiers and direct property reads.
- Numeric literals (decimal, fractional, exponent, `0x`/`0b`/`0o`, and `_`
  separators), printable ASCII strings (including standard, `\x`, `\u`, and
  `\u{...}` escapes; raw non-ASCII bytes inside strings are rejected),
  `true`/`false`/`null`/`undefined`, grouping, prefix `! - + ~ typeof` (with
  `TS1345` for `!` on `void`), binary `||`, `??`, `&&`, `|`, `^`, `&`, `==`,
  `!=`, `===`, `!==`, `<`, `<=`, `>`, `>=`, `<<`, `>>`, `>>>`, `+`, `-`, `*`,
  `/`, `%`, and `**`, calls to named functions and checked methods, and
  ES2026 `Error.isError(value)` calls
  (including parenthesized call targets such as `(f)(x)` and `(Error.isError)(x)`,
  with `TS2571` for parenthesized `unknown` callees and `TS18046` otherwise).
- Formatting and trivia: `"use strict";` prologue (preserving leading `#!`
  shebang before `"use strict";` and preserving existing `'use strict'` /
  `"use strict"` directives plus comments before them), type erasure preserving
  comments before `:` and after type end, erasure of type parameter and argument
  lists, and leading/trailing/inline/detached comments with multi-line block
  comment re-indentation and LF normalization,
  single- vs multi-line function and block formatting (keeping single-line
  bodies containing comment-like strings such as `"//"` or `"/*"` on one line,
  dropping same-line opening-brace trailing comments on function bodies while
  keeping them on standalone blocks), `+ +` / `- -` separation to avoid
  accidental `++`/`--`, and exact `Error /* c1 */. /* c2 */isError(...)` dot
  spacing.

Selected binder diagnostics are emitted directly as semantic errors (exit
status 2 after JavaScript emission, matching `tsc 7.1.2`):

- Simple duplicate `let`/`const` declarations and `let` followed by `var`
  (`TS2451`, first declaration's type wins for downstream checks).
- `var` followed by `let` and duplicate function parameters (`TS2300`, first
  parameter's type wins in the body; positional call checking and `TS7006`
  still apply; repeated `(line, column, code)` diagnostics are deduplicated).

The original compiler milestone rejected strict-mode `eval`/`arguments` names,
merged `var` declarations, duplicate function implementations, and
function/variable conflicts. It also rejected keyword and library types outside
its subset, including `bigint`, `object`, and `Date`, and legacy octal or
leading-zero decimal literals. [Verified release status](STATUS.md)

This example checks a possibly absent value and formats the remaining string
and number cases.

```ts
interface Box<T> { value?: T; }

function pack<T>(value: T): Box<T> {
    return { value };
}

function describe(box: Box<string | number>): string {
    if (box.value === undefined) return "empty";
    if (typeof box.value === "string") return box.value;
    return "count " + box.value;
}

const label = describe(pack<number>(3));
```

Changing the call to `pack<number>("three")` reports `TS2345` at the argument.

The inherited `find` method in this example returns `[Entry<string>, boolean]`.
The function reads the label and status from their respective tuple positions.

```ts
interface Entry<T> { value: T; }
interface Store<T> {
    find(id: number): [T, boolean];
}
interface EntryStore<T> extends Store<Entry<T>> {}

function readLabel(store: EntryStore<string>, id: number): [string, boolean] {
    const row = store.find(id);
    return [row[0].value, row[1]];
}
```

Calling `find("id")` reports `TS2345` at the argument. Replacing `row[1]` with
`row[2]` reports `TS2493` for the index and `TS2322` for the tuple result.

Malformed numeric exponents/radix literals (`1e`, `1e+`, `0x`, `0b`, `0o`) and
invalid `\x`/`\u`/`\u{...}` string escapes are flagged by the scanner and
stop parsing with exit status 1 and empty stdout. Only use trusted test files.

### Emitter CLI (`build/rts --emit FILE.ts REPEATS` / `--emit-time`)

The binary exposes emitter modes using `src/emitter.rt` after `parser::parse`,
`binder::bind`, and `checker::check` (matching the upstream driver contract):

```sh
build/rts FILE.ts                      # one-shot compile, print exact JS bytes to stdout
build/rts --emit FILE.ts 0             # same output and exit codes as single-argument mode
build/rts --emit FILE.ts REPEATS       # REPEATS >= 1: read once, run REPEATS fresh
                                       # parse + bind + check + emit + checksum + teardown
                                       # iterations (no timer calls), print:
                                       # "<total_js_bytes> <wrapping_u64_checksum>"
build/rts --emit-time FILE.ts REPEATS  # REPEATS >= 1 only; same stdout as --emit, times only
                                       # emitter::emit per iteration with std::time::Instant
                                       # (CLOCK_MONOTONIC) and prints "emit_ns <total>" on
                                       # stderr on success only
```

Positive `REPEATS` seeds `checksum = 0u64` once and accumulates
`checksum = checksum.wrapping_mul(31).wrapping_add(byte as u64)` for every
unsigned byte in exact output order continuously across iterations. On semantic
or binder errors, one-shot and `--emit ... 0` emit JS on stdout plus sorted
deduplicated `line:column TS<code>\n` on stderr and exit `2`; for `REPEATS >= 1`,
both `--emit` and `--emit-time` stop and exit `2` with empty stdout, the same
diagnostics on stderr, and no `emit_ns`. On syntax errors, unsupported
constructs, or invalid CLI (including `--emit-time` with `REPEATS = 0`), all
emitter modes exit `1` with empty stdout and non-empty stderr (no `emit_ns`).

Use `./bench/build-tsrs-emitter.sh --fetch` on a fresh checkout to prefetch
locked dependencies and build the upstream reference driver (`build/tsrs-emit`;
plain `./bench/build-tsrs-emitter.sh` runs offline thereafter). See
[bench/EMITTER.md](bench/EMITTER.md) for the emitter differential harness,
corpus, and measurements, [bench/STRUCTURAL.md](bench/STRUCTURAL.md) for the
structural suite, and [tests/README.md](tests/README.md) for the sparse
upstream TypeScript 7.1.2 comparison (`tests/conformance.py`). No performance
conclusions are reported here.

### Pinned TypeScript 7.1.2 conformance snapshots

These are **bounded, reproducible strict ES2026 comparisons on pinned upstream
`microsoft/TypeScript` `v7.1.2` (`715a8bf8d11b6ffac48be74167ea8caefa09e7a7`)
sources** using `tests/differential.py` flags (no JS execution), **not**
upstream baseline pass rates or overall TypeScript compatibility percentages.

#### Historical comparison (`215764f` and `e911fe8`)

Measured with a private native Rattle stage5 `-O3` build of `e911fe8`
(`build/coverage/emitter/integrated/rts-o3`, `sha256=cd21c240f628...`, pinned
to CPUs 1–2; all prior `215764f` reports preserved):

| Suite | Scanned / Excluded / Eligible | Directive class | `215764f` (`pass` / `unsupported` / diffs) | `e911fe8` (`pass` / `unsupported` / diffs) |
| --- | --- | --- | --- | --- |
| `default` | 277 / 161 / 116 | `zero_directives` | 1 / 0 / 0 | 1 / 0 / 0 |
| `default` | 277 / 161 / 116 | `target_only_retargeted` | 9 / 106 / 0 | 12 / 103 / 0 |
| `structural` | 68 / 23 / 45 | `zero_directives` | 0 / 0 / 0 | 0 / 0 / 0 |
| `structural` | 68 / 23 / 45 | `target_only_retargeted` | 0 / 45 / 0 | 3 / 42 / 0 |

Excluded counts are unchanged (`default`: `incompatible_module_syntax`=79,
`incompatible_strict_false`=48, `incompatible_emit_or_checker_opt`=15,
`incompatible_other_directive`=12, `incompatible_multifile`=5,
`incompatible_ref_or_require`=1, `non_ts_tsx`=1; `structural`:
`incompatible_emit_or_checker_opt`=7, `incompatible_strict_false`=7,
`incompatible_module_syntax`=5, `incompatible_other_directive`=4). Nearly all
eligible files carry single-value `@target:` headers retargeted to strict
ES2026 (`target_only_retargeted`), kept separate from `zero_directives`.

- **Newly passing in `default` (+3, 0 regressions, 0 diffs)**:
  `scanner/ecmascript5/scannerAdditiveExpression1.ts`,
  `types/primitives/null/directReferenceToNull.ts`, and
  `types/primitives/undefined/directReferenceToUndefined.ts`.
- **Newly passing in `structural` (+3, 0 regressions, 0 diffs)**:
  `types/objectTypeLiteral/objectTypeLiteralSyntax.ts`,
  `interfaces/interfaceDeclarations/interfaceThatHidesBaseProperty.ts`, and
  `interfaces/interfaceDeclarations/interfaceThatHidesBaseProperty2.ts`
  (`TS2430`).
- **Diagnostics fix at `e911fe8`**: shorthand object properties `{ x }` now
  distinguish type-only names (`TS2693`) from missing names (`TS18004`), and
  same-function early reads of block-scoped `let`/`const` emit
  `TS2448`/`TS2454` (ordinary reads and shorthand) without false positives
  across function boundaries.
- **Gaps in the `e911fe8` snapshot**: direct self-initializer TDZ
  (`const a = a;`, `const a = { a };`, `let a = a;` where `pos > sym.name_start`
  does not emit `TS7022`/`TS2448`); heterogeneous array literals (no unions);
  multi-base/generic/qualified `interface extends`; call, construct, index, and
  method signatures; optional properties; classes, modules, namespaces,
  assignments, control flow, spread, destructuring, `undefined`/`null` type
  annotations in compiler mode, non-ASCII input outside comments, and syntax
  error recovery (`TS1005`/`TS1070`/`TS1212`/`TS2427`/`TS2457`).

#### Milestone comparison (`e911fe8` and `23873c4`)

An exact match requires the same exit status, JavaScript bytes, and diagnostic
codes and locations as pinned tsc 7.1.2. The two compiler snapshots used
the same selected files, exclusions and strict ES2026 flags in each suite.
Every exact match at `e911fe8` remained exact at `23873c4`.

| Suite | Eligible files | Exact at `e911fe8` | Exact at `23873c4` |
| --- | ---: | ---: | ---: |
| Default | 116 | 13 | 16 |
| Structural | 45 | 3 | 3 |
| Combined | 14 | 0 | 2 |

#### Members comparison (`5f99748` and `e8a1917`)

Both revisions used the same pinned inputs, exclusions and strict ES2026
flags. The default sample includes one eligible file without a directive.
All other eligible files have a target-only directive, and the harness
compiles them with the effective ES2026 target.

| Suite | Eligible files | Exact at `5f99748` | Exact at `e8a1917` | Unsupported at `e8a1917` |
| --- | ---: | ---: | ---: | ---: |
| Default | 116 | 16 | 26 | 90 |
| Structural | 45 | 3 | 3 | 42 |
| Combined | 14 | 2 | 4 | 10 |
| Members | 12 | 0 | 1 | 11 |

Every baseline exact match held. Each other eligible file produced a
controlled unsupported result, with zero mismatches among accepted compiles.
Remaining blockers in these samples include numeric-named members, ambient
declarations, multiple interface bases, standalone call signatures and indexed
access types.

Run either sample with a local native build of the revision under test.

```sh
python3 tests/conformance.py --suite combined --fetch --compiler build/rts-o3
python3 tests/conformance.py --suite members --fetch --compiler build/rts-o3
```

### Checker CLI (`build/rts --check FILE.ts REPEATS` / `--check-time`)

The binary exposes checker modes using `src/checker.rt` atop `src/binder.rt`,
`src/parser.rt`, and `src/scanner.rt` (with no JavaScript serialization):

```sh
build/rts --check FILE.ts 0              # dump one line per named declaration in AST preorder:
                                         # "<declaration_kind> <name_pos> <name_end> <type_tag>"
build/rts --check FILE.ts REPEATS        # read once, fresh parse + bind + check + verify/checksum
                                         # REPEATS times in-process (no timer calls), print:
                                         # "<total_rows> <wrapping_u64_checksum>"
build/rts --check-time FILE.ts REPEATS   # REPEATS >= 1 only; same stdout as --check, times only
                                         # fresh checker setup + full-source check/diagnostic
                                         # check per iteration with std::time::Instant
                                         # (CLOCK_MONOTONIC) and prints "check_ns <total>" on
                                         # stderr on success only
```

Rows cover named `FunctionDeclaration` (`263`), `Parameter` (`170`), and
`VariableDeclaration` (`261`) nodes in AST preorder using raw numeric TSRS
`Kind`, full-start UTF-8 byte offsets (including leading trivia), and exclusive
byte ends (same as `--bind`). `type_tag` comes from the checked symbol type of
variables and parameters and the signature return type of functions, normalized
to primitive and structural families for observation only: `1=number`,
`2=string`, `3=boolean`, `4=void`, `5=any`, `6=undefined`, `7=never`,
`8=unknown`, `9=null`, `10=object`, `11=array`, `12=union`,
`13=type parameter`, `14=tuple`, `15=callable`, `16=symbol`. A function
returning a fixed tuple and a variable storing that tuple both report tag
`14`. A variable storing a checked method reports tag `15`. Boxed library
types and instantiated interface objects report tag `10`. Method-signature
parameters are type-only and do not produce declaration rows. Every dumped
and timed row verifies owner-scope lookup and tag bounds (`1..=16`). An
unsupported projection exits with status 1.
Positive `REPEATS` seeds `checksum = 0u64` once.
It accumulates `checksum = checksum.wrapping_mul(31).wrapping_add(value)`
across all 4 fields in row order across all iterations. Each iteration drops
its AST, `BoundProgram`, and `CheckedProgram`.

In `--check-time`, IO, parsing, binding, row/checksum verification, and
teardown run outside the clock on every iteration, with no cross-iteration
cache reuse; elapsed nanoseconds are accumulated with checked `u64` arithmetic.
On semantic or binder errors (`TS1100`, `TS2300`, `TS2451`, `TS2393`, `TS2403`,
`TS1155`, `TS2454`, `TS7006`, `TS7023`, etc.), both `--check` and `--check-time`
exit with status 2, empty stdout, and sorted/deduplicated
`TS<code> <line> <column>` (1-based) lines on stderr (no `check_ns`). On syntax
errors, unsupported constructs, or invalid CLI (including `--check-time` with
`REPEATS = 0`), they exit with status 1, empty stdout, and non-empty stderr (no
`check_ns`).

Use `./bench/build-tsrs-checker.sh` to build the upstream reference driver
(`build/tsrs-check`), and see [bench/CHECKER.md](bench/CHECKER.md) for the
checker differential harness, corpus, and benchmark documentation (results are
maintained there independently). No performance conclusions are reported here.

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

[src/scanner.rt](src/scanner.rt), [src/parser.rt](src/parser.rt),
[src/binder.rt](src/binder.rt), [src/checker.rt](src/checker.rt), and
[src/emitter.rt](src/emitter.rt) are adapted from
[oxc-project/tsrs](https://github.com/oxc-project/tsrs) at commit
[`9551cbe0ec390411cd563b46068ea008ab336dfb`](https://github.com/oxc-project/tsrs/tree/9551cbe0ec390411cd563b46068ea008ab336dfb)
(`crates/tsrs_scanner/src/scanner.rs`,
`crates/tsrs_parser/src/parser_{1,2,3}.rs`,
`crates/tsrs_binder/src/binder.rs`,
`crates/tsrs_checker/src/{checker_02.rs,checker_03.rs,checker_04.rs,checker_06.rs,checker_10.rs}`,
`crates/tsrs_printer/src/{textwriter.rs,printer_1.rs,printer_2.rs,printer_3.rs}`,
`crates/tsrs_transformers/src/tstransforms/typeeraser.rs`,
`crates/tsrs_transformers/src/estransforms/usestrict.rs`,
`crates/tsrs_diagnostics/src/generated.rs`, and
`crates/tsrs_ast/src/{kind.rs,precedence.rs,generated.rs,symbolflags.rs}`,
Apache-2.0). Upstream license and notices are kept in
[third_party/tsrs/LICENSE](third_party/tsrs/LICENSE) and
[third_party/tsrs/NOTICE](third_party/tsrs/NOTICE).

### Checker scope and limitations

These notes describe the original script scope. [Verified release status](STATUS.md)

Ported core script checker (`src/checker.rt`):

- Flat-array symbol/type state (`node_scope`, `sym_types`, `sym_fn_id`,
  `sym_flags_ext`, `functions`, `params`, reusable `args_buf`, `resolving_fns`)
  built directly over `BoundProgram`, with reusable scratch space and no
  line/column scanning on valid programs.
- Primitive declarations and inference across the ten observable primitive
  families (`number`, `string`, `boolean`, `void`, `any`, `undefined`, `never`,
  `unknown`, `null`, `symbol`), function signatures with typed/untyped (`TS7006`)
  parameters, lazy memoized return inference (including forward calls to
  unannotated functions and forward variable references), call arity (`TS2554`)
  and first-failing-argument assignability (`TS2345`) with nested argument
  checking, assignability (`TS2322`), unary (`!`, `-`, `+`, and `~` in
  `--check`) and binary operator checks (including `TS18046`/`TS18050`/`TS2447`
  and `TS2367` for supported disjoint comparisons).
- Direct (optionally parenthesized) self-calls in unannotated `return`
  statements infer `never` while still checking call arguments; indirect/mutual
  unannotated return cycles mark every participating frame on `resolving_fns`
  with `TS7023` and resolve to `any` (explicit return annotations break cycles).
- Structural types use flat records for objects, arrays, unions, tuples and
  callables. Optional members may be absent, so a required member needs a
  required counterpart even when the read types match. Inheritance checks
  the specialized base, including circularity, base shape and incompatible
  overrides (`TS2310`/`TS2312`/`TS2430`).
- A known tuple index selects one element type. A dynamic numeric index
  produces the union of possible element types. The checker diagnoses
  out-of-range literal indices (`TS2493`) and mismatched element types or
  tuple lengths (`TS2322`).
- Method calls check the signature's parameters and result, including types
  substituted through an inherited base. Generic method calls support
  explicit and inferred type arguments. An optional method can be called
  after a supported guard excludes `undefined`.
- Built-in types include `Object`, `Number`, `String`, `Boolean` and
  `PropertyKey` (`string | number | symbol`). The member model covers number
  formatting (`toFixed`, `toExponential`, `toPrecision`, `toString`), string
  access (`charAt`, `charCodeAt`, `codePointAt`, `at`), `valueOf`, and
  inherited `Object` members including `toString`, `hasOwnProperty`,
  `propertyIsEnumerable` and `isPrototypeOf`.
- Primitive and boxed member lookups share signatures. Inherited `Object`
  members participate in reads and structural assignability. Global
  interface declarations can augment the modeled boxed interfaces, including
  method overloads. Resolution respects declaration order and prioritizes
  literal overloads. Local interface declarations keep their lexical scope.
- Assigning from a union checks every source arm. Assigning to a union allows
  a compatible target arm. A heterogeneous literal can fit `(A | B)[]`.
  An array literal assigned to `A[] | B[]` must fit one complete arm.
- Branch checks track a symbol or its direct property, narrow each branch
  independently and merge facts from reachable branches. An early return
  removes that branch from the merge. `typeof` has the union of JavaScript's
  eight result strings and an unrelated comparison can report `TS2367`.
- Generic function bodies are checked with their own type parameters.
  Calls substitute explicit or inferred arguments through parameters and the
  return type. Inference handles direct parameters, fields, array elements
  and union arms. An expected return type can supply a missing candidate.
  Remaining unresolved parameters default to `unknown`.

Limitations relative to TSRS:

- The checker models selected built-ins internally, including the
  `Error.isError` hook. Full `lib.*.d.ts` loading and broader library APIs
  fall outside the subset.
- Literal types cover unescaped ASCII strings, booleans and nonnegative
  decimal integers up to `9007199254740991`. General compound-condition or
  alias-based narrowing and logical expressions that require combining
  different result types fall outside the subset.
- Generic constraints, defaults and merged generic interfaces fall outside
  the checked subset. Method overloads are limited to global augmentations of
  the modeled boxed interfaces. Unions of different overload sets are
  unsupported. Structural nesting and generic specialization have a depth
  limit of 64. Interface heritage also excludes multiple or qualified bases
  and array bases.
- Raw checker mode reports declaration diagnostics such as merged `var`
  (`TS2403`), duplicate function implementations (`TS2393`) and strict-mode
  names (`TS1100`). Its strict-name check omits library collision diagnostics
  (`TS2451`/`TS2300`). Compiler mode rejects those cases as unsupported.

### Binder scope and limitations

These notes describe the original script scope. [Verified release status](STATUS.md)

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
  `Function`, `Interface`, `TypeAlias`). Same-name value and type declarations
  merge in the same scope table (pass-1 functions; pass-2 variables, blocks,
  interfaces, and type aliases), preserving `--bind` 9-field rows with no
  type-only runtime rows.
- Binds type parameters in the function scope or in a private type scope for a
  generic interface or alias. Both `if` branches use ordinary statement
  traversal, and braced branches have block scopes.
- Reports bind diagnostics with non-trivia byte spans and upstream ordering:
  `TS1100` (`eval`/`arguments` declaration names), `TS2451` (conflicts with an
  existing `BlockScopedVariable`), and `TS2300` (other duplicate conflicts).
  Conflicting declarations receive a fresh symbol not inserted into the scope
  table.

Limitations relative to TSRS:

- No control-flow graph (CFG) construction, no modules/exports, classes,
  enums, namespaces, destructuring binding patterns, JSDoc, or error
  recovery. Expression, return, and empty statements are skipped during binding
  because the parser subset cannot place declarations or bind diagnostics inside
  them.
- TSRS performs substantially more work per bind (CFG nodes, parent pointers,
  full AST/symbol metadata, module/export/member tables, and expression-subtree
  checks), so binder comparisons cover only the matched script subset.
- Compiler mode remains narrower than the binder for conflicts:
  `eval`/`arguments` (`TS1100`), merged `var` and `function` redeclarations,
  and `function`/variable conflicts are rejected as `unsupported` rather than
  compiled. Simple `let`/`const`/`var` conflicts (`TS2451`/`TS2300`) and
  duplicate parameters (`TS2300`) are emitted as semantic errors (exit status 2)
  after JS output.

### Parser scope and limitations

These notes describe the original script scope. [Verified release status](STATUS.md)

Ported core grammar (`src/parser.rt`):

- Statements and declarations: `SourceFile`, `VariableStatement`,
  `VariableDeclarationList` (`var`, `let`, `const`), `VariableDeclaration`
  (comma-delimited declarators, optional type, optional initializer),
  `FunctionDeclaration` (optional type parameters and return type, formal
  `Parameter` list with optional types and trailing commas), `Block`,
  `IfStatement` (including `else if`), `ReturnStatement`,
  `ExpressionStatement`, and `EmptyStatement`.
- Types: keyword types (`any`, `unknown`, `string`, `number`, `bigint`,
  `symbol`, `boolean`, `undefined`, `never`, `object`, `void`), literal types
  including `null`, unions, parenthesized types, postfix arrays, fixed tuples
  with optional trailing commas, and named type references with type arguments.
  Interfaces and inline object types accept named method signatures with typed
  parameters and an explicit result type. A signature can have `?` and its own
  type parameters. Interfaces and type aliases use contextual `interface`/`type`
  lookahead and can declare type parameters. An interface can take one
  unqualified base with nested type arguments.
- Expressions: parenthesized grouping, prefix unary (`+`, `-`, `!`, `~` and
  `typeof`),
  precedence-climbing binary operators (`||`, `??`, `&&`, `|`, `^`, `&`, `==`,
  `!=`, `===`, `!==`, `<`, `>`, `<=`, `>=`, `<<`, `>>`, `>>>`, `+`, `-`, `*`,
  `/`, `%`, right-associative `**`) with parser-driven
  `re_scan_greater_than_token()`, chained property access (allowing keyword
  names), element access (`expr[index]`), nested calls with optional explicit
  type arguments and trailing commas in the value argument list,
  object literals (normal and shorthand, trailing commas), array literals
  (trailing commas), identifiers (including contextual keywords),
  numeric/string literals, and `true`/`false`/`null`.
- Trivia/ASI: comments, whitespace, line breaks, semicolons, and ASI matching
  TSRS `can_parse_semicolon()`. Rejects unparenthesized prefix unary on the left
  of `**`, unterminated strings, incomplete exponent/radix literals (`1e`,
  `1e+`, `0x`, `0b`, `0o`), invalid `\x`/`\u`/`\u{...}` string escapes,
  `++`/`--`, and syntax outside the subset with no error-recovery swallowing.

Limitations relative to TSRS:

- Unsupported syntax includes loops, assignments, ternaries, classes, modules,
  ambient declarations, optional/rest/default parameters, readonly members,
  index signatures, standalone call and construct signatures, and object
  literal methods.
  Labeled, optional and rest tuple elements and readonly tuples fall outside
  the grammar, along with spread, elisions, computed keys, intersections,
  conditional, mapped and function types, type assertions and predicates,
  standalone generic instantiation expressions, templates, JSX and regular
  expressions.
- TsRT stores a compact 24-byte arena `Node` (`kind`, `flags`, `pos`, `end`,
  `first_child`, `next_sibling`, `data`) with no synthetic list nodes.
  Parser benchmarks compare matched AST fields (`kind`, `pos`, `end`, `depth`)
  rather than full TSRS AST payloads or metadata.

### Scanner scope and limits

These notes describe the original script scope. [Verified release status](STATUS.md)

Ported scope (plain `scan`, `skip_trivia = true`, `Standard` variant):

- All 167 `Kind` numeric discriminants (`0..=166`), exact byte spans, and all
  85 keywords via the upstream perfect hash (`0x9E68_67BF`) with literal lookup
  tables.
- ASCII identifiers (`[A-Za-z_$][A-Za-z0-9_$]*`), private identifiers (`#...`),
  ASCII whitespace, line breaks (`\r`, `\n`, UTF-8 U+2028/U+2029), a single
  UTF-8 BOM at byte 0, a leading `#!` shebang at byte 0, and `//` / `/* ... */`
  comments (raw UTF-8 bytes allowed inside comments).
- `'` and `"` string literals with upstream-matching ASCII escape span
  advancement and flags; decimal, fractional, exponent, `0x`/`0b`/`0o`,
  `_`-separator, leading-zero, and BigInt (`n`) numeric spans; all
  `Standard`-variant punctuators/operators; `re_scan_greater_than_token()`
  (called only by the parser, not scanner bench mode); lazy line/column helper.

The scanner rejects other non-ASCII input outside comments, including raw
Unicode in string literals. It also rejects template literals (`` ` ``), Unicode
identifier escapes (`\`), unterminated block comments, lone `#`, `#!` after
byte 0, invalid/control ASCII bytes and sources larger than `u32::MAX` bytes.
It omits cooked values, JSX/JSDoc/regex rescanning, conflict markers,
`@ts-*` directives, `mark`/`rewind`, remaining `re_scan_*` / `skip_trivia_ex`
helpers, and SIMD scanning.

## Build and tests

All Rattle builds currently pass `--unproved`, so no proof covers the resulting
binaries. Use x86-64 Linux with AVX2, Git 2.49+, Bash, GNU tools, gcc, rustup,
and a space-free checkout path.

### Stage 0 build and `-O3` build

`scripts/build.sh` fetches the pinned Rattle revision, builds AnTT with the
upstream nightly and musl target, and runs the stage 0 compiler to produce
`build/rts`. Allow substantial time and disk space (cached under `.tools/`).
Once an `-O3`-capable Rattle compiler is available under `.tools/rattle` (for
example `stage5` / `stage5-installed`), `scripts/build-o3.sh` builds
`build/rts-o3` with `--unproved -O3 --whole-program --no-fallback`:

```sh
./scripts/build.sh
THREADS=2 ./scripts/build-o3.sh
./build/rts-o3 tests/fixtures/functions.ts
./build/rts-o3 --emit tests/fixtures/functions.ts 0
./build/rts-o3 --emit tests/fixtures/functions.ts 1
./build/rts-o3 --emit-time tests/fixtures/functions.ts 1
./build/rts-o3 bench/emitter-corpus/valid/printer_edge_cases.ts
./build/rts-o3 bench/emitter-corpus/valid/nested_scopes_and_shadowing.ts
./build/rts-o3 bench/emitter-corpus/errors/deleted_comment_redecl.errors.ts
./build/rts-o3 --check tests/fixtures/functions.ts 0
./build/rts-o3 --check-time tests/fixtures/functions.ts 1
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
python3 tests/test_literals.py
python3 bench/bench_parser.py --diff-only
python3 bench/bench_binder.py --diff-only --verify-tsc --bind-time
python3 bench/bench_checker.py --diff-only --verify-tsc --check-time
python3 bench/bench_checker.py --diff-only --suite structural --verify-tsc --check-time --tsrs build/tsrs-check --rattle build/rts-o3 --host build/rts-host
python3 bench/bench_checker.py --diff-only --suite members --verify-tsc
python3 bench/bench_emitter.py --diff-only --emit-time
python3 bench/bench_emitter.py --diff-only --suite structural --rattle build/rts-o3 --host build/rts-host
python3 bench/bench_emitter.py --diff-only --suite members
python3 tests/conformance.py --suite structural --compiler build/rts-o3
```

The `members` suite checks fixed tuples, method calls, generic bases and
workloads that combine them. The commands use the TSRS and TsRT builds
described above.

`scripts/test-host.sh` stages `src/*.rt` as `.rs` (stripping
`#![dialect(Rust)]`), compiles with `rustc -O --edition=2021` (toolchain
`1.100.1`) to `build/rts-host`, and runs the compiler differential tests. It
checks behavior on the shared subset only and cannot verify Rattle acceptance,
memory safety, or any proof.
