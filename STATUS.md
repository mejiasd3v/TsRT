# Verified release status

TsRT is an experimental TypeScript compiler written in Rattle. The verification results below use revision `30a2b7d49cfcfcf1e3474803281b861322de5b39`. The linked parser study identifies its measured revision separately. Rattle Stage5 and rustc builds pass the same gates. The Rattle build uses `--unproved`, so no theorem covers its executable.

## Checked scope

The compiler checks and emits a subset of TypeScript scripts. The verified subset includes ambient variables and function signatures, namespaces, numeric and quoted members, index signatures and readonly members, fixed tuples and selected bindings, structural object spread, ordinary object accessors with contextual receivers, and selected classes and control flow. It also covers typed overloads, selected generic and recursive types, conditional and mapped types, non-null assertions, and structural and nullable logical `&&`. Types and ambient declarations erase during JavaScript emission.

Unsupported constructs take an explicit diagnostic exit. Current boundaries include JSX and package-based module workflows, computed or generic accessors, class or indexed spread operands, spread across multiple nonempty object arms, some mixed logical operands, and general recursive generic specialization. TypeScript target-specific transforms and library behavior are supported only in the covered cases. Use trusted local inputs.

## Command-line entry points

`build/rts-o3 FILE.ts` checks a single TypeScript script and writes JavaScript to stdout. Exit 0 means successful checking. Semantic diagnostics accompany emitted JavaScript at exit 2. Syntax and unsupported input return exit 1. Use `--parse FILE.ts 0` for the raw AST and `--check-conformance FILE.ts` for untimed checker type rows.

Project mode accepts a config file or directory. It discovers sources, resolves supported references and standard libraries, and checks the project with no emit. The same command with `--listFilesOnly` reports the file graph.

```sh
TSRT_LIB_DIR="$PWD/.tools/tsrs/crates/tsrs_vfs/libs" \
  build/rts-o3 -p path/to/tsconfig.json --noEmit --incremental false --pretty false
```

Project mode also accepts `--skipLibCheck`, `--skipDefaultLibCheck`, and `--strictBuiltinIteratorReturn` with optional boolean values. It requires the no-emit, non-incremental, plain-output flags shown above.

## Verification and benchmarks

The paired build checks use Microsoft TypeScript 7.1.2 and TSRS `9551cbe0ec390411cd563b46068ea008ab336dfb` as independent references. This checkpoint passes 181 tracked compiler fixtures, 357 valid and 82 malformed AST comparisons, and 1,858 scanner keyword cases. The TypeScript upstream suites replay selected scripts with the repository's strict ES2026 flags. Exact results match status, diagnostics, and JavaScript bytes. [Test instructions](tests/README.md)

| Suite | Exact | Explicit unsupported |
| --- | ---: | ---: |
| Default | 56 | 60 |
| Structural | 20 | 25 |
| Combined | 10 | 4 |
| Members | 5 | 7 |
| Suite entries | 91 | 96 |
| Distinct upstream paths | 90 | 93 |

The 187 suite entries represent 183 distinct paths relative to the pinned upstream test-case directory. The members suite reports names one directory higher than the other suites. Three source paths recur, with one appearing in three suites. Each occurrence of a repeated path has the same source bytes, reference flags and outcome. The historical checker benchmark retains its two known `call_spreads.ts` type-row differences. The separate untimed conformance observer and other preserved phase controls agree.

- The original **Compiler** and **Compiler-Unions** graphs contain 40 and 35 sources and share 13 libraries. TsRT matches the complete ASTs and reports no parser guards on these inputs. At the verified revision the project checker stops on recursive generic interface specialization at Compiler `types.ts:657:34` and Compiler-Unions `types.ts:1254:7`. The two projects remain outside matched end-to-end checker timing. [Public project protocol](bench/TSRS-PUBLIC.md)
- The **supplemental public parser study** measures fresh parsing and AST traversal on those same original files. Its tables identify the measured release, input hashes, executable hashes and repeat counts. [Parser measurements](bench/TSRS-PUBLIC-PARSER.md)
- The **in-tree synthetic suites** measure generated workloads and preserve exact output controls. They isolate compiler phases and use their own workload sizes and repeat counts. [Benchmark suites](bench/MEMBERS.md)

Build against pinned Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`. With Stage5 installed, the optimizer command uses `--unproved -O3 --whole-program --no-fallback`. The host check uses rustc 1.100.1. The test dependency lock selects TypeScript 7.1.2. [Build and test details](README.md#build-and-tests)

```sh
(cd tests && nub ci)
RATTLE="$PWD/.tools/rattle/rattle/build/stage5/rattle" THREADS=2 ./scripts/build-o3.sh
./scripts/test-host.sh
./bench/build-tsrs.sh
./bench/build-tsrs-parser.sh
python3 tests/differential.py --compiler build/rts-o3
python3 tests/test_keywords.py --engine build/rts-o3 --tsrs build/tsrs-scan
python3 bench/bench_parser.py --diff-only --rattle build/rts-o3 --host build/rts-host
for suite in default structural combined members; do
    python3 tests/conformance.py --fetch --suite "$suite" --compiler build/rts-o3
done
```

The adapter commands require the pinned TSRS checkout under `.tools/tsrs`. The parser and scanner comparisons use those local binaries. The test runners compare generated JavaScript as bytes.
