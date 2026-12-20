# Parser study on the public projects

This supplemental study measures complete file parsing and AST traversal. On the measured TsRT revision, the official Compiler and Compiler-Unions commands stop at the `strictNullChecks` project setting, before checking their libraries and sources. The results here cannot establish a full-project speedup.

## Inputs and engines

Tier | Original files | Source bytes | AST nodes per parse sweep | Ordered manifest SHA-256
---|---:|---:|---:|---
Compiler | 40 | 5,012,001 | 417,391 | `fcc6065c5b41d9df4e7c3788601c890fb483e6d7834fadd82378e4361eb02f45`
Compiler-Unions | 35 | 4,607,824 | 382,122 | `bf785ec0c8fa38c810cee8d78fa54786f0f060c21e4b3037a11ecc26368ad869`
Standard libraries | 13 | 311,307 | 15,381 | `12f08714fc6b174cf178f4612943a218494d7aa01c0e70bf017313dfb152ac99`

The source order and original file paths come from the verified eligibility report for public suite `41f652ab2df5077b1115f73eaeefc2fe9f674132`. The two projects share the same 13 library paths and bytes. The library row measures those files once as a separate group. Both runs revalidated full AST dumps for every file and checked input and binary hashes before and after timing. Every sample checked its output node count, checksum, exit status, and stderr.

| Engine | Build | Binary SHA-256 |
|---|---|---|
| Rattle stage5 | TsRT `85f62d3b4ae9026d5ab38e98af160d3c04ce7e18`, Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`, `--unproved -O3 --whole-program --no-fallback --notes --threads 2` | `3224e9be434ff797b96045192706ae3fcf69814cbb402c3bc262ec624ecd7d24` |
| rustc host | Same TsRT archive, rustc 1.100.1 `20ddd0171`, `-O --edition=2021` | `72dcc4086efdb91a16b8da826fa53406262bb828b09df49f6ee1b1611322efb2` |
| TSRS parser adapter | TSRS `9551cbe0ec390411cd563b46068ea008ab336dfb`, `cargo build --release --locked` under the upstream release profile with opt-level 3, fat LTO, one codegen unit and mimalloc | `cf6117ba23709b4ba993c24ecff86d60e6297d796c2d84f5d3b01535b0fb01b5` |

## Timing boundaries

Each engine starts one fresh process per file with `--parse FILE.ts REPEATS`. The C wait4 launcher measures child wall time from fork through exit. It records that child's CPU time and peak RSS. The parent adds file wall times within each sample and takes the maximum child RSS for the workload. It excludes Python scheduling between file launches. The `REPEATS=0` preflight dumps complete preorder records with kind, full-start byte position, exclusive byte end, and depth. Positive repeat counts parse and traverse a new AST each time and print one combined count and checksum. No AST serialization, binding, checking, emitting or execution of the inputs occurs inside timing.

TsRT reads the original file once into a UTF-8 string and keeps the original bytes, including any leading BOM in this raw parser mode. It calls `parser::parse` with that text on every iteration and reuses the traversal stack. Each newly allocated AST is dropped after its checksum pass. The TSRS adapter also reads and validates the original UTF-8 bytes once without rewriting them. It initializes mimalloc and normalizes the absolute filename for parse options once per child. It clones those options, enters a fresh scratch region, calls `parse_source_file_embedded` with `ScriptKind::TS`, checks syntax diagnostics, walks `Node::for_each_child_static`, then drops the scope and region on every iteration. Per-child startup, input reads, path setup, allocation and cleanup are included in wall time. The engines perform the same externally observable work using their own storage and driver implementations. TSRS's public project CLI does different work and is outside this comparison.

All measured samples ran serially on z440, Xeon E5-2690 v4, pinned to CPU 7 under the overnight lock. CPU 21 is the SMT sibling. It accumulated two busy ticks in the 16-parse measured rounds and one in the one-parse rounds, with a maximum of two in any round. Every workload and repeat count used two complete warmups and nine measured rounds. Each engine occupies each launch position three times.

## Results

Wall columns show median milliseconds followed by the interquartile interval. RSS is the median of the largest file process peak in each 16-parse round, in KiB.

| Workload | Engine | One parse per file | 16 parses per file | Peak RSS |
|---|---|---:|---:|---:|
| Compiler | Rattle stage5 | 58.75 [58.69–58.87] | 463.40 [462.48–463.72] | 5,364 |
| | rustc | 80.17 [80.06–80.32] | 487.25 [486.99–487.72] | 7,472 |
| | TSRS | 128.30 [128.22–128.78] | 929.76 [927.86–932.93] | 13,336 |
| Compiler-Unions | Rattle stage5 | 52.94 [52.74–53.04] | 422.24 [421.75–422.76] | 5,140 |
| | rustc | 71.63 [71.48–71.72] | 447.55 [447.00–448.05] | 7,016 |
| | TSRS | 115.35 [115.06–115.54] | 844.69 [841.53–846.52] | 12,828 |
| Libraries | Rattle stage5 | 7.85 [7.74–7.94] | 20.07 [20.04–20.11] | 1,076 |
| | rustc | 14.73 [14.65–14.80] | 27.32 [27.22–27.39] | 3,296 |
| | TSRS | 22.76 [22.62–22.88] | 51.71 [51.68–51.77] | 6,116 |

The median paired TSRS-to-stage5 wall ratio at 16 parses is 2.01× for Compiler, 2.00× for Compiler-Unions and 2.57× for the libraries. At one parse the ratios are 2.18×, 2.18× and 2.92×. The project-source copy of `checker.ts` accounts for 29–33% of wall time across engines at 16 parses. For the libraries, `lib.es5.d.ts` accounts for 39–49%. The runner records the full distributions, per-file CPU times and warmups in its JSON output.

## Cost attribution

A separate instrumented build of each engine ran the same work with 16 parses per file. All 88 full ASTs and all measured counts and checksums stayed exact on the instrumented builds. The timers cover the parser call with allocation and syntax-diagnostic checking, the complete checksum walk, and AST or region release. The residual includes process startup, the one per-file read, filename and option setup outside the loop, clock and loop overhead, and output. It does not isolate a pure startup cost. The timers can perturb optimization and timing, so the results above use the original binaries only.

| Workload | Engine | Parse/setup/check ms | AST walk ms | Release ms | Residual ms |
|---|---|---:|---:|---:|---:|
| Compiler | Rattle stage5 | 382.65 | 53.78 | 0.08 | 22.58 |
| | rustc | 394.06 | 57.53 | 1.29 | 42.79 |
| | TSRS | 777.13 | 91.61 | 9.22 | 66.45 |
| Compiler-Unions | Rattle stage5 | 349.85 | 48.90 | 0.07 | 19.96 |
| | rustc | 363.33 | 52.75 | 1.52 | 37.94 |
| | TSRS | 704.28 | 82.90 | 8.21 | 59.47 |
| Libraries | Rattle stage5 | 12.26 | 1.47 | 0.01 | 6.41 |
| | rustc | 12.99 | 1.85 | 0.08 | 13.01 |
| | TSRS | 29.47 | 2.94 | 0.11 | 19.87 |

Parser setup and parsing account for about 81% of the stage5–TSRS wall difference for both larger source sets. Full AST traversal adds about 38 ms and 34 ms of TSRS cost relative to stage5. For the small library files, the residual accounts for about 42% of the difference. These independent phase medians need not sum to the wall-time medians. The study does not attribute the parse phase to individual scanner or grammar functions.

## Replay

Prepare the pinned suite, release TSRS CLI and TypeScript oracle using the [public eligibility instructions](TSRS-PUBLIC.md#repeatable-eligibility-check). Build the release parser adapter with `bench/build-tsrs-parser.sh`. Keep the initial checkout paths for the suite and its declarations. Use an isolated archive for the two TsRT builds so the current checkout can contain the benchmark runner.

```sh
repo=$PWD
snapshot=$(mktemp -d)
git archive 85f62d3b4ae9026d5ab38e98af160d3c04ce7e18 | tar -xf - -C "$snapshot"
ln -s "$repo/.tools" "$snapshot/.tools"
ln -s "$repo/tests/node_modules" "$snapshot/tests/node_modules"
(cd "$snapshot" && THREADS=2 taskset -c 4,5 ./scripts/build-o3.sh)
(cd "$snapshot" && taskset -c 6 ./scripts/test-host.sh)
```

Set `suite`, `tsrs`, and `tsc` to the prepared original suite directory, release TSRS CLI, and TypeScript 7.1.2 executable. Set `cpu` to the isolated Linux logical CPU. The runner checks CPU 21 activity while parser processes run on CPU 7. Keep the SMT sibling idle during measurement.

```sh
out="$repo/build/tsrs-public-parser"
mkdir -p "$out"
python3 bench/tsrs_public_eligibility.py --suite "$suite" \
    --tsrt "$snapshot/build/rts-o3" --tsc "$tsc" --tsrs "$tsrs" \
    --tsrs-parser "$repo/build/tsrs-parse" \
    --libraries "$repo/.tools/tsrs/crates/tsrs_vfs/libs" --out "$out/eligibility"

for count in 16 1; do
    flock "$out/cpu$cpu.lock" taskset -c "$cpu" python3 bench/tsrs_public_parser.py \
        --cpu "$cpu" --eligibility "$out/eligibility/run.json" \
        --rattle "$snapshot/build/rts-o3" --host "$snapshot/build/rts-host" \
        --tsrs "$repo/build/tsrs-parse" --warmups 2 --trials 9 \
        --repeats "$count" --out "$out/repeats-${count}.json"
done
```

Each report contains the per-file hashes, the eligibility report hash, the derived checksums, and each trial's order, wall time, CPU time and RSS. Compute the interquartile interval over measured rounds with inclusive quartiles. The observed head of the official project run after the subsequent signature release is the explicit receiver parameter at `lib.es5.d.ts:278:11`. That run is still ineligible for project timing.
