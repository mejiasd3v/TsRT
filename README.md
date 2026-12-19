# TsRT

TsRT (TypeScript Rattle) is an experimental TypeScript compiler written in
[Rattle](https://github.com/anthropics/rattle). The initial target is a small
subset of TypeScript 7.1 scripts. The [differential tests](tests/README.md)
use Microsoft's TypeScript 7.1.2 compiler as an independent reference.

## First milestone

The compiler in [src/main.rt](src/main.rt) uses Rattle's Rust dialect. It scans
ASCII tokens, collects function signatures, then parses expressions by
precedence. It checks types and prints JavaScript during that second pass.
There is no TypeScript dependency in the compiler.

Run `build/rts path.ts` on a trusted local fixture. JavaScript goes to stdout.
Semantic errors go to stderr as `line:column TSnumber` and exit with status 2
after emission. Success returns 0. Unsupported syntax or a CLI error returns 1
without JavaScript.

- Initialized `const`, `let` and `var` with optional number, boolean or string types.
- Named functions with a single return, primitive parameters, inferred or
  annotated results, nested calls and primitive expressions.
- Simple decimal numbers, unescaped ASCII strings, booleans, grouping,
  arithmetic, comparisons and concatenation.
- ES2026 `Error.isError(value)` calls, including arity and boolean result checks.

This is a small script grammar. Modules, comments, objects, arrays, generics,
unions, assignments and control flow are outside it. Forward calls need an
annotated return type. TsRT lacks full scope and literal-type analysis, a standard
library, syntax error recovery and a general formatter. Unsupported input may be rejected
or diagnosed differently from TypeScript. Only use trusted test files.

### Native build and tests

Use x86-64 Linux with AVX2, Git 2.49 or later, Bash, GNU tools, gcc, rustup
and at least 32 GiB of RAM. Keep the checkout path free of spaces. The script
fetches the pinned Rattle revision, builds AnTT with the upstream Rust nightly
and musl target, then runs the upstream [stage 0 compiler](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/reference/stage0).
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

On x86-64 Linux, the stage 0 executable from commit `5448162` matched
TypeScript 7.1.2 on all 13 fixtures for emitted JavaScript bytes, diagnostic
codes and positions, and exit status. It also rejected three unsupported inputs
without emitting partial JavaScript. The build used `JOBS=10`. The reference
front end skipped 146 items in upstream library crates and none in TsRT.
The backend reported zero uncompiled functions in the resulting executable.
These results do not cover the self-hosted compiler or a proof of TsRT.

### Fast host check

While Rattle bootstraps, a separate check compiles the same source with rustc
after removing the dialect attribute. It writes `build/rts-host`. This checks
behavior on the shared language subset only. It cannot verify Rattle acceptance,
memory safety or any proof.

```sh
(cd tests && nub ci)
./scripts/test-host.sh
```
