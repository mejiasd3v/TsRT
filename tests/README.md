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
