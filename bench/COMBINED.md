# Combined language benchmark results

These runs compare native TsRT (`rattle`), the same TsRT source compiled with `rustc -O` (`host`), and pinned upstream TSRS (`tsrs`). The [deterministic generator](combined_workloads.py) produces four roughly 256 KiB TypeScript files and a separate 1 MiB mixed file. The focused inputs exercise union assignments and calls, optional interface and inline members, branch narrowing, and inferred and explicit generic calls. The mixed input passes optional union payloads through generic types and functions before narrowing them.

## Revision, binaries, and machine

- Product and harness revision `5f997484dbd30584a5cf4f0f994de5ccf3a7e43e`, after the decoded UTF-16 diagnostic column fix. The phase reports recorded HEAD `2c25fecbbcd5a88c9642dad7a647b6202d79ad94`, which updates only `README.md`.
- Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`, `stage5-installed`, compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`. Built with `--unproved -O3 --whole-program --no-fallback --notes --threads 2`, with zero optimization declines. This build carries no proof.
- Host used `rustc 1.100.1 (20ddd0171 2026-11-25) -O --edition=2021` through `scripts/test-host.sh`.
- TSRS `9551cbe0ec390411cd563b46068ea008ab336dfb`. The checker and emitter adapters were rebuilt offline from its `Cargo.lock` seed `e95bf8cfdc5be791b93993e905290a80a7d79d6c214103154280598fc0425b3f`, using the pinned transitive packages, `opt-level = 3`, fat LTO, one codegen unit, and `mimalloc-safe`.
- z440 ran Linux `7.3.6-17-omarchy` x86-64 on an Intel Xeon E5-2690 v4 @ 2.60 GHz with 64 GiB class RAM and Python `3.14.10`. The `intel_cpufreq` driver used `schedutil` with turbo disabled. The benchmarks ran serially on logical CPU `7`, whose SMT sibling is `21`. No other benchmark ran on that core. The local z440 run incurred no billed compute cost.

SHA-256 values were checked before and after each run, along with the workload hashes.

| Binary | SHA-256 |
| --- | --- |
| `build/rts-o3` | `544cecd2a8a60a4cc5a31b3dcb36488f215e88352ad35226d7311e44b69dcdc2` |
| `build/rts-host` | `3e3809adb32db6ce6f138169a9cd9428954f498f5436ff6b81f0efc07fc0014e` |
| `build/tsrs-check` | `26df8fccf9c879875fad3f9022ce3490f4bee061eeb85c83ba61b4197c44856a` |
| `build/tsrs-emit` | `b874fe08d3529908e9aa70d9c1de78ad496800fe526900c0050d84eb1cc8fe7f` |
| `build/tsrs-scan` | `48a83065416f1ab9ec51bdf9fecf3f34e6026e45cb0f7f0d8098cfd5a66722d4` |
| `build/tsrs-parse` | `cf6117ba23709b4ba993c24ecff86d60e6297d796c2d84f5d3b01535b0fb01b5` |
| `build/tsrs-bind` | `f6e7ed41f87be6b7773766d224836b581ea50ec7eed46e7b4d794f16a6df772e` |

## Correctness gates

These gates ran on the measured binaries. All used the full selected suites.

| Gate | Result |
| --- | --- |
| `tests/differential.py` on each TsRT binary | 30 fixtures, one supported array, and three controlled rejections per engine |
| Keyword, comment, and literal checks | 1,858, 34, and 41 passing cases, respectively |
| Scanner differential and arena check | 25/25, repeated-scan RSS gate passed for all three engines |
| Parser differential | 43/43 valid and 37/37 invalid, including all five workload ASTs |
| Binder differential with `--verify-tsc --bind-time` | 54 TypeScript oracle files, 66/66 valid or checker-only inputs, 24/24 conflicts, 37/37 invalid, including all five workload bind dumps |
| Combined checker differential with `--verify-tsc --check-time` | 42 TypeScript oracle files, 20/20 valid, 22/22 errors, 37/37 syntax-invalid, 12/12 mutations |
| Combined emitter differential with `--emit-time` | 28/28 valid, 20/20 errors, 37/37 syntax-invalid |
| Legacy and structural checker differential with `--verify-tsc --check-time` | Each passed 40 TypeScript oracle files, 14/14 valid, 21/21 errors, 37/37 syntax-invalid, 12/12 mutations |
| Legacy and structural emitter differential with `--emit-time` | Each passed 23/23 valid, 15/15 errors, 37/37 syntax-invalid |

BOM controls compared first-line and later-line diagnostics, including multibyte comments, against TypeScript 7.1.2. Scanner, AST, binder, and checker spans remained exact against TSRS in raw bytes. Invalid UTF-8 was rejected in all compiler adapters and a second BOM was rejected in TsRT modes.

All five clean workloads agreed with pinned TypeScript 7.1.2 on exit and JS. On each mutated workload the last result annotation was changed to `boolean`, and all three engines reported one `TS2322` at column 7 with exit 2. They matched the TypeScript JS bytes on the emit-on-error path. Checker dumps include inferred locals inside control-flow branches, union tag 12, and type-parameter tag 13. The full and phase checksums were independently recomputed from dumps or oracle bytes at repeats 1 and 3, then at the measured repeats. Warmups and timed trials validated their respective outputs.

## Measurement method

Each engine ran two warmups and nine rotated trials per input. The repeated measurements process about 4 MiB per process, with 16 repeats for each 256 KiB workload and four for the 1 MiB file. The one-shot numbers use one source file per fresh process and include startup, file read, parse, bind, check, emit, and stdout writes. Peak RSS is the median of the process peaks from the C `wait4` shim.

Check phase time covers checker setup and full source checking on a freshly parsed and bound program. Checker dump observation and checksumming are outside that timer. Emit phase time covers transform and print after semantic checking and excludes checksumming, parsing, binding, checking, and file I/O. The supplementary checker wall run includes parse, bind, check, and observed-row checksum work. TypeScript supplies the independent oracle outside the timers. The fixture programs and their JS were compiled only.

TSRS adapters use a small synthetic library and their upstream parse, bind, checker, transform, and printer APIs. TsRT uses its narrow ASCII-oriented language and built-in support without loading a general standard library. The engines perform different internal work. These results apply to the single-file synthetic shared subset and the binaries measured here. In the separate 17-file combined upstream sample, 14 cases were eligible, with two exact matches and twelve controlled unsupported results.

## Results

Figures are medians, with interquartile ranges in parentheses. Phase medians are totals per repeated process. Speedups divide the TSRS median by the engine's median for the same workload and measurement.

| Workload | Input bytes | JS bytes | Repeats | Check rows per pass | Check checksum | Emit checksum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `unions` | 262,351 | 164,585 | 16 | 5,150 | `3203885086550490912` | `4927892931468602368` |
| `optional_members` | 262,548 | 184,594 | 16 | 4,752 | `4040497235118949120` | `5791978050312098416` |
| `flow_narrowing` | 262,424 | 240,613 | 16 | 4,850 | `4796558335614673392` | `17178207176121789696` |
| `generics` | 262,383 | 181,937 | 16 | 4,800 | `10507168049117628448` | `13760630829694326016` |
| `combined_heldout_large` | 1,049,019 | 727,493 | 4 | 13,860 | `2162375925384200200` | `5215978939279325184` |

| Workload | Engine | One-shot wall ms | Peak RSS KiB | Check phase ms | Emit phase ms | Speedup vs TSRS (wall / check / emit) |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `unions` | `tsrs` | 47.880 (1.142) | 17,384 (156) | 352.409 (4.844) | 220.579 (1.229) | 1.00× / 1.00× / 1.00× |
| `unions` | `rattle` | 5.551 (0.162) | 3,184 (0) | 18.021 (0.111) | 11.013 (0.031) | 8.63× / 19.56× / 20.03× |
| `unions` | `host` | 6.262 (0.093) | 4,728 (6) | 21.592 (0.058) | 9.733 (0.070) | 7.65× / 16.32× / 22.66× |
| `optional_members` | `tsrs` | 58.697 (0.898) | 17,552 (108) | 474.202 (5.540) | 252.466 (3.343) | 1.00× / 1.00× / 1.00× |
| `optional_members` | `rattle` | 5.775 (0.058) | 3,184 (0) | 15.777 (0.035) | 13.697 (0.049) | 10.16× / 30.06× / 18.43× |
| `optional_members` | `host` | 6.390 (0.073) | 4,732 (6) | 18.279 (0.046) | 13.242 (0.078) | 9.19× / 25.94× / 19.07× |
| `flow_narrowing` | `tsrs` | 43.876 (0.513) | 16,348 (282) | 232.540 (2.499) | 274.667 (1.742) | 1.00× / 1.00× / 1.00× |
| `flow_narrowing` | `rattle` | 5.869 (0.104) | 3,408 (0) | 16.191 (0.137) | 17.543 (0.165) | 7.48× / 14.36× / 15.66× |
| `flow_narrowing` | `host` | 6.672 (0.089) | 4,732 (0) | 20.889 (0.085) | 16.596 (0.074) | 6.58× / 11.13× / 16.55× |
| `generics` | `tsrs` | 66.272 (0.798) | 18,572 (90) | 601.037 (4.548) | 247.182 (0.542) | 1.00× / 1.00× / 1.00× |
| `generics` | `rattle` | 6.747 (0.135) | 4,080 (0) | 23.456 (0.051) | 12.573 (0.035) | 9.82× / 25.62× / 19.66× |
| `generics` | `host` | 7.303 (0.069) | 5,404 (2) | 27.309 (0.211) | 11.303 (0.029) | 9.07× / 22.01× / 21.87× |
| `combined_heldout_large` | `tsrs` | 239.980 (2.136) | 39,508 (192) | 533.990 (8.309) | 254.036 (3.564) | 1.00× / 1.00× / 1.00× |
| `combined_heldout_large` | `rattle` | 24.059 (0.592) | 12,368 (0) | 27.316 (0.067) | 13.859 (0.132) | 9.97× / 19.55× / 18.33× |
| `combined_heldout_large` | `host` | 25.198 (0.235) | 12,572 (4) | 31.750 (0.155) | 12.639 (0.096) | 9.52× / 16.82× / 20.10× |

### Repeated full checker pipeline

| Workload | Engine | Wall ms | Peak RSS KiB | Speedup vs TSRS |
| --- | --- | ---: | ---: | ---: |
| `unions` | `tsrs` | 468.313 (7.408) | 12,880 (172) | 1.00× |
| `unions` | `rattle` | 50.076 (0.262) | 3,408 (0) | 9.35× |
| `unions` | `host` | 56.959 (0.242) | 4,732 (4) | 8.22× |
| `optional_members` | `tsrs` | 617.780 (6.238) | 13,748 (324) | 1.00× |
| `optional_members` | `rattle` | 50.102 (0.228) | 3,184 (0) | 12.33× |
| `optional_members` | `host` | 55.664 (0.133) | 4,832 (24) | 11.10× |
| `flow_narrowing` | `tsrs` | 354.304 (2.777) | 12,580 (166) | 1.00× |
| `flow_narrowing` | `rattle` | 47.831 (0.158) | 3,184 (0) | 7.41× |
| `flow_narrowing` | `host` | 55.883 (0.175) | 4,980 (6) | 6.34× |
| `generics` | `tsrs` | 745.347 (9.485) | 15,052 (80) | 1.00× |
| `generics` | `rattle` | 62.159 (0.327) | 4,528 (0) | 11.99× |
| `generics` | `host` | 68.445 (0.508) | 5,716 (2) | 10.89× |
| `combined_heldout_large` | `tsrs` | 669.991 (10.080) | 28,564 (146) | 1.00× |
| `combined_heldout_large` | `rattle` | 64.814 (0.534) | 14,160 (0) | 10.34× |
| `combined_heldout_large` | `host` | 74.096 (0.845) | 12,860 (64) | 9.04× |

Across these inputs, native TsRT ran 7.48× to 10.16× as fast as TSRS end to end, 7.41× to 12.33× in the repeated full checker pipeline, 14.36× to 30.06× in the check phase, and 15.66× to 20.03× in the emit phase. The Rust host had the lower isolated emit median on all five inputs.

## Reproduction

Run the four benchmark commands serially on z440 after the correctness gates pass. Set up the pinned TypeScript package with `cd tests && nub ci` if needed. The TSRS build scripts validate the upstream checkout and use the offline cache by default.

```sh
./bench/build-tsrs-checker.sh
./bench/build-tsrs-emitter.sh
./scripts/test-host.sh
THREADS=2 ./scripts/build-o3.sh

out=build/next/final
engines=(--rattle build/rts-o3 --host build/rts-host)
python3 bench/bench_checker.py --suite combined --diff-only --verify-tsc --check-time --cpu 7 --workload-dir "$out/workloads" "${engines[@]}" --tsrs build/tsrs-check --json "$out/checker-gate.json"
python3 bench/bench_emitter.py --suite combined --diff-only --emit-time --cpu 7 --workload-dir "$out/workloads" "${engines[@]}" --tsrs build/tsrs-emit --json "$out/emitter-gate.json"

python3 tests/differential.py --compiler build/rts-o3
for check in keywords comments literals; do
    python3 "tests/test_$check.py" --engine build/rts-o3 --tsrs build/tsrs-scan
done
python3 bench/bench.py --diff-only --arena-check --cpu 7 --tsrs build/tsrs-scan --host build/rts-host --engine rattle-o3=build/rts-o3 --reference tsrs
extra=()
for path in "$out"/workloads/*.ts; do extra+=(--extra-corpus "$path"); done
python3 bench/bench_parser.py --diff-only --cpu 7 "${engines[@]}" --tsrs build/tsrs-parse "${extra[@]}"
python3 bench/bench_binder.py --diff-only --verify-tsc --bind-time --cpu 7 "${engines[@]}" --tsrs build/tsrs-bind "${extra[@]}"
for suite in legacy structural; do
    python3 bench/bench_checker.py --suite "$suite" --diff-only --verify-tsc --check-time --cpu 7 "${engines[@]}" --tsrs build/tsrs-check
    python3 bench/bench_emitter.py --suite "$suite" --diff-only --emit-time --cpu 7 "${engines[@]}" --tsrs build/tsrs-emit
done

common=(--suite combined --bench-only --cpu 7 --warmups 2 --trials 9 --target-mib 4 --workload-dir "$out/workloads" "${engines[@]}" --reference tsrs)
python3 bench/bench_emitter.py "${common[@]}" --tsrs build/tsrs-emit --mode wall --json "$out/wall.json"
python3 bench/bench_checker.py "${common[@]}" --tsrs build/tsrs-check --json "$out/checker-wall.json"
python3 bench/bench_checker.py "${common[@]}" --tsrs build/tsrs-check --check-time --json "$out/check-time.json"
python3 bench/bench_emitter.py "${common[@]}" --tsrs build/tsrs-emit --mode emit-time --json "$out/emit-time.json"
```

Raw JSON, individual trials, logs, workload inputs, and hashes are under `build/next/final/` on z440. The elapsed times below include each harness's validation and warmups. The four runs took **170.336 s** elapsed in total.

| Run | Elapsed s | Child user CPU s | Child system CPU s |
| --- | ---: | ---: | ---: |
| `wall` | 8.391 | 7.341 | 0.986 |
| `checker-wall` | 48.970 | 49.011 | 4.247 |
| `check-time` | 49.030 | 49.013 | 4.230 |
| `emit-time` | 63.526 | 60.404 | 2.752 |
