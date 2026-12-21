# TSRS public benchmarks

Inventory checked on 2026-12-20. The first targets for an eligible TsRT comparison are the two Microsoft projects below. They require zero project dependency installs. TsRT's project CLI now discovers their complete sets of inputs. Full checking remains blocked by unsupported language features.

## Versions and sources

| Reference | Revision and role |
| --- | --- |
| Local TSRS comparator | `oxc-project/tsrs` at [9551cbe0](https://github.com/oxc-project/tsrs/commit/9551cbe0ec390411cd563b46068ea008ab336dfb), Apache-2.0. Its Rust CLI package is 7.1.0 and ports TypeScript 7.1.2 at `715a8bf8d11b6ffac48be74167ea8caefa09e7a7`. Local timings use the pinned native release profile. |
| Latest published package | [tsrs 7.1.0](https://www.npmjs.com/package/tsrs/v/7.1.0), [release tag](https://github.com/oxc-project/tsrs/releases/tag/v7.1.0) at `a65767fabed748f84e7293abfa4c853a02f560be`, 2026-12-18. It targets the same TypeScript 7.1.2 reference. |
| Public main on 2026-12-20 | [6afe1493](https://github.com/oxc-project/tsrs/commit/6afe14935b68a2d61e71cbeb7307605a4590d003), 15:51 UTC. It replaced CodSpeed with Seabed. Project and publication JSON are byte-identical to the local pin. [Successful main benchmark CI](https://github.com/oxc-project/tsrs/actions/runs/50647001041) ran the four Seabed jobs. |
| Historical publication | [2026-10-28 chart and results](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/RESULTS.md), [numeric source](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/publication.json). Measures `@tsrs/darwin-arm64@0.20.1-ts7.1.0-beta` and TypeScript 7.1.0-beta on a 14-core M3 Max, 36 GiB class RAM. The chart and generated compiler section reproduce at renderer commit `77d3cddb44540734abc33a42ccca4d3f33bee527`. The current Markdown appends a separately maintained lint section, so the complete-file check reports a Markdown difference. |
| Independent reference | Microsoft's [TypeScript 7.1.2](https://github.com/microsoft/TypeScript/tree/715a8bf8d11b6ffac48be74167ea8caefa09e7a7), Apache-2.0. Used outside the timers for file lists, diagnostics and exit status. |

The primary definitions are upstream's [benchmark guide](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/README.md), [project catalog](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/projects.json), and [active benchmark workflow](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/.github/workflows/benchmark.yml). The guide also names older workflows. Use the workflow present at the relevant pin for CI commands and settings.

## Compiler measurements

| Public method | Work and result | Current feasibility |
| --- | --- | --- |
| Release chart | A fresh process in the selected project runs `-p <project> --noEmit --incremental false --pretty false`. Modes are default and `--fast`, both with the default checker count. Historical results take median wall time and process peak RSS over ten rotated TSRS runs per mode and five TypeScript runs after preflight. Preflight compares file, position and diagnostic code. | Two dependency-free project inputs run locally. Local CPU-7 affinity and wait4 measurements differ from the historical all-core Hyperfine 2 run. |
| CLI `run` and Actions publication | Same full check with `--checkers 4`, `TSRS_FAST=1`, eight workers in CI, three warmups and ten trials. Hyperfine 2 records wall time, process peak RSS, retired instructions and exit status. The compile report uses per-case means. At both inspected pins the active Actions workflow builds TSRS with plain locked Cargo release and compares TypeScript next and 7.0.2. The guide still describes the older PGO + BOLT publication workflow. | Counted local CLI reproduction needs Hyperfine 2 and hardware counters. The complete CI build, resource policy and matrix remain unmeasured here. |
| PR CLI `wallclock.mjs` check and incremental | Same project and fast preset. Check runs disable incremental. Incremental runs use `--incremental true --tsBuildInfoFile <fresh file>` and verify output exists. After preflight, ten alternating pairs run at default count and with `--singleThreaded`; reports wall medians, default peak RSS, single-thread instructions, and exact diagnostics and status. | Requires project and incremental support, paired release builds, and Hyperfine hardware counters. The public check case overlaps the release workload but uses a distinct method. [Example PR result](https://github.com/oxc-project/tsrs/pull/1439#issuecomment-7889662646) |
| CodSpeed at `9551cbe0` | `Compiler-Unions`, `xstate-main`, `webpack`, `drizzle-orm`. `compiler` captures the filesystem first, then measures fresh compilation from recorded responses with `--fast --singleThreaded` and `RAYON_NUM_THREADS=1`. It asserts exact capture/replay output and status outside the measured region. Disk-backed `compiler_default` uses adaptive fast mode in a fresh process for memory and optional wall time. Neither includes emission. | CLI wall time cannot stand in for the marked in-process region. Capture/replay and instrumentation require their own drivers. |
| Seabed at `6afe1493` | Same four cases and snapshot boundary, run in Criterion test mode. Seabed reports marked-region instructions and estimated cycles from `inscount` and Valgrind. The migration PR published results without a base at the time. | Requires an equivalent replay entry point and matching instrumentation. [HEAD guide](https://github.com/oxc-project/tsrs/blob/6afe14935b68a2d61e71cbeb7307605a4590d003/bench/README.md#seabed) · [First PR report](https://github.com/oxc-project/tsrs/pull/1439#issuecomment-7889711711) |
| Specialized CLI commands | `compare` measures external compilers with thread matrices and preflight file and error counts. `watch` measures initial and rebuild wall time plus 50 ms RSS sampling, with a source edit restored afterward. `count` wraps an exact supplied command for instructions and RSS. `history`, `regressions`, `merge`, and `render` process results. | `compare` and `watch` have their own flags and need distinct parity tests. Generic wrappers and report processing add no project inputs. [Specialized runners](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/special.mjs) |

The two Microsoft scenarios also define their own `--outdir` methods. TSRS's public methods use their pinned inputs and project paths with TSRS's flags above. Because these cases use `--noEmit`, correct runs produce no JavaScript. Any separate emit comparison needs a manifest of every emitted file and content hash plus diagnostic and status parity. TsRT's [Members](MEMBERS.md), [Combined](COMBINED.md), and other existing phase comparisons use TsRT-generated workloads and lower-level TSRS adapters with separate contracts. [Microsoft scenarios and solution inputs](https://github.com/microsoft/typescript-benchmarking/tree/41f652ab2df5077b1115f73eaeefc2fe9f674132/cases)

## Other public performance work

- **Lint plus type check publication.** VS Code `1.145.2`, Outline `v1.12.0`, Vue core `v3.5.45`. Rule sets have 7, 23 or 59 type-aware rules. Four-, eight- and sixteen-core settings report wall, total CPU and peak memory of all processes through cgroup v2. Publication used TSRS `0.24.0-ts7.1.0-beta`. Later releases check the files Oxlint lints in the combined mode. Reproducing the published behavior needs pinned tools, generated inputs, and a lint protocol and matching rule findings. [Results, preflight and commands](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/lint-typecheck/RESULTS.md)
- **PR lint helper and VS Code profiles.** CI reuses `webpack`, `drizzle-orm`, and `xstate-main` in default and fast helper modes. The fixture asks for lint findings. The script compares normalized diagnostics, runs five alternating pairs, and records wall time, instructions and peak RSS. The October VS Code tables additionally exercise the full Oxlint command, helper lifecycle, worker scaling and phase/per-rule probes on a pinned payload. These require the Oxlint protocol and equivalent rules. [CI script](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/lint.mjs) · [VS Code publications](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/RESULTS.md#type-aware-linting-on-vs-code-local-2026-10-15)
- **Sync Node API microbenchmark.** Public `npm run node -- test/sync/ast.bench.ts` from `npm/tsrs` measures local factory nodes and remote AST traversal with Tinybench. It checks traversal results and requires the same AST and sync APIs on both sides. [Source and variants](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/npm/tsrs/test/sync/ast.bench.ts)
- **Wasm public study.** The cold and warm Node `tsc()` calls use four catalog projects, `xstate-main`, `webpack`, `Compiler`, and `Compiler-Unions`. The report measures wall, linear memory, process RSS and native instruction counts. A TsRT comparison needs an equivalent WASI/Node host and full result parity. The published ts-rust run reports different webpack diagnostic counts. [Results and exact invocation](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/notes/wasm-build.md#speed-and-memory)
- **Related verification and research.** `tsrs_determinism` compares ordered diagnostics and exit codes across checker settings for the catalog projects and regression fixtures as a correctness gate. `notes/perf-*.md` reports individual optimization experiments, including workloads described only as private. The release PGO recipes train with public conformance, fourslash, xstate and webpack. [CI gate](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/.github/workflows/ci.yml) · [Upstream performance notes](https://github.com/oxc-project/tsrs/tree/9551cbe0ec390411cd563b46068ea008ab336dfb/notes) · [PGO script](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/.github/scripts/pgo-train.sh)

## Project inventory

There are 22 unique project roots in the catalog across 20 repositories. The October release published 19, with the historical expected counts below. The same project can appear under multiple measurement methods. The two Next entries share a checkout and have distinct tsconfig roots. Preparation commands and all overlay bytes are pinned in the catalog and its adjacent directory. Every row besides the Microsoft cases declares a dependency setup command. This batch ran only the Microsoft cases, with their full unmodified trees. No TypeScript or JavaScript from any workload was executed.

| Project | Pinned input | `-p` relative to input root | Historical diagnostics | Overlay | Repository license |
| --- | --- | --- | ---: | --- | --- |
| `vscode` | [microsoft/vscode @ 9cf0128b](https://github.com/microsoft/vscode/tree/9cf0128b9822dcd8a533f08ef7312956a4390301) | `src` | 371 |  | [MIT](https://github.com/microsoft/vscode/blob/9cf0128b9822dcd8a533f08ef7312956a4390301/LICENSE.txt) |
| `xstate-main` | [statelyai/xstate @ fbee62e7](https://github.com/statelyai/xstate/tree/fbee62e7c1586315ed478c2fedf530d7e0ff5a3e) | `.` | 0 |  | [MIT](https://github.com/statelyai/xstate/blob/fbee62e7c1586315ed478c2fedf530d7e0ff5a3e/LICENSE) |
| `webpack` | [webpack/webpack @ b54c5e2a](https://github.com/webpack/webpack/tree/b54c5e2aa26dd0267bc904d45402f811f100186c) | `.` | 840 |  | [MIT](https://github.com/webpack/webpack/blob/b54c5e2aa26dd0267bc904d45402f811f100186c/LICENSE) |
| `mui-docs` | [mui/material-ui @ 67801955](https://github.com/mui/material-ui/tree/6780195595c12252a130aa5ae5c5bd461229c6b7) | `docs` | 0 |  | [MIT](https://github.com/mui/material-ui/blob/6780195595c12252a130aa5ae5c5bd461229c6b7/LICENSE) |
| `Compiler` | [microsoft/typescript-benchmarking @ 41f652ab](https://github.com/microsoft/typescript-benchmarking/tree/41f652ab2df5077b1115f73eaeefc2fe9f674132/cases/solutions/Compiler) | `.` | 43 |  | [MIT](https://github.com/microsoft/typescript-benchmarking/blob/41f652ab2df5077b1115f73eaeefc2fe9f674132/LICENSE) |
| `Compiler-Unions` | [microsoft/typescript-benchmarking @ 41f652ab](https://github.com/microsoft/typescript-benchmarking/tree/41f652ab2df5077b1115f73eaeefc2fe9f674132/cases/solutions/Compiler-Unions) | `tsconfig.json` | 41 |  | [MIT](https://github.com/microsoft/typescript-benchmarking/blob/41f652ab2df5077b1115f73eaeefc2fe9f674132/LICENSE) |
| `cal-diy` | [calcom/cal.diy @ 54343aa6](https://github.com/calcom/cal.diy/tree/54343aa685ae8f33159d2f485ec4a57bad5c574a) | `apps/web` | 136 | yes | [MIT](https://github.com/calcom/cal.diy/blob/54343aa685ae8f33159d2f485ec4a57bad5c574a/LICENSE) |
| `formbricks-web` | [formbricks/formbricks @ ec45c28e](https://github.com/formbricks/formbricks/tree/ec45c28e4d20bd9daf3191c991b67981aabf5db8) | `apps/web/tsconfig.typecheck.json` | 0 | yes | [AGPL-3.0 with exceptions](https://github.com/formbricks/formbricks/blob/ec45c28e4d20bd9daf3191c991b67981aabf5db8/LICENSE) |
| `supabase-studio` | [supabase/supabase @ 12afe399](https://github.com/supabase/supabase/tree/12afe399995143a2cc699eabbbd29596f4e64945) | `apps/studio` | 9 |  | [Apache-2.0](https://github.com/supabase/supabase/blob/12afe399995143a2cc699eabbbd29596f4e64945/LICENSE) |
| `t3code-server` | [pingdotgg/t3code @ 9bd1d800](https://github.com/pingdotgg/t3code/tree/9bd1d8009a6b7c50f9dd9458e2bf27d481ff3b43) | `apps/server` | 6 |  | [MIT](https://github.com/pingdotgg/t3code/blob/9bd1d8009a6b7c50f9dd9458e2bf27d481ff3b43/LICENSE) |
| `mikro-orm` | [mikro-orm/mikro-orm @ 97fb2318](https://github.com/mikro-orm/mikro-orm/tree/97fb2318067eae37ef52da57e2975eb7539ed729) | `tests` | 11 |  | [MIT](https://github.com/mikro-orm/mikro-orm/blob/97fb2318067eae37ef52da57e2975eb7539ed729/LICENSE) |
| `next-packages-next` | [vercel/next.js @ fa8dcf34](https://github.com/vercel/next.js/tree/fa8dcf34f1629dacc62f1952ee8a66a2439781a5) | `packages/next` | 3 |  | [MIT](https://github.com/vercel/next.js/blob/fa8dcf34f1629dacc62f1952ee8a66a2439781a5/license.md) |
| `next-root` | [vercel/next.js @ fa8dcf34](https://github.com/vercel/next.js/tree/fa8dcf34f1629dacc62f1952ee8a66a2439781a5) | `.` | 4 |  | [MIT](https://github.com/vercel/next.js/blob/fa8dcf34f1629dacc62f1952ee8a66a2439781a5/license.md) |
| `storybook` | [storybookjs/storybook @ 48dfcc6b](https://github.com/storybookjs/storybook/tree/48dfcc6becd3ab813b9d1de7966ef7fd9c8c9bc0) | `scripts` | 94 |  | [MIT](https://github.com/storybookjs/storybook/blob/48dfcc6becd3ab813b9d1de7966ef7fd9c8c9bc0/LICENSE) |
| `nuxt` | [nuxt/nuxt @ 85b8d54f](https://github.com/nuxt/nuxt/tree/85b8d54f6ce49f4d0f199e90513b1e5d5fa22196) | `.` | 1 |  | [MIT](https://github.com/nuxt/nuxt/blob/85b8d54f6ce49f4d0f199e90513b1e5d5fa22196/LICENSE) |
| `playwright` | [microsoft/playwright @ d469960f](https://github.com/microsoft/playwright/tree/d469960fdfc461e2d5795a3fa48a58a52a91ecaf) | `.` | 0 |  | [Apache-2.0](https://github.com/microsoft/playwright/blob/d469960fdfc461e2d5795a3fa48a58a52a91ecaf/LICENSE) |
| `drizzle-orm` | [drizzle-team/drizzle-orm @ 15454dbe](https://github.com/drizzle-team/drizzle-orm/tree/15454dbe49d827c6081f3d0231e2e7985e517295) | `drizzle-orm/tsconfig.build.json` | 32 | yes | [Apache-2.0](https://github.com/drizzle-team/drizzle-orm/blob/15454dbe49d827c6081f3d0231e2e7985e517295/LICENSE) |
| `typeorm` | [typeorm/typeorm @ fe923942](https://github.com/typeorm/typeorm/tree/fe92394287516feeada6e9c308ebe22deca2458e) | `packages/typeorm` | 31 | yes | [MIT](https://github.com/typeorm/typeorm/blob/fe92394287516feeada6e9c308ebe22deca2458e/LICENSE) |
| `date-fns` | [date-fns/date-fns @ 717ce0a8](https://github.com/date-fns/date-fns/tree/717ce0a807ea4c6b540d015b5c408723175b2838) | `pkgs/core` | 0 | yes | [MIT (core)](https://github.com/date-fns/date-fns/blob/717ce0a807ea4c6b540d015b5c408723175b2838/pkgs/core/package.json) |
| `opencode-core` | [anomalyco/opencode @ d1d46b90](https://github.com/anomalyco/opencode/tree/d1d46b906865e626e0371c26d9d9d0917a65c847) | `packages/core` |  | yes | [MIT](https://github.com/anomalyco/opencode/blob/d1d46b906865e626e0371c26d9d9d0917a65c847/LICENSE) |
| `lobehub` | [lobehub/lobehub @ 06fb3c2f](https://github.com/lobehub/lobehub/tree/06fb3c2fe68f912f3c32f3d9a6d69b7d16cb0ea2) | `tsconfig.type-check.json` |  | yes | [LobeHub Community License](https://github.com/lobehub/lobehub/blob/06fb3c2fe68f912f3c32f3d9a6d69b7d16cb0ea2/LICENSE) |
| `sentry` | [getsentry/sentry @ 8dd7ca92](https://github.com/getsentry/sentry/tree/8dd7ca92a1d8dc717eacb352d04ed38a68d91d42) | `.` |  |  | [FSL-1.1-Apache-2.0](https://github.com/getsentry/sentry/blob/8dd7ca92a1d8dc717eacb352d04ed38a68d91d42/LICENSE.md) |

## Upstream commands

These are upstream method definitions. Commands that call `prepare` on external projects use the setup scripts in the pinned catalog. The two Microsoft cases use archive-only preparation in the local reproduction below.

```sh
# At TSRS 9551cbe0, read the selected project paths and pins.
node bench/bench.mjs plan --projects all

# October publication inputs and measured package versions.
projects=$(jq -r '.projects | map(.name) | join(",")' bench/publication.json)
node bench/bench.mjs release --projects "$projects" \
  --typescript-version 7.1.0-beta --tsrs-version 0.20.1-ts7.1.0-beta

# Current fixed-checker CLI method on one published project.
cargo build --release --locked -p tsrs_cli
node bench/bench.mjs run --projects Compiler-Unions --typescript-versions 7.0.2 \
  --tsrs target/release/tsrs --checkers 4 --workers 8 --runs 10 --warmup 3

# CI PR check or fresh incremental comparison.
node bench/wallclock.mjs measure --project Compiler-Unions --mode check \
  --base /path/to/tsrs-base --head /path/to/tsrs-head --out /path/to/run.json
node bench/wallclock.mjs measure --project Compiler-Unions --mode incremental \
  --base /path/to/tsrs-base --head /path/to/tsrs-head --out /path/to/incremental.json

# Specialized methods.
TSRS_FAST=1 node bench/bench.mjs count --output-dir /tmp/count -- \
  /path/to/tsrs -p /path/to/project --singleThreaded --noEmit
node bench/bench.mjs compare --tsrs target/release/tsrs --bun /path/to/bun \
  --projects vscode --threads default,4,8 --reps 20
node bench/bench.mjs watch --tsrs target/release/tsrs --project vscode

# CodSpeed at 9551cbe0. Cargo CodSpeed is a separate tool from TSRS.
node bench/bench.mjs prepare --projects Compiler-Unions
cargo codspeed build -p tsrs_bench --bench compiler --features codspeed --profile release --locked -m simulation
RAYON_NUM_THREADS=1 TSRS_BENCH_PROJECT=Compiler-Unions \
  cargo codspeed run -p tsrs_bench --bench compiler -m simulation

# Seabed local capture and replay check at 6afe1493.
node bench/bench.mjs prepare --projects Compiler-Unions
RAYON_NUM_THREADS=1 TSRS_BENCH_PROJECT=Compiler-Unions \
  cargo bench -p tsrs_bench --bench compiler --features seabed --locked -- --test
# Seabed's Linux tools call the built executable with --test --exact compiler/Compiler-Unions.
```

[Release, local CLI, watch and count methods](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/README.md) · [PR CLI flags](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/wallclock.mjs) · [HEAD Seabed commands](https://github.com/oxc-project/tsrs/blob/6afe14935b68a2d61e71cbeb7307605a4590d003/bench/README.md#seabed)

## Local baseline and parity gate

`Compiler` loads 40 project source files and 13 standard library files. `Compiler-Unions` loads 35 project source files and the same libraries. The compiler must honor the project graph, including triple-slash file references, ES2015 libraries and loose null checks. `Compiler` also extends `tsconfig-base.json`. Both projects use TypeScript namespaces. The exact public TsRT CLI calls at `ccc165a` return exit 1 and print usage. Both unchanged `core.ts` inputs return `4:11 unsupported: expected ;` on the first namespace. A language-only reproducer is `printf 'namespace ts {}\n' > namespace.ts` followed by `rts-o3 namespace.ts`. It returns 1 with `1:11 unsupported: expected ;`; TypeScript 7.1.2 with `--ignoreConfig --noEmit --pretty false` returns 0.

The local baseline uses TSRS's version-pinned native CLI, the same project bytes and options as the release command, and compares file lists, status, and every diagnostic's file, line, column and code with independent TypeScript 7.1.2. The gate checks library paths by their canonical bundled names. The checked standard library bytes were also identical between the TSRS source and installed TypeScript package. Timed runs verify that each mode's raw stdout, stderr and status match its warmup. The harness keeps the entire upstream project tree, verifies its manifest before and after timing, and retains per-trial logs and binary SHA-256 values.

### Local commands

Run from the TsRT root on z440, with the installed Cargo, compiler and TypeScript 7.1.2 toolchains. Use a fresh results directory for each replay. The TSRS `Cargo.lock` SHA-256 is `e95bf8cfdc5be791b93993e905290a80a7d79d6c214103154280598fc0425b3f`. The one cache miss on z440 was `regress 0.12.0`, resolved from the official crate archive against that lock before the offline build. Use a Cargo cache populated with the exact lock when reproducing the build.

```sh
out="$PWD/build/overnight-20261220/bench"
mkdir -p "$out/.work/suite" "$out/microsoft-repo"
git init -q "$out/microsoft-repo"
git -C "$out/microsoft-repo" -c core.hooksPath=/dev/null fetch --no-tags --depth=1 \
  https://github.com/microsoft/typescript-benchmarking.git 41f652ab2df5077b1115f73eaeefc2fe9f674132
test "$(git -C "$out/microsoft-repo" rev-parse FETCH_HEAD)" = 41f652ab2df5077b1115f73eaeefc2fe9f674132
git -C "$out/microsoft-repo" archive FETCH_HEAD | tar -x -C "$out/.work/suite"

test "$(git -C .tools/tsrs rev-parse HEAD)" = 9551cbe0ec390411cd563b46068ea008ab336dfb
CARGO_INCREMENTAL=0 CARGO_TARGET_DIR="$out/target-9551cbe0" TSRS_TS_VERSION=7.1.2 \
  taskset -c 4-6 cargo build --manifest-path .tools/tsrs/Cargo.toml --offline --locked --release -j 3 -p tsrs_cli
cp "$out/target-9551cbe0/release/tsrs" "$out/tsrs-9551cbe0-release"
cc -std=c11 -O2 -Wall -Wextra -Werror bench/rusage_shim.c -o "$out/bench-rusage"
tsc=$(find tests/node_modules/.store -path '*linux-x64*/lib/tsc' -type f -print -quit)
flock "$out/cpu7.lock" taskset -c 7 python3 bench/tsrs_public.py \
  --suite "$out/.work/suite" --tsrs "$out/tsrs-9551cbe0-release" --tsc "$tsc" \
  --tsrt "$out/preserved/e8a1917-ccc165a/rts-o3" --shim "$out/bench-rusage" --out "$out/replay"
```

The measured TsRT build metadata records Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56` stage5-installed with `--unproved -O3 --whole-program --no-fallback --notes --threads 2`. Build the same product revision through `THREADS=2 ./scripts/build-o3.sh` in an isolated source snapshot if the preserved artifact is unavailable.

### z440 results for TSRS `9551cbe0`

Each project ran default mode and `--fast`, with one untimed compiler warmup per mode and ten measured trials per mode. Trial one started with default mode, and subsequent trials alternated which mode ran first. Every sample started a fresh process. The `wait4` launcher measured wall time from fork through exit and process peak RSS. The commands passed no checker or worker override and used no incremental build info. All runs stayed on logical CPU 7. The Xeon E5-2690 v4 machine used Linux 7.3.6-17-omarchy, `intel_cpufreq` with `schedutil`, and turbo disabled. The run cost no billed compute.

TSRS default, TSRS fast and TypeScript 7.1.2 had byte-identical diagnostic stdout per project and empty stderr in preflight. All 40 timed trials reproduced their outputs and returned exit 2. File sets matched in the separate file-list runs. No TsRT invocation entered a timing trial.

| Project | Files | Diagnostics | Mode | Median wall ms | IQR ms | Wall range ms | Median peak RSS KiB |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| Compiler | 53 | 43 | default | 592.16 | 44.80 | 569.18 to 711.86 | 69,306 |
| Compiler | 53 | 43 | fast | 609.24 | 16.99 | 570.69 to 660.44 | 69,534 |
| Compiler-Unions | 48 | 41 | default | 841.86 | 29.64 | 800.86 to 864.84 | 73,198 |
| Compiler-Unions | 48 | 41 | fast | 818.28 | 22.24 | 797.47 to 852.94 | 74,228 |

The first run started at 19:00:40 UTC and took 37.39 seconds including preflight and hashing. Its SMT sibling, CPU 21, recorded 34 busy ticks at 100 Hz across timed intervals, with a maximum of five ticks in any sample. Raw samples are under `build/overnight-20261220/bench/baseline-9551cbe0/`. These are pinned, single-core CLI wall and RSS baselines. They use no PGO, BOLT, or retired-instruction counters and their values cannot be compared directly with the historical Mac chart or the replay-based CI results.

| Artifact | SHA-256 |
| --- | --- |
| TSRS CLI, Rust 1.100.1, opt-level 3, fat LTO, one codegen unit | `374c37b68ef1592f5df701c9c4c21cd768c788c94460dad15ca83ee3b8b929f0` |
| Native TypeScript 7.1.2 oracle | `f76823e3c40a8aa7536129bb806afdc6d5c4ecde6d59cf5f275940ad5bc9176f` |
| Native TsRT `e8a1917` / `ccc165a` | `9714739c194ef6aa67986c7619dfd02f78404efb5dc9a31b75281ea517886c3d` |
| Compiler workload manifest, 44 files and 5,288,826 bytes | `f236735c582ceebbc2f319a03204c3c1206d9d2deeeb08b4b93a32da79290e78` |
| Compiler-Unions workload manifest, 41 files and 10,506,245 bytes | `bf8d63d0713ce2ce0f33a2f5700205cc416ee38d9c3c8acb4ba14b8162a47d87` |
| Compiler diagnostic stdout | `5b7dffb7dcdf7c1601bda4dc9dd6b5878f1922fa9c52ee3c1a3db595c807b84a` |
| Compiler-Unions diagnostic stdout | `45bcd93eff91f4c23e6903abdbfc261ce86054721058778157cc423af4501120` |

The second full run took 36.21 seconds with ten sibling busy ticks total and at most two per sample. It passed the same file, output and status checks. Its raw data is under `build/overnight-20261220/bench/baseline-9551cbe0-replay/`. Both runs retain all trials.

| Project | Mode | Median wall ms | IQR ms | Wall range ms | Median peak RSS KiB |
| --- | --- | ---: | ---: | ---: | ---: |
| Compiler | default | 566.80 | 34.90 | 556.06 to 610.35 | 69,362 |
| Compiler | fast | 571.55 | 26.43 | 553.45 to 610.86 | 69,702 |
| Compiler-Unions | default | 821.51 | 18.86 | 806.99 to 862.80 | 73,370 |
| Compiler-Unions | fast | 805.67 | 19.95 | 790.06 to 840.88 | 74,034 |

## Project discovery checkpoint

The native TsRT project CLI accepts the original project arguments. With `TSRT_LIB_DIR` pointing to the verified TypeScript 7.1.2 declaration inputs, `--listFilesOnly` discovers 40 and 35 sources in the same order as TypeScript, plus all 13 standard library files with matching content hashes. The full lists match TSRS `9551cbe0` exactly after mapping its bundled library URLs to the actual paths. Independent TypeScript 7.1.2 uses a different library order. The listing verifies resolution and the order of loaded inputs. It does not record how the checker uses the declarations.

For a compilation run, remove only `--listFilesOnly` from the discovery command. At `9693f4ae4916`, both optimized Stage5 and rustc builds match pinned TSRS on the full ASTs of all 75 project source occurrences and all 13 standard library files. Both unchanged project checks return exit 1. Compiler stops at `types.ts:1733:17` on a recursive `JsxAttributeLike` type argument. Compiler-Unions stops at `types.ts:628:77` at the checker’s type nesting limit. Both references return exit 2 with 43 and 41 respective diagnostics. Whole-project TsRT timing still requires matching checker output and status.

```sh
TSRT_LIB_DIR="$PWD/.tools/tsrs/crates/tsrs_vfs/libs" build/rts-o3 \
  -p /path/to/suite/cases/solutions/Compiler --noEmit --incremental false --pretty false --listFilesOnly
python3 tests/test_project.py --compiler build/rts-o3
```

### Repeatable eligibility check

The eligibility runner uses the original project commands and verifies the upstream tree hashes. It checks ordered file lists against pinned TSRS, the source order and library content against independent TypeScript, and the complete diagnostic output and exit status. It records TypeScript's effective options and the exact TsRT invocation. For each resolved input it captures the native AST or first error and compares the full AST with pinned TSRS. The file report counts a parse only if the CLI succeeds and reaches the file's actual end. It reports AST differences separately. A failure before binding identifies zero libraries consumed by the checker, even when discovery verified all 13 files.

```sh
out="$PWD/build/overnight-20261220/bench"
python3 bench/tsrs_public_eligibility.py --suite "$out/.work/suite" \
  --tsrt /path/to/optimized/rts-o3 --tsc "$(cat "$out/tsc-native.path")" \
  --tsrs "$out/tsrs-9551cbe0-release" --tsrs-parser "$out/preserved/e8a1917-ccc165a/tsrs-parse" \
  --libraries .tools/tsrs/crates/tsrs_vfs/libs --out "$out/eligibility-new"
```

Use a fresh output directory for each build. Read `run.json`, `source-parse.tsv` and `lib-parse.tsv` for counts, exact positions and source excerpts. The command performs no timing. Its exit status reports whether it completed the inspection. The per-project record reports graph and output parity.

## Candidate order after the catalog survey

The survey read the exact root configs and reachable relative config parents for all 22 catalog rows. It applied TSRS overlays as input data, verified 20 distinct pinned Git trees, and checked sampled source blobs against their Git object IDs. The initial 71 probes included 69 TypeScript files and two JavaScript files read as data. On a later source-only recheck of the 20 cases with incomplete offline project graphs, seven of 63 pinned TypeScript samples matched the complete TSRS AST. The two Microsoft projects are the complete offline inputs. No dependency installations, lifecycle hooks or workload scripts ran. Sample probes establish syntax barriers in real inputs. An individual sample can fall outside the configured program, and a passing sample does not establish project eligibility. Raw inventories and probe hashes are under `build/overnight-20261220/bench/survey/`.

The times and RSS in the table are the upstream October release chart's fast-preset medians on the M3 Max. They use the historical TSRS beta package. Compiler file counts include libraries and come from the verified complete graph. The three other counts describe pinned source files below the selected roots and configured exclusion filters, before resolving package declarations and generated inputs. [Historical chart data](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/bench/publication.json)

| Priority | Candidate | Sizing evidence | Historical fast wall / RSS / diagnostics | First missing work |
| ---: | --- | --- | --- | --- |
| 1 | Compiler-Unions | 35 project sources and 13 libraries | 119 ms / 81 MiB / 41 | Smaller dependency-free graph. One config, explicit roots and no `noUnusedLocals`. Remaining work includes deeper recursive types and complete diagnostics. |
| 2 | Compiler | 40 project sources and 13 libraries | 91 ms / 75 MiB / 43 | Same preparation advantage, with a recursive generic type argument and diagnostic requirements. Its configuration also enables `noUnusedLocals`. |
| 3 | xstate-main | 234 TS and 15 TSX after excluding examples and templates | 143 ms / 246 MiB / 0 | NodeNext, `vitest/globals`, ESM and the remaining JSX. The original workspace has preinstall and postinstall hooks. The project needs an audited equivalent installed graph before an independent run. |
| 4 | drizzle-orm | 448 TS in the declared `drizzle-orm/src` root | 173 ms / 525 MiB / 32 | The catalog preparation suppresses lifecycle scripts. Needs module resolution and path aliases, generic conditional/mapped types and imported database-driver declarations. |
| 5 | storybook | 180 TS and 10 JS in the declared scripts directory | 200 ms / 469 MiB / 94 | Relatively small root, with ESM, `checkJs`, Node types and the custom `code` resolver condition. Its root workspace declares a postinstall hook. The catalog install skips scripts. |

The rest of the catalog adds setup or language requirements at the current stage.

- **date-fns, opencode-core and t3code-server** have mostly TypeScript roots. date-fns resolves a workspace config and checks against built references for tz, utc and docs. Opencode and T3 Code require Bun or Node types plus modern package/module options. The Opencode and server tree prefixes contain 1,042 and 1,326 typed files respectively.
- **webpack** enables `allowJs` and `checkJs`, names Node types, includes JSON schemas and checks CommonJS and ESM configuration files. Its own package link is part of preparation. The historical compile reports 840 diagnostics. The low count of `.ts` files hides the JavaScript work.
- **mikro-orm and typeorm** bring database packages, declarations and decorators. MikroORM's test config also expands workspace package roots and Vitest globals. TypeORM inherits a package-supplied Node 20 config.
- **vscode, mui-docs, cal-diy, formbricks-web, supabase-studio, both Next cases, nuxt, playwright, lobehub and sentry** need large module graphs, JS or JSX inputs in much of the group, or generated type/build inputs. The pinned configs confirm root-specific aliases, explicit type packages, JSON resolution, or project references. Several need framework, package, or workspace setup in addition to the compiler support. The exact revisions and overlays are in the project inventory above.

The source-only Microsoft benchmark checkout also names independent `tsc-startup`, `tsgo-startup`, `ts-pre-modules` and `strada-compiler` scenarios. The startup cases run version commands. The other compiler cases require generated inputs and have their own emit flags. The two Microsoft compiler solutions in the TSRS catalog are present directly in the pinned input repository. No smaller complete compile with the TSRS public contract emerged from the survey. [Microsoft scenario definitions](https://github.com/microsoft/typescript-benchmarking/tree/41f652ab2df5077b1115f73eaeefc2fe9f674132/cases/scenarios)

### Checker priorities from the public outputs

| Diagnostic family | Compiler | Compiler-Unions |
| --- | ---: | ---: |
| Assignment and argument type incompatibility, TS2322/TS2345 | 28 | 26 |
| Property on `unknown` or `never`, TS2339 | 8 | 8 |
| No-overlap comparisons, TS2367 | 2 | 2 |
| Generic indexed writes, TS2862 | 1 | 1 |
| Unused declarations, TS6133/TS6196 | 2 | 1 |
| Implicit function return types, TS7011 | 2 | 1 |
| Non-overlapping assertion, TS2352 | 0 | 2 |
| **Total** | **43** | **41** |

The assignment and call errors cluster around enum/zero interactions, nested structural differences and tuple/rest arguments. The real error text needs the checker's source and target types and the reason chain. Project mode can now print selected messages when the code has fixed text or the checker identifies the exact single-name token. Type relations remain code-only until the checker returns the actual type arguments.

The historical and pinned local TSRS commands preserve `skipLibCheck` in both default and fast modes. Referenced declarations remain visible for type resolution. TSRS omits scheduled semantic checks of declaration files under this option. `skipDefaultLibCheck` applies only to TSRS's library files. Fast mode can also defer parsing declaration members. [Pinned TSRS program check policy](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/crates/tsrs_compiler/src/program.rs#L1834) · [TSRS fast-mode settings](https://github.com/oxc-project/tsrs/blob/9551cbe0ec390411cd563b46068ea008ab336dfb/docs/USAGE.md#performance-options)

TsRT parses and binds every loaded file in a supported project. Under the skip options it defers eager interface and type-alias checks in declaration files, including inside ambient namespaces. It keeps the symbols available to source files and prepares ambient variable and function signatures. It fails explicitly if syntax, binding or eager signature resolution still requires unsupported work. The project tests compare valid and erroneous user declarations, their use from another source file, and flag overrides against pinned TSRS and TypeScript 7.1.2. The tests also exercise a small fixture from a compiler library directory.

At the earlier `ca5eb34` checkpoint, the unchanged public projects stopped at branded intersections in `types.ts`, at 41:31 in Compiler-Unions and 54:31 in Compiler. Only the ES2015 reference aggregator parsed among the 13 libraries in separate probes. The first library implementation gap was construct signatures in `lib.es5.d.ts`. Other early parser gaps included generic constraints and defaults, type operators, symbol-named properties, and intersections.

### Complete Compiler-Unions syntax counts

The pinned TSRS parser accepted all 35 project sources and produced 382,122 AST nodes across 146 kinds. The adapter verifies the source manifest against the original project files in their resolved order. It retains each raw AST and both input and AST SHA-256 values. The same counts and dumps matched on a replay from the pinned TSRS CLI file list.

| Area | Occurrences and files |
| --- | --- |
| Assertions and conditional expressions | 3,457 assertions in 27 files, including 3,039 angle-bracket assertions, 414 `as` assertions and four non-null assertions. 1,387 conditional expressions in 31 files. |
| Enums and flag operations | 91 enum declarations and 1,261 enum members in 18 files, plus 1,498 `&`, 832 `\|`, 344 `<<`, 266 `\|=` and 33 `&=` expressions. |
| Loops, switches and flow exits | 727 loop statements in 27 files, 312 switches in 27 files, and 563 break, continue and label nodes in 23 files. |
| Signatures and contextual functions | 651 optional parameters in 27 files, 16 rest parameters in six files, 497 arrows in 23 files, 347 function or constructor types in 30 files, and 266 type predicates in nine files. |
| Other runtime syntax | 88 template-related nodes in 21 files, 80 binding patterns in 23 files, 47 regular expression literals in 12 files, 42 `new` expressions in 14 files, and three classes in two files. |

The early intersection parser blocker appeared in 23 types across six files. The counts also identify checker work for enums, switches, and signatures that have gained parser support. Several syntax categories can occur in the same file or expression.

```sh
out="$PWD/build/overnight-20261220/bench"
python3 bench/tsrs_corpus_features.py \
  --project "$out/.work/suite/cases/solutions/Compiler-Unions" \
  --file-list "$out/baseline-9551cbe0/Compiler-Unions/tsrs-files.stdout" \
  --tsrs-parser "$out/preserved/e8a1917-ccc165a/tsrs-parse" \
  --tsrs-checkout .tools/tsrs --out "$out/Compiler-Unions-features-replay"
```
