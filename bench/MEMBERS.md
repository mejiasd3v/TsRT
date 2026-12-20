# Tuple, method, and generic interface benchmark results

These runs compare native TsRT (`rattle`), the same TsRT source compiled with `rustc -O` (`host`), and pinned upstream TSRS (`tsrs`). Four roughly 256 KiB workloads exercise fixed tuple assignments and indexed reads, interface and inline method calls, inherited generic properties, and a multilevel method signature returning a tuple. A separate 1 MiB mixed workload passes tuple payloads through generic interfaces and inherited methods. [Deterministic workload generator](members_workloads.py)

## Revision, binaries, and machine

- Product and harness revision `e8a191735047a7b91f8c12a4c32c46d63a2bc979`, including the primitive library member fixes. The harness also recorded HEAD at `266387b121dd3e66a3e8eba7435eacd5afb864b7` after README-only updates.
- Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`, `stage5-installed`, compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`. The build used `--unproved -O3 --whole-program --no-fallback --notes --threads 2` and recorded zero optimization declines. The resulting binary is unproved.
- Host used `rustc 1.100.1 (20ddd0171 2026-11-25) -O --edition=2021` through `scripts/test-host.sh`.
- TSRS `9551cbe0ec390411cd563b46068ea008ab336dfb`. The binder, checker, and emitter adapters were built offline from the upstream `Cargo.lock` seed `e95bf8cfdc5be791b93993e905290a80a7d79d6c214103154280598fc0425b3f`, using the pinned transitive packages, `opt-level = 3`, fat LTO, one codegen unit, and `mimalloc-safe`.
- z440 ran Linux `7.3.6-17-omarchy` x86-64 on an Intel Xeon E5-2690 v4 @ 2.60 GHz with 64 GiB class RAM and Python `3.14.10`. The `intel_cpufreq` driver used `schedutil` with turbo disabled. The benchmarks ran serially on logical CPU `7`, whose SMT sibling is `21`. The local z440 run incurred no billed compute cost.

The hashes below were verified before and after each run alongside the workload hashes.

| Binary | SHA-256 |
| --- | --- |
| `build/rts-o3` | `9714739c194ef6aa67986c7619dfd02f78404efb5dc9a31b75281ea517886c3d` |
| `build/rts-host` | `6453a1b56d8bc94846eb07a4aff1c6cbef08b1e117d583945b1b2902e0ef3236` |
| `build/tsrs-check` | `a7d1ee8ebbf6855b71b89f5e12c21cc08d093524e2738cf9dd08d58f7b15e916` |
| `build/tsrs-emit` | `b874fe08d3529908e9aa70d9c1de78ad496800fe526900c0050d84eb1cc8fe7f` |
| `build/tsrs-scan` | `48a83065416f1ab9ec51bdf9fecf3f34e6026e45cb0f7f0d8098cfd5a66722d4` |
| `build/tsrs-parse` | `cf6117ba23709b4ba993c24ecff86d60e6297d796c2d84f5d3b01535b0fb01b5` |
| `build/tsrs-bind` | `14593423a9525f11bcb53aed7af6d1608d4c5f4b4087ba0519f9515a245dc671` |

## Correctness gates

These gates ran on the measured binaries and used the full selected suites. The independent oracle used TypeScript 7.1.2 with `--ignoreConfig --strict --target es2026 --module esnext --moduleDetection legacy --newLine lf --pretty false --skipLibCheck --types ''` and an isolated output directory.

| Gate | Result |
| --- | --- |
| `tests/differential.py` on each TsRT binary | 37 fixtures, one supported array, and three controlled rejections per engine |
| Keyword, comment, and literal checks | 1,858, 34, and 41 passing cases per TsRT binary |
| Scanner differential and arena check | 25/25, repeated-scan RSS bound passed for all three engines |
| Parser differential | 46/46 valid and 40/40 syntax-invalid, including all five workload ASTs |
| Binder differential with `--verify-tsc --bind-time` | 54 TypeScript oracle files, 69/69 valid or checker-only inputs, 24/24 conflicts, 40/40 syntax-invalid, including all five workload bind dumps |
| Members and combined checker differential with `--verify-tsc --check-time` | Each passed 42 TypeScript oracle files, 20/20 valid, 22/22 errors, 40/40 syntax-invalid, 12/12 mutations |
| Members and combined emitter differential with `--emit-time` | Each passed 28/28 valid, 20/20 errors, 40/40 syntax-invalid |
| Legacy and structural checker differential with `--verify-tsc --check-time` | Each passed 40 TypeScript oracle files, 14/14 valid, 21/21 errors, 40/40 syntax-invalid, 12/12 mutations |
| Legacy and structural emitter differential with `--emit-time` | Each passed 23/23 valid, 15/15 errors, 40/40 syntax-invalid |

BOM controls compared first-line and later-line diagnostics, including multibyte comments, against TypeScript 7.1.2. Scanner, AST, binder, and checker spans remained exact against TSRS in raw bytes. The UTF-8 rejection and TsRT second-BOM controls passed.

All five clean workloads agreed with pinned TypeScript 7.1.2 on exit and JavaScript. Each late mutation changed a feature-dependent assignment or call result and produced one matching `TS2322` with exit 2. The emitted JavaScript matched TypeScript byte for byte on both paths. Scanner, parser, and binder dumps matched across all three engines on both paths. Normalized checker dumps matched on successful workloads and include inferred local rows with tuple tag 14. The failed checker invocations returned diagnostics with empty stdout. Phase and full-pipeline checksums were recomputed from dumps or oracle bytes at repeats 1 and 3, then at the measured repeats. Warmups and timed trials validated their respective outputs.

| Workload | Late diagnostic |
| --- | --- |
| `tuples` | `6550:51 TS2322` |
| `methods` | `5339:11 TS2322` |
| `generic_bases` | `3951:7 TS2322` |
| `method_base_chain` | `5251:11 TS2322` |
| `members_heldout_large` | `22077:11 TS2322` |

The upstream samples used pinned TypeScript `v7.1.2` sources at `715a8bf8d11b6ffac48be74167ea8caefa09e7a7`. They run stand-alone scripts under the harness flags and retarget compatible single target directives to ES2026. All four selected samples had zero comparison mismatches among their eligible cases. Controlled unsupported exits still cover most files in the samples.

| Sample | Scanned | Excluded by directives or format | Exact matches | Controlled unsupported |
| --- | ---: | ---: | ---: | ---: |
| `default` | 277 | 161 | 26 | 90 |
| `structural` | 68 | 23 | 3 | 42 |
| `combined` | 17 | 3 | 4 | 10 |
| `members` | 14 | 2 | 1 | 11 |

## Measurement method

Each engine ran two warmups and nine rotated trials per input. The repeated measurements process about 4 MiB per process, with 16 repeats for each focused case and four for the held-out file. The one-shot wall measurement uses one source file per fresh process and includes startup, file read, parse, bind, check, emit, and stdout writes. Peak RSS is the median of the process peaks from the C `wait4` shim.

Check phase time covers checker setup and full source checking on a freshly parsed and bound program. Checker dump observation and checksumming happen outside that timer. Emit phase time covers transform and print after semantic checking. Parsing, binding, checking, file I/O, and checksumming happen outside the emit timer. The repeated checker wall run includes parse, bind, check, and observed-row checksum work. TypeScript provides oracle outputs outside the timers. The fixture programs and their JavaScript were compiled only.

TSRS adapters use a small synthetic library and their upstream parse, bind, checker, transform, and printer APIs. Their checker supports wider type and diagnostic semantics. TsRT uses its narrow ASCII-oriented language and built-in support without loading a general standard library. The engines perform different internal work. These results apply to the single-file synthetic shared subset, the timed work defined above, and the specific binaries and machine measured here.

## Results

Figures are medians, with interquartile ranges in parentheses. Phase medians are totals per repeated process. Speedups divide the TSRS median by the engine's median for the same workload and measurement.

| Workload | Input bytes | JS bytes | Repeats | Check rows per pass | Check checksum | Emit checksum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tuples` | 262,424 | 205,348 | 16 | 5,240 | `3638940855917464368` | `7146730132709995056` |
| `methods` | 262,206 | 137,725 | 16 | 5,340 | `14119587546092370896` | `1321293806948542976` |
| `generic_bases` | 262,450 | 140,534 | 16 | 3,073 | `13201132980331007728` | `4521154840952409424` |
| `method_base_chain` | 262,700 | 120,688 | 16 | 3,232 | `5651669872456970848` | `7220587203862245680` |
| `members_heldout_large` | 1,048,603 | 586,441 | 4 | 15,770 | `17000575817064367740` | `7641640433463745408` |

| Workload | Engine | One-shot wall ms | Peak RSS KiB | Check phase ms | Emit phase ms | Speedup vs TSRS (wall / check / emit) |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `tuples` | `tsrs` | 61.048 (0.725) | 17,240 (240) | 457.439 (4.575) | 292.306 (1.912) | 1.00× / 1.00× / 1.00× |
| `tuples` | `rattle` | 7.244 (0.070) | 3,548 (0) | 28.073 (0.111) | 18.076 (0.035) | 8.43× / 16.29× / 16.17× |
| `tuples` | `host` | 7.808 (0.048) | 4,948 (0) | 31.850 (0.063) | 16.099 (0.076) | 7.82× / 14.36× / 18.16× |
| `methods` | `tsrs` | 49.323 (0.557) | 17,920 (90) | 298.366 (4.193) | 251.580 (1.489) | 1.00× / 1.00× / 1.00× |
| `methods` | `rattle` | 6.227 (0.133) | 3,772 (0) | 18.125 (0.068) | 12.858 (0.054) | 7.92× / 16.46× / 19.57× |
| `methods` | `host` | 6.843 (0.081) | 5,172 (24) | 20.889 (0.094) | 11.992 (0.032) | 7.21× / 14.28× / 20.98× |
| `generic_bases` | `tsrs` | 70.946 (1.022) | 19,468 (196) | 635.957 (13.005) | 246.156 (1.153) | 1.00× / 1.00× / 1.00× |
| `generic_bases` | `rattle` | 6.696 (0.161) | 3,996 (0) | 23.120 (0.102) | 11.361 (0.048) | 10.59× / 27.51× / 21.67× |
| `generic_bases` | `host` | 7.138 (0.238) | 5,396 (6) | 26.221 (0.143) | 9.897 (0.021) | 9.94× / 24.25× / 24.87× |
| `method_base_chain` | `tsrs` | 63.748 (1.161) | 19,920 (216) | 535.736 (20.505) | 227.330 (1.525) | 1.00× / 1.00× / 1.00× |
| `method_base_chain` | `rattle` | 7.637 (0.098) | 4,668 (0) | 33.816 (0.267) | 10.904 (0.065) | 8.35× / 15.84× / 20.85× |
| `method_base_chain` | `host` | 8.106 (0.115) | 5,620 (10) | 37.896 (0.120) | 10.278 (0.047) | 7.86× / 14.14× / 22.12× |
| `members_heldout_large` | `tsrs` | 233.436 (5.878) | 43,360 (238) | 471.107 (16.891) | 248.518 (1.729) | 1.00× / 1.00× / 1.00× |
| `members_heldout_large` | `rattle` | 25.935 (0.677) | 12,956 (0) | 29.905 (0.098) | 13.162 (0.056) | 9.00× / 15.75× / 18.88× |
| `members_heldout_large` | `host` | 26.848 (0.285) | 13,012 (4) | 33.876 (0.095) | 11.857 (0.026) | 8.69× / 13.91× / 20.96× |

### Repeated full checker pipeline

| Workload | Engine | Wall ms | Peak RSS KiB | Speedup vs TSRS |
| --- | --- | ---: | ---: | ---: |
| `tuples` | `tsrs` | 610.725 (13.181) | 13,408 (196) | 1.00× |
| `tuples` | `rattle` | 66.947 (0.251) | 3,324 (0) | 9.12× |
| `tuples` | `host` | 72.768 (0.386) | 4,944 (10) | 8.39× |
| `methods` | `tsrs` | 464.387 (6.546) | 14,108 (138) | 1.00× |
| `methods` | `rattle` | 54.203 (0.466) | 3,772 (0) | 8.57× |
| `methods` | `host` | 60.649 (0.266) | 5,172 (6) | 7.66× |
| `generic_bases` | `tsrs` | 788.787 (14.179) | 15,912 (102) | 1.00× |
| `generic_bases` | `rattle` | 57.299 (0.406) | 4,220 (0) | 13.77× |
| `generic_bases` | `host` | 63.702 (0.541) | 5,396 (2) | 12.38× |
| `method_base_chain` | `tsrs` | 709.552 (21.623) | 16,364 (144) | 1.00× |
| `method_base_chain` | `rattle` | 70.168 (0.468) | 4,668 (0) | 10.11× |
| `method_base_chain` | `host` | 76.938 (0.585) | 6,504 (10) | 9.22× |
| `members_heldout_large` | `tsrs` | 650.191 (14.379) | 33,352 (158) | 1.00× |
| `members_heldout_large` | `rattle` | 69.885 (0.514) | 14,972 (0) | 9.30× |
| `members_heldout_large` | `host` | 78.834 (0.749) | 14,320 (6) | 8.25× |

Across these five inputs, native TsRT ran 7.92× to 10.59× as fast as TSRS end to end, 8.57× to 13.77× in the repeated full checker pipeline, 15.75× to 27.51× in the check phase, and 16.17× to 21.67× in the emit phase.

## Reproduction

Run the four benchmark commands serially after the correctness gates pass. Set up TypeScript 7.1.2 with `cd tests && nub ci` if needed. Build the TSRS drivers from the pinned upstream checkout and its cached dependencies.

```sh
./bench/build-tsrs.sh
./bench/build-tsrs-parser.sh
./bench/build-tsrs-binder.sh
./bench/build-tsrs-checker.sh
./bench/build-tsrs-emitter.sh
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh

out=build/members/final
engines=(--rattle build/rts-o3 --host build/rts-host)
diff=(--diff-only --cpu 7 --reference tsrs "${engines[@]}")
python3 tests/differential.py --compiler build/rts-o3
python3 tests/differential.py --compiler build/rts-host
for test in keywords comments literals; do
    for engine in build/rts-o3 build/rts-host; do
        python3 "tests/test_$test.py" --engine "$engine" --tsrs build/tsrs-scan
    done
done
python3 bench/bench.py "${diff[@]}" --tsrs build/tsrs-scan --arena-check --json "$out/scanner-gate.json"
for suite in members combined legacy structural; do
    suite_dir="$out/workloads"
    if [[ $suite != members ]]; then suite_dir="$out/regression-$suite-workloads"; fi
    python3 bench/bench_checker.py "${diff[@]}" --suite "$suite" --verify-tsc --check-time --tsrs build/tsrs-check --workload-dir "$suite_dir" --json "$out/checker-$suite-gate.json"
    python3 bench/bench_emitter.py "${diff[@]}" --suite "$suite" --emit-time --tsrs build/tsrs-emit --workload-dir "$suite_dir" --json "$out/emitter-$suite-gate.json"
done
extra=()
for profile in tuples methods generic_bases method_base_chain members_heldout_large; do
    extra+=(--extra-corpus "$out/workloads/$profile.ts")
done
python3 bench/bench_parser.py "${diff[@]}" --tsrs build/tsrs-parse "${extra[@]}" --json "$out/parser-gate.json"
python3 bench/bench_binder.py "${diff[@]}" --verify-tsc --bind-time --tsrs build/tsrs-bind "${extra[@]}" --json "$out/binder-gate.json"

for suite in default structural combined members; do
    python3 tests/conformance.py --suite "$suite" --fetch --compiler build/rts-o3 \
        --json "$out/upstream/$suite.json" --markdown "$out/upstream/$suite.md"
done

common=(--suite members --bench-only --cpu 7 --warmups 2 --trials 9 --target-mib 4 --workload-dir "$out/workloads" "${engines[@]}" --reference tsrs)
python3 bench/bench_emitter.py "${common[@]}" --tsrs build/tsrs-emit --mode wall --json "$out/wall.json"
python3 bench/bench_checker.py "${common[@]}" --tsrs build/tsrs-check --json "$out/checker-wall.json"
python3 bench/bench_checker.py "${common[@]}" --tsrs build/tsrs-check --check-time --json "$out/check-time.json"
python3 bench/bench_emitter.py "${common[@]}" --tsrs build/tsrs-emit --mode emit-time --json "$out/emit-time.json"
```

Raw JSON, individual trials, logs, workload inputs, and hashes are under `build/members/final/` on z440. The directory includes the pre-timing checksum replay and timing runner. The elapsed times include validation and warmups. The four runs took **188.318 s** elapsed in total.

| Run | Elapsed s | Child user CPU s | Child system CPU s |
| --- | ---: | ---: | ---: |
| `wall` | 9.003 | 7.743 | 1.192 |
| `checker-wall` | 54.759 | 53.585 | 5.431 |
| `check-time` | 54.452 | 53.441 | 5.305 |
| `emit-time` | 69.226 | 64.934 | 3.877 |
