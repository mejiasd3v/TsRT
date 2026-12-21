# Parser study on the public projects

This supplemental study measures complete file parsing and AST traversal. In the first run, TsRT `85f62d3` stops at the `strictNullChecks` project setting on both official commands. The later accessor release matches complete ASTs for both original graphs and reaches the checker. [Accessor release measurement](#complete-parsing-of-the-original-project-graphs)

## Inputs and engines

Tier | Original files | Source bytes | AST nodes per parse sweep | Ordered manifest SHA-256
---|---:|---:|---:|---
Compiler | 40 | 5,012,001 | 417,391 | `fcc6065c5b41d9df4e7c3788601c890fb483e6d7834fadd82378e4361eb02f45`
Compiler-Unions | 35 | 4,607,824 | 382,122 | `bf785ec0c8fa38c810cee8d78fa54786f0f060c21e4b3037a11ecc26368ad869`
Standard libraries | 13 | 311,307 | 15,381 | `12f08714fc6b174cf178f4612943a218494d7aa01c0e70bf017313dfb152ac99`

The source order and original file paths come from the verified eligibility report for public suite `41f652ab2df5077b1115f73eaeefc2fe9f674132`. The two projects share the same 13 library paths and bytes. The library row measures those files once as a separate group. Across both project graphs there are 101 file occurrences and 87 byte-distinct inputs. The timing groups retain all 75 source occurrences and one copy of each of the 13 libraries. Both runs revalidated full AST dumps for every file and checked input and binary hashes before and after timing. Every sample checked its output node count, checksum, exit status, and stderr.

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

## Parser token advancement follow-up


The one-line parser change on `842f4e212eed4c1b0e5dc0d62284301658a8efbc` outlines `Parser::next_token`, sharing the scanner and parser-state updates across production parser call sites. It keeps `Scanner::scan` inline. Both executables use Rattle Stage5 `3237c1496bb7566637d2bacf51c67d8c984d4e56`, with `--unproved -O3 --whole-program --no-fallback --notes`.

The measured wall times include parse and complete AST traversal. The paired change compares the candidate with the unmodified Stage5 executable within each trial. The wall brackets show inclusive interquartile intervals. RSS is in KiB.

| Input group | Parses per file | Baseline wall ms | Candidate wall ms | TSRS wall ms | Paired candidate change | Baseline / candidate peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Compiler | 16 | 466.765 [466.211–467.535] | 430.120 [429.777–430.589] | 922.940 [917.865–924.757] | -7.9% | 5208 / 4984 |
| Compiler-Unions | 16 | 425.831 [425.396–426.224] | 393.584 [392.106–394.181] | 838.066 [836.462–838.800] | -7.7% | 4984 / 4760 |
| Libraries | 16 | 20.240 [20.162–20.310] | 19.221 [19.125–19.302] | 51.369 [51.346–51.473] | -5.1% | 1240 / 952 |
| Compiler | 1 | 58.086 [57.736–58.546] | 54.980 [54.566–55.355] | 127.102 [126.173–127.498] | -5.5% | 5208 / 4984 |
| Compiler-Unions | 1 | 52.481 [52.334–52.630] | 49.817 [49.611–49.975] | 113.795 [113.577–113.984] | -5.3% | 4984 / 4760 |
| Libraries | 1 | 7.964 [7.900–8.022] | 7.762 [7.693–7.809] | 22.809 [22.621–22.979] | -2.5% | 1240 / 952 |


On this base the standalone full library scanner paired wall ratio was 0.995. The current stock synthetic small file's one-scan ratio was 1.030 with an interquartile interval of 0.955–1.045. The observed one-scan difference falls inside trial variation. The repeated small, comment-heavy, and identifier-heavy controls had ratios of 0.992, 0.997, and 0.999. The full library, comment-heavy, and identifier-heavy scanner controls each used 32 KiB more median peak RSS. The original source groups and separate libraries each used less peak RSS in the parser comparison.

The measured executables have SHA-256 `67b3a7cb45ed033fc2b4da7b63431cd2e533dd7c7d076d2087ab4cd436ce4a0b` (baseline), `30e7329874863ba12f5d5cd7a42d95ba88f340ebcdd1ac6cfe1692cd4dd951f0` (candidate), and `cf6117ba23709b4ba993c24ecff86d60e6297d796c2d84f5d3b01535b0fb01b5` (pinned TSRS parser adapter).

The checked TSRS reference comes from `9551cbe0ec390411cd563b46068ea008ab336dfb`. This study reuses the 40 original Compiler sources, 35 original Compiler-Unions sources, and the 13 original ES2015 library inputs as a separate group. It verifies all source SHA-256 values, complete reported ASTs, and repeated node counts and traversal checksums against the pinned TSRS adapter. Each child measures file input, fresh parsing, complete AST traversal, and exit. It includes no checker timing.

The paired test uses z440 CPU 11 on the same socket as the earlier study, with CPU 25 as the SMT sibling. The first proposed pair showed contention. Preflight observations selected CPU 11/25 before evaluating the candidate. Each group uses two accepted warmups and 12 accepted rotated trials. The raw timing run retains every attempt and excludes rounds that exceed two busy ticks on CPU 25 or three unaccounted busy ticks on CPU 11. It measures child wall, CPU time, and peak RSS with wait4. Wall is the sum of child times, and RSS is the largest child peak in each group.

The first candidate outlined `Scanner::scan`. It reduced parse and traversal time but made standalone scanning 18.3% slower for the 13 libraries on `10f5e81`. The same pair slowed every run of the existing small, comment-heavy, and identifier-heavy synthetic controls. The parser-only candidate preserves the scanner's inline behavior. On `10f5e81` it reduced the two project source groups' parse and traversal times by 8.2% and 8.1% at 16 parses per file. The complete library scanner run differed by 0.1% in paired median wall time. Full compiler controls on two unchanged synthetic members workloads also retained exact diagnostics, type rows, and JavaScript.

Direct TSRS scanner comparisons use exact token rows as an untimed control. The original source groups need parser-driven context rescans, while TSRS computes additional JSDoc flags on the libraries. The scanner performance checks compare the two TsRT builds on the complete unmodified library group and the established synthetic controls. The official project checks still reach the explicit `intrinsic type` limit in `lib.es5.d.ts:1657:36` on this base. The parser and scanner results are supplemental phase measurements.

Use the original eligibility command above to save a report for the baseline archive. To reproduce the matched parser phase with the standard runner, build separate optimized Stage5 executables from the recorded revision with and without the parser-only annotation change. Use the same Rattle compiler and library sources for both archives. The runner's third executable slot is called `host`. In this comparison that slot points to the baseline Stage5 executable.

```sh
for count in 16 1; do
    flock "$out/cpu11.lock" taskset -c 11 python3 bench/tsrs_public_parser.py \
        --cpu 11 --eligibility "$out/eligibility/run.json" \
        --rattle "$candidate/build/rts-o3" --host "$baseline/build/rts-o3" \
        --tsrs "$repo/build/tsrs-parse" --warmups 2 --trials 12 \
        --repeats "$count" --out "$out/parser-boundary-repeats-${count}.json"
done
```

The report exposes complete input manifests, executable hashes, trial order, raw child wall times, CPU time, RSS, and sibling busy ticks. Check the idle pair before each batch and keep comparison results from different commits and CPU pairs in separate reports.

## Complete parsing of the original project graphs

TsRT `6ae9b9474b75deb93576a621c0ff32e1e85ef4c5` matches the full reported AST for every input in the unchanged Compiler and Compiler-Unions graphs. A separate reader of the published parser's semantic guard field finds no parser guards in either graph. The 101 file occurrences contain 74 distinct source contents and 13 distinct libraries. This release adds checked object spread and ordinary accessor declarations. Computed and generic accessor forms and several spread operand shapes remain explicitly unsupported.

At this revision the full project checker reaches `types.ts:676:17` in Compiler and `types.ts:3112:72` in Compiler-Unions. The first stops are a recursive generic type argument and an intersection constituent, respectively. Parser measurements cover fresh parsing and AST traversal. Whole-project checker timing requires equivalent diagnostics and exit status.

The timing replay uses the same pinned source groups, Stage5 and TSRS adapter as the parser token study. Each group uses two accepted warmups and 12 accepted rotated trials on z440 CPU 11 with CPU 25 as the SMT sibling. The preflight compares complete AST bytes and the original source hashes. Each measured process checks its repeated node count and traversal checksum. The idle filter used in the token study applies to this replay as well.

| Input group | Parses per file | TsRT wall ms | TSRS wall ms | Median paired TSRS/TsRT ratio | TsRT / TSRS peak RSS KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Compiler | 16 | 431.043 [430.467–431.651] | 922.799 [917.922–928.520] | 2.135× | 5,284 / 13,310 |
| Compiler-Unions | 16 | 393.608 [392.954–393.825] | 835.477 [834.353–838.942] | 2.121× | 5,060 / 12,702 |
| Libraries | 16 | 19.884 [19.843–19.953] | 51.633 [51.486–52.144] | 2.602× | 1,252 / 6,252 |
| Compiler | 1 | 56.240 [55.995–56.405] | 126.243 [125.871–126.936] | 2.256× | 5,284 / 12,818 |
| Compiler-Unions | 1 | 50.170 [50.105–50.344] | 112.390 [112.198–112.739] | 2.240× | 5,060 / 12,170 |
| Libraries | 1 | 8.197 [8.131–8.281] | 22.542 [22.445–22.581] | 2.746× | 1,252 / 5,552 |

The bracketing values are inclusive interquartile intervals. Against the optimized Stage5 executable from the token study, the paired median change at 16 parses is −0.11% for Compiler and +0.07% for Compiler-Unions. Single-pass library wall time increases from 7.769 to 8.197 ms, a paired change of +5.16% with a +4.65% to +6.97% interquartile interval. The adjacent spread release comparison gives −0.07%, with an interval of −1.55% to +0.82%. Peak RSS increases by 300 KiB in each repeated group against the optimized executable.

The measured SHA-256 values are `d0f514c2e5703bdecb739bf35c9fb6a42de5ab3377977d5eb4982fbf6c239766` for the published TsRT build, `30e7329874863ba12f5d5cd7a42d95ba88f340ebcdd1ac6cfe1692cd4dd951f0` for the optimized comparison build, and `cf6117ba23709b4ba993c24ecff86d60e6297d796c2d84f5d3b01535b0fb01b5` for the pinned TSRS parser adapter.
