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
annotated return type. There is no full scope or literal-type analysis, general standard
library, error recovery or general formatter. Unsupported input may be rejected
or diagnosed differently from TypeScript. Only use trusted test files.

### Fast host check

While Rattle bootstraps, a separate check compiles the same source with rustc
after removing the dialect attribute. It writes `build/rts-host`. This checks
behavior on the shared language subset only. It cannot verify Rattle acceptance,
memory safety or any proof.

```sh
(cd tests && nub ci)
./scripts/test-host.sh
```
