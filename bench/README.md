# Scanner Benchmark & Differential Harness

This directory contains the TSRS reference scanner driver, a focused ASCII
scanner corpus, and a pure Python stdlib differential + benchmark runner. See
[RESULTS.md](RESULTS.md) for the recorded 3-way benchmark results.

Engines compared:

- `tsrs`: upstream `tsrs_scanner` (pinned clone under `.tools/tsrs` at commit
  `9551cbe0ec390411cd563b46068ea008ab336dfb`)
- `rattle`: native Rattle stage 0 executable (`build/rts`)
- `host`: host `rustc -O` control executable (`build/rts-host`)

License notices for the upstream TSRS dependency are copied to
`third_party/tsrs/LICENSE` and `third_party/tsrs/NOTICE` (Apache-2.0).

## Executable contract

Every scanner executable implements:

```text
EXE FILE.ts 0         # dump one line per non-EOF token: "<kind> <start> <end>"
EXE FILE.ts REPEATS   # scan REPEATS times in-process (plain scan, skip trivia, no rescans)
                      # print one line: "<total_non_eof_tokens> <cumulative_u64_checksum>"
```

- Positions (`start`, `end`) are decimal UTF-8 byte offsets.
- Checksum starts at `0u64`. For each non-EOF token across all repeats:

  ```text
  checksum = checksum.wrapping_mul(31).wrapping_add(kind as u64)
  checksum = checksum.wrapping_mul(31).wrapping_add(token_start as u64)
  checksum = checksum.wrapping_mul(31).wrapping_add(token_end as u64)
  ```

- Exit status is `0` on success, non-zero on CLI/IO/parse errors.

## Build the TSRS reference

```sh
./bench/build-tsrs.sh
```

The script verifies `.tools/tsrs` is at pinned commit
`9551cbe0ec390411cd563b46068ea008ab336dfb` with no tracked modifications,
temporarily copies `bench/tsrs_scan.rs` into
`.tools/tsrs/crates/tsrs_scanner/examples/tsrs_scan_bench.rs` (removed on exit
via `trap`), builds with `cargo build --release --locked` into
`build/tsrs-target`, and installs `build/tsrs-scan`.

### Arena safety across repeated scans

`tsrs_scanner` allocates computed token values (escaped strings, numeric
separators, normalized numbers, `\r`-normalized templates) via
`tsrs_core::alloc_str` into the current allocation target. `bench/tsrs_scan.rs`:

1. Leaks the input file once per process invocation (`O(file_size)`).
2. Runs all scans inside a `tsrs_core::arena::Region::new_scratch(64 KiB)`.
3. Before each repeat, records `arena_checkpoint()`. After the repeat, clears
   `token_value` via `scanner.reset_token_state(0)` (the only `&'static str`
   field on `Scanner` that can slice into the scratch region), then calls
   `arena_rewind(cp)` if `arena_rewindable(&cp)` holds, or drops and replaces
   the `Region` and `Scanner` otherwise.
4. Keeps `set_on_error(false)` so `ScanError` buffers never grow; `set_text`
   clears `comment_directives`.

## Run differential checks and benchmarks

Make `bench/bench.py` executable or invoke with `python3`.

```sh
# Explicit TSRS-only baseline (differential + arena check)
python3 bench/bench.py --tsrs-only --diff-only --arena-check

# Two-way differential check (TSRS vs optimized host control)
python3 bench/bench.py --tsrs build/tsrs-scan --host build/rts-host --diff-only

# Full three-way run using defaults (fails if any of build/tsrs-scan, build/rts, build/rts-host is missing)
python3 bench/bench.py --arena-check --json build/bench-results.json

# Explicit executable paths (including extra controls)
python3 bench/bench.py \
    --tsrs build/tsrs-scan \
    --rattle build/rts \
    --host build/rts-host \
    --engine control=/path/to/other \
    --warmups 2 --trials 9 --target-mib 128 --cpu auto \
    --json build/bench-results.json
```

A missing comparison engine fails with a non-zero exit status instead of being
skipped silently. Pass `--tsrs-only` to run only `tsrs`, or pass explicit
engine flags (at least 2 engines required for a comparison).

### Measurement methodology

- **Pre-timing verification**: dumps are diffed byte-for-byte on
  `tests/fixtures/*.ts` and `bench/corpus/*.ts` (including comments, punctuators,
  keywords, literals/identifiers, CRLF multiline, and arena-allocation stress).
  Checksums are checked at `REPEATS=1` and `REPEATS=3` against Python's
  independent calculation from the token dump. Before timing any workload, every
  engine must agree on `REPEATS=1` and on cumulative checksums across all
  warmups and timed trials.
- **Peak RSS without parent inheritance bias**: Linux `fork()`/`posix_spawn()`
  from a large Python process can pass the parent's high-water RSS into `wait4`
  `ru_maxrss`. When a C compiler (`cc`/`gcc`/`clang`) is available,
  `bench/bench.py` compiles the tiny `bench/rusage_shim.c` (`fork` + `execv` +
  `wait4` + `CLOCK_MONOTONIC`) into a temporary directory and records
  `rss_source: "c_wait4_shim"` (~1.5 MiB floor). Use `--no-shim` to force the
  Python `os.posix_spawn` + `os.wait4` fallback.
- **Startup amortization**: each workload selects `REPEATS` so every process
  scans approximately `--target-mib` MiB (default `128 MiB`, capped by
  `--max-repeats`), or uses an explicit `--repeats`.
- **Alternating order**: warmups and timed trials rotate engine execution order
  each round so cache warmth, frequency scaling, and throttling do not favor one
  position.
- **CPU pinning**: on Linux, `--cpu auto` pins the runner (and inherited child
  processes) to a single core (preferring a non-0 CPU) via
  `os.sched_setaffinity`. Pass `--cpu N` for a specific core or `--cpu none` to
  disable pinning.
- **Workloads**: deterministically generated ASCII TypeScript files stored under
  `build/bench-workloads/`:
  - `small` (~64 KiB, LF)
  - `medium` (~1 MiB, LF)
  - `large` (~8 MiB, LF)
  - `comment_heavy` (~2 MiB, LF, ~50% comments)
  - `identifier_keyword` (~2 MiB, LF, dense keywords/identifiers/punctuators)
  - `crlf` (~2 MiB, CRLF `\r\n`)
