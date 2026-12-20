# Differential tests

Run from the repository root with Python 3, nub and a Node runtime for the
TypeScript launcher. The reference check works before the Rattle build exists.

```sh
(cd tests && nub ci)
python3 tests/differential.py --reference-only
# After building ./build/rts
python3 tests/differential.py
```

The harness checks the installed version against [TypeScript 7.1.2](https://github.com/microsoft/TypeScript/releases/tag/v7.1.2).
It compiles each fixture separately to a temporary directory with these options.

```sh
tsc --ignoreConfig --strict --target es2026 --module esnext \
  --moduleDetection legacy --newLine lf --pretty false --skipLibCheck \
  --types '' --outDir "$output" "$source"
```

Legacy module detection treats these import-free files as scripts. The empty
types list excludes ambient packages. Standard library declarations remain
available. TypeScript 7.1.2 rejects `--alwaysStrict false` with TS5108.
Every expected script starts with `"use strict";` and ends with LF.

The reference check requires exit 0 for valid scripts and exit 2 with diagnostics
for `*.errors.ts`. Both must emit JavaScript. The full check runs
`./build/rts path.ts` and compares its exit status and stdout bytes with tsc's
status and emitted file. It compares stderr with tsc's diagnostics in order,
one line per error, using one-based positions and codes such as `1:5 TS2322`.
Diagnostic wording is outside this check.

## Coverage and sources

The fixtures exercise initialized primitive declarations, inferred variables
and returns, typed parameters, nested calls, grouping, arithmetic, comparisons
and string concatenation. Negative cases cover TS2322 for declarations and
returns, TS2345 for arguments, TS2554 for arity and TS2365 for invalid addition.

Two upstream conformance cases informed the primitive addition tests.
[String operands](https://github.com/microsoft/TypeScript/blob/v7.1.2/tsc/testdata/tests/cases/conformance/expressions/binaryOperators/additionOperator/additionOperatorWithStringAndEveryType.ts)
exercise concatenation in both orders.
[Invalid operands](https://github.com/microsoft/TypeScript/blob/v7.1.2/tsc/testdata/tests/cases/conformance/expressions/binaryOperators/additionOperator/additionOperatorWithInvalidOperands.ts)
include boolean plus number.

The [7.1 release notes](https://devblogs.microsoft.com/typescript/announcing-typescript-7-1/)
introduce the stable ES2026 target and library. Both ES2026 fixtures use
`Error.isError`, which moved from ESNext into this library. The valid case
checks inferred boolean output. The negative case exercises its result type and
one-argument signature. TsRT implements this single built-in directly. It does
not load the full TypeScript library or model type predicate narrowing.

Other cases check forward calls, multiline functions, unknown identifiers,
non-callable values, implicit any parameters and invalid arithmetic.

## Upstream TypeScript 7.1.2 compatibility report

[conformance.py](conformance.py) runs bounded, reproducible **strict ES2026
comparisons on pinned upstream TypeScript 7.1.2 sources**
(`microsoft/TypeScript` `v7.1.2`, commit
`715a8bf8d11b6ffac48be74167ea8caefa09e7a7`, matching
`tests/node_modules/typescript/package.json` `gitHead`). It never executes
upstream scripts or emitted JavaScript: each eligible `.ts` file is compiled in
isolation with per-file timeouts by live `tsc 7.1.2` (same flags as
[differential.py](differential.py)) and the target TsRT binary.

```sh
# Fetch the pinned emitter-relevant slice into ignored build/emitter-harness/conformance/ts-ref
# and run all eligible cases (plus explicit counts for excluded/incompatible directives and files)
python3 tests/conformance.py --fetch --compiler build/rts-o3

# Strict zero-directive-only slice (excludes single-value @target: codemod headers)
python3 tests/conformance.py --compiler build/rts-o3 --strict-no-directives

# Opt-in structural slice (interfaces, object/array types & literals, aliases, property/element access)
# Uses a separate ignored checkout/report dir under build/coverage/conformance/
python3 tests/conformance.py --suite structural --fetch --compiler build/rts-o3
```

These numbers are **not** upstream baseline-test pass rates and make no
overall TypeScript compatibility claim: unchanged (`zero_directives`) and
retargeted (`target_only_retargeted`) outcomes are reported separately, exit 1
counts as `unsupported_exit1` only when stderr matches `line:col unsupported:`
with no panic/IO/usage markers, and excluded directives (`@strict: false`,
`@lib`, `@noEmit`, `@module`, etc.), multi-file inputs, and module syntax
remain explicitly counted in the generated Markdown and JSON reports under
ignored `build/emitter-harness/conformance/`.
