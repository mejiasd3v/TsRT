#!/usr/bin/env bash
# Verify and benchmark an optimized native Rattle build (build/rts-o3) against
# upstream TSRS release (build/tsrs-scan) and the rustc -O host control
# (build/rts-host) using the existing bench/bench.py harness.
#
# Defaults match bench/RESULTS.md (1 warmup, 7 trials, 16 MiB/run, pinned CPU,
# all 6 workloads). Writes JSON to build/bench-o3-results.json.
set -euo pipefail

if [[ $# -ne 0 ]]; then
    echo "error: unexpected arguments: $*" >&2
    echo "usage: $0" >&2
    echo "env overrides: O3_BIN HOST_BIN TSRS_BIN STAGE0_BIN WORKLOADS WARMUPS TRIALS TARGET_MIB CPU JSON_OUT" >&2
    exit 1
fi

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
O3_BIN="${O3_BIN:-$REPO_ROOT/build/rts-o3}"
STAGE0_BIN="${STAGE0_BIN:-$REPO_ROOT/build/rts}"
HOST_BIN="${HOST_BIN:-$REPO_ROOT/build/rts-host}"
TSRS_BIN="${TSRS_BIN:-$REPO_ROOT/build/tsrs-scan}"

WORKLOADS="${WORKLOADS:-small,medium,large,comment_heavy,identifier_keyword,crlf}"
WARMUPS="${WARMUPS:-1}"
TRIALS="${TRIALS:-7}"
TARGET_MIB="${TARGET_MIB:-16}"
CPU="${CPU:-auto}"
JSON_OUT="${JSON_OUT:-$REPO_ROOT/build/bench-o3-results.json}"

require_exec() {
    local label="$1" path="$2"
    if [[ ! -f "$path" || ! -x "$path" ]]; then
        echo "error: missing or non-executable $label binary: $path" >&2
        exit 1
    fi
}

is_elf() {
    local magic
    magic="$(od -An -tx1 -N4 "$1" 2>/dev/null | tr -d ' \n')"
    [[ "$magic" == "7f454c46" ]]
}

if [[ -L "$O3_BIN" ]]; then
    echo "error: $O3_BIN must be a regular executable, not a symlink (target: $(readlink -f "$O3_BIN"))" >&2
    exit 1
fi
require_exec "rattle-o3" "$O3_BIN"
if ! is_elf "$O3_BIN"; then
    echo "error: $O3_BIN is not an ELF executable" >&2
    exit 1
fi
require_exec "tsrs" "$TSRS_BIN"
require_exec "host" "$HOST_BIN"

o3_sha="$(sha256sum "$O3_BIN" | awk '{print $1}')"
tsrs_sha="$(sha256sum "$TSRS_BIN" | awk '{print $1}')"
host_sha="$(sha256sum "$HOST_BIN" | awk '{print $1}')"

if [[ "$O3_BIN" -ef "$HOST_BIN" || "$o3_sha" == "$host_sha" ]]; then
    echo "error: $O3_BIN matches host binary $HOST_BIN (sha256=$o3_sha)" >&2
    exit 1
fi
if [[ "$O3_BIN" -ef "$TSRS_BIN" || "$o3_sha" == "$tsrs_sha" ]]; then
    echo "error: $O3_BIN matches TSRS binary $TSRS_BIN (sha256=$o3_sha)" >&2
    exit 1
fi
if [[ -f "$STAGE0_BIN" ]]; then
    stage0_sha="$(sha256sum "$STAGE0_BIN" | awk '{print $1}')"
    if [[ "$O3_BIN" -ef "$STAGE0_BIN" || "$o3_sha" == "$stage0_sha" ]]; then
        echo "error: $O3_BIN matches stage0 binary $STAGE0_BIN (sha256=$o3_sha)" >&2
        exit 1
    fi
fi

echo "=== Binaries ==="
echo "tsrs      : $TSRS_BIN (sha256=${tsrs_sha:0:12})"
echo "rattle-o3 : $O3_BIN (sha256=${o3_sha:0:12})"
echo "host      : $HOST_BIN (sha256=${host_sha:0:12})"
if [[ -n "${stage0_sha:-}" ]]; then
    echo "stage0    : $STAGE0_BIN (sha256=${stage0_sha:0:12}, excluded from timing)"
fi

cd "$REPO_ROOT"

echo ""
echo "=== 1/3 Native compiler differential check ==="
python3 tests/differential.py --compiler "$O3_BIN"

echo ""
echo "=== 2/3 Scanner 19-fixture & repeated-checksum pre-check ==="
python3 bench/bench.py \
    --tsrs "$TSRS_BIN" \
    --host "$HOST_BIN" \
    --engine "rattle-o3=$O3_BIN" \
    --reference tsrs \
    --diff-only \
    --arena-check \
    --cpu "$CPU"

echo ""
echo "=== 3/3 3-way benchmark (6 workloads, pinned CPU; --bench-only enforces workload checksums) ==="
python3 bench/bench.py \
    --tsrs "$TSRS_BIN" \
    --host "$HOST_BIN" \
    --engine "rattle-o3=$O3_BIN" \
    --reference tsrs \
    --bench-only \
    --workloads "$WORKLOADS" \
    --warmups "$WARMUPS" \
    --trials "$TRIALS" \
    --target-mib "$TARGET_MIB" \
    --cpu "$CPU" \
    --json "$JSON_OUT"
