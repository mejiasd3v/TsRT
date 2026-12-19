# TsRT

TsRT (TypeScript Rattle) is an experimental TypeScript compiler written in
[Rattle](https://github.com/anthropics/rattle). The initial target is a small
subset of TypeScript 7.1 scripts. The [differential tests](tests/README.md)
use Microsoft's TypeScript 7.1.2 compiler as an independent reference.

## Current scope

The compiler lives in [src/main.rt](src/main.rt) and [src/scanner.rt](src/scanner.rt)
and uses Rattle's Rust dialect. `src/scanner.rt` is a bounded ASCII port of
upstream `tsrs`'s plain scanner; `src/main.rt` collects function signatures,
parses expressions by precedence, checks types and prints JavaScript during the
second pass. There is no TypeScript runtime dependency in the compiler.

### Compiler mode (`build/rts FILE.ts`)

Run `build/rts path.ts` on a trusted local fixture (the single-argument mode
requires a `.ts` suffix). JavaScript goes to stdout. Semantic errors go to
stderr as `line:column TSnumber` and exit with status 2 after emission. Success
returns 0. Unsupported syntax or a CLI error returns 1 without JavaScript.

Supported compiler grammar:

- Initialized `const`, `let` and `var` with optional `number`, `boolean` or
  `string` types.
- Named functions with a single return, primitive parameters, inferred or
  annotated results, nested calls and primitive expressions.
- Simple decimal numbers (no leading zero, no leading/trailing dot, no
  separators, exponents, radix prefixes or `n` suffix), unescaped printable
  ASCII strings, booleans, grouping, arithmetic (`+ - * / %`), comparisons
  (`< <= > >= == != === !==`), and concatenation.
- ES2026 `Error.isError(value)` calls, including arity and boolean result checks.
- Line comments (`//`), block comments (`/* ... */`) and a leading `#!` shebang,
  which are skipped as trivia because `Compiler::lex()` uses `Scanner::scan()`.
  `Compiler::lex()` also calls `Scanner::re_scan_greater_than_token()` so `>=`
  compiles while shift operators remain outside the grammar.

**Tokenization is broader than compilation.** `src/scanner.rt` scans the full
ASCII `Standard`-variant token set described below, including tokens outside the
compiler grammar (such as `[ ]`, `& | ^ ~ ?`, `=>`, `+=`, `++`, `--`,
`#private`, numeric separators/exponents/radix prefixes/BigInts, and string
escapes). Compiler mode still explicitly rejects those constructs (plus
unterminated strings, control characters in strings, and leading zeros) as
`unsupported` with exit status 1 and no JavaScript.

This remains a small script grammar. Modules, objects, arrays, generics, unions,
assignments and control flow are outside it. Forward calls need an annotated
return type. TsRT lacks full scope and literal-type analysis, a standard
library, syntax error recovery and a general formatter. Only use trusted test
files.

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

See [bench/README.md](bench/README.md) for the TSRS reference driver, corpus,
differential runner and measurement methodology. No performance conclusions are
reported here.

## TSRS scanner port and attribution

[src/scanner.rt](src/scanner.rt) is adapted from
[oxc-project/tsrs](https://github.com/oxc-project/tsrs) at commit
[`9551cbe0ec390411cd563b46068ea008ab336dfb`](https://github.com/oxc-project/tsrs/tree/9551cbe0ec390411cd563b46068ea008ab336dfb)
(`crates/tsrs_scanner/src/scanner.rs` and `crates/tsrs_ast/src/kind.rs`,
Apache-2.0). Upstream license and notices are kept in
[third_party/tsrs/LICENSE](third_party/tsrs/LICENSE) and
[third_party/tsrs/NOTICE](third_party/tsrs/NOTICE).

Ported scope (plain `scan`, `skip_trivia = true`, `Standard` variant):

- All 167 `Kind` numeric discriminants (`0..=166`) and exact byte spans.
- All 85 keywords via the upstream perfect hash (`0x9E68_67BF`) with literal
  lookup tables.
- ASCII identifiers (`[A-Za-z_$][A-Za-z0-9_$]*`) and private identifiers
  (`#...`).
- ASCII whitespace (` `, `\t`, `0x0B`, `0x0C`), line breaks (`\r`, `\n`, UTF-8
  U+2028/U+2029), leading `#!` shebang at byte 0, and `//` / `/* ... */`
  comments (raw UTF-8 bytes allowed inside comments).
- `'` and `"` string literals with upstream-matching ASCII escape span
  advancement and `FLAG_UNTERMINATED` / `FLAG_CONTAINS_ESCAPE` /
  `FLAG_CONTAINS_CONTROL_IN_STRING`.
- Decimal, fractional, exponent, `0x`/`0b`/`0o`, `_`-separator, leading-zero
  and BigInt (`n`) numeric spans matching upstream plain `scan` boundaries.
- All `Standard`-variant punctuators and operators (with `>` single in `scan()`,
  `?.` rejected before a digit, and `</` split as `<` and `/`).
- `re_scan_greater_than_token()` (called only by `Compiler::lex()`), lazy
  line/column computation outside the hot scan loop, and explicit `ScanError`
  reporting.

Omissions and explicit limits:

- Returns `ScanError` (`unsupported`) for non-ASCII bytes outside comments
  (identifiers, private identifiers, strings, string escapes, non-ASCII
  whitespace other than U+2028/U+2029), template literals (`` ` ``), Unicode
  identifier escapes (`\`), unterminated `/* ... */` comments, lone `#`, `#!`
  after byte 0, invalid/control ASCII bytes, and sources larger than `u32::MAX`
  bytes.
- Omits cooked token values, canonical numeric/hex strings, full TSRS
  diagnostics and error recovery, JSX scanning, JSDoc token/tag scanning, regex
  rescanning, conflict markers, `@ts-*` comment directives, `mark`/`rewind`/saved
  state, remaining `re_scan_*` / `skip_trivia_ex` / line-map helpers, and
  `as_chunks`/`memchr` SIMD scanning.

## Native build and tests

Use x86-64 Linux with AVX2, Git 2.49 or later, Bash, GNU tools, gcc, rustup
and at least 32 GiB of RAM. Keep the checkout path free of spaces. The script
fetches the pinned Rattle revision, builds AnTT with the upstream Rust nightly
and musl target, hashes all `src/*.rt` files for the stage 0 work key, and runs
the upstream [stage 0 compiler](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/reference/stage0).
Allow substantial time and disk space. It caches work under `.tools/`.

```sh
./scripts/build.sh
./build/rts tests/fixtures/functions.ts
(cd tests && nub ci)
python3 tests/differential.py
```

This early build uses `--unproved`. Stage 0 does not check all language rules
or prove the program safe. A successful test run covers only these fixtures.
The full self-hosting bootstrap is separate and is not required by the script.

### Verified behavior at the first milestone

On x86-64 Linux, the stage 0 executable from commit `5448162` (before the TSRS
scanner port) matched TypeScript 7.1.2 on all 13 fixtures for emitted JavaScript
bytes, diagnostic codes and positions, and exit status, and rejected three
unsupported inputs without emitting partial JavaScript. The build used
`JOBS=10`. The reference front end skipped 146 items in upstream library crates
and none in TsRT, and the backend reported zero uncompiled functions.

## Fast host check

`scripts/test-host.sh` stages every `src/*.rt` file as `.rs` (removing
`#![dialect(Rust)]`), compiles with `rustc -O --edition=2021` using toolchain
`1.100.1`, writes `build/rts-host`, and runs the compiler differential tests.
This checks behavior on the shared language subset only; it cannot verify
Rattle acceptance, memory safety or any proof.

```sh
rustup toolchain install 1.100.1
(cd tests && nub ci)
./scripts/test-host.sh
```
