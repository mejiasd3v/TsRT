#!/usr/bin/env bash
# Build src/*.rt with an existing Rattle compiler at whole-program -O3 (no Bazel).
# Never starts a bootstrap, downloads binaries, or silently falls back below -O3.
set -euo pipefail

cd "$(dirname "$0")/.."
project=$PWD
revision=3237c1496bb7566637d2bacf51c67d8c984d4e56
rattle_repo=$project/.tools/rattle
rattle_root=$rattle_repo/rattle
lib_root=$rattle_root/library
out=$project/build/rts-o3
meta=$project/build/rts-o3.meta

if [[ ! -d "$rattle_repo" ]]; then
    echo "error: missing Rattle checkout at $rattle_repo (run scripts/build.sh or finish bootstrap first)" >&2
    exit 1
fi
actual_rev=$(git -C "$rattle_repo" rev-parse HEAD)
if [[ "$actual_rev" != "$revision" ]]; then
    echo "error: expected Rattle revision $revision in $rattle_repo, found $actual_rev" >&2
    exit 1
fi

for crate in core os access heap global alloc std; do
    if [[ ! -f "$lib_root/$crate/src/lib.rt" ]]; then
        echo "error: missing library crate root $lib_root/$crate/src/lib.rt" >&2
        exit 1
    fi
done
if [[ ! -f "$project/src/main.rt" ]]; then
    echo "error: missing TsRT entry point $project/src/main.rt" >&2
    exit 1
fi

stage_label=""
compiler=""
if [[ -n "${RATTLE:-}" ]]; then
    if [[ ! -f "$RATTLE" || ! -x "$RATTLE" ]]; then
        echo "error: RATTLE override is not an executable file: $RATTLE" >&2
        exit 1
    fi
    compiler=$(realpath "$RATTLE")
    stage_label="override"
else
    candidates=(
        "stage5-installed:$rattle_root/build/rattle"
        "stage5:$rattle_root/build/stage5/rattle"
        "stage4:$rattle_root/build/stage4/rattle"
        "stage3:$rattle_root/build/stage3/rattle"
        "stage2:$rattle_root/build/stage2/rattle"
    )
    for entry in "${candidates[@]}"; do
        label=${entry%%:*}
        path=${entry#*:}
        if [[ -f "$path" && ! -L "$path" && -x "$path" ]]; then
            compiler=$(realpath "$path")
            stage_label=$label
            break
        fi
    done
fi

if [[ -z "$compiler" ]]; then
    echo "error: no -O3-capable Rattle compiler is ready (checked build/rattle and build/stage{5,4,3,2}/rattle)" >&2
    echo "note: build/stage1/bootstrap cannot run 'rattle build -O3' (no optimizer or prover)" >&2
    if [[ -f "$rattle_root/build/stage1/bootstrap" && -x "$rattle_root/build/stage1/bootstrap" ]]; then
        echo "status: stage1/bootstrap is ready; waiting for stage2/rattle (earliest capable, slow) or stage3/rattle (fast enough for O3)" >&2
    else
        echo "status: still before stage2 (stage1/bootstrap not yet produced)" >&2
    fi
    echo "ready-when: RATTLE=/path/to/rattle is set, or $rattle_root/build/{rattle,stage5/rattle,stage4/rattle,stage3/rattle,stage2/rattle} exists and is executable" >&2
    exit 1
fi

if [[ "$stage_label" == "stage2" ]]; then
    echo "note: using baseline-built stage2/rattle (earliest -O3-capable compiler; slower than stage3+)" >&2
fi

compiler_sha=$(sha256sum "$compiler" | awk '{print $1}')

mkdir -p "$project/build"
out_tmp=$out.tmp.$$
meta_tmp=$meta.tmp.$$
log_tmp=$project/build/rts-o3.stderr.tmp.$$
trap 'rm -f "$out_tmp" "$meta_tmp" "$log_tmp"' EXIT

# Clear variables that could alter compiler defaults.
unset ANTT TIME MAX_TYPE_DEPTH SEARCH_DEPTH MAX_MACRO_DEPTH

flags=(
    build
    --unproved
    -O3
    --whole-program
    --no-fallback
    --notes
    --crate-name rts
    --library-crates core,os,access,heap,global,alloc,std
)
if [[ -n "${THREADS:-}" ]]; then
    flags+=(--threads "$THREADS")
fi
if [[ -n "${PROFILE:-}" ]]; then
    if [[ ! -f "$PROFILE" ]]; then
        echo "error: PROFILE file does not exist: $PROFILE" >&2
        exit 1
    fi
    flags+=(--profile "$(realpath "$PROFILE")")
fi

# Direct .rt source graph matching scripts/build.sh and library/*/BUILD.bazel.
inputs=(
    "core=$lib_root/core/src/lib.rt"
    "os=$lib_root/os/src/lib.rt,core"
    "access=$lib_root/access/src/lib.rt,core,os"
    "heap=$lib_root/heap/src/lib.rt,core,access,os"
    "global=$lib_root/global/src/lib.rt,core"
    "alloc=$lib_root/alloc/src/lib.rt,core,global"
    "std=$lib_root/std/src/lib.rt,core,access,alloc,global,heap,os"
    "rts=$project/src/main.rt,core,std"
)

start_ms=$(date +%s%3N)
{ "$compiler" "${flags[@]}" --output "$out_tmp" "${inputs[@]}" 2>&1 >&3 | tee "$log_tmp" >&2; } 3>&1
end_ms=$(date +%s%3N)
elapsed_ms=$((end_ms - start_ms))

if [[ ! -f "$out_tmp" || ! -s "$out_tmp" || ! -x "$out_tmp" ]]; then
    echo "error: compiler exited 0 but did not produce an executable non-empty binary at $out_tmp" >&2
    exit 1
fi

declined_note=$(grep -F 'O3 declined ' "$log_tmp" || true)
binary_sha=$(sha256sum "$out_tmp" | awk '{print $1}')

{
    printf 'binary=%s\n' "$out"
    printf 'binary_sha256=%s\n' "$binary_sha"
    printf 'compiler=%s\n' "$compiler"
    printf 'compiler_stage=%s\n' "$stage_label"
    printf 'compiler_sha256=%s\n' "$compiler_sha"
    printf 'rattle_revision=%s\n' "$actual_rev"
    printf 'elapsed_ms=%s\n' "$elapsed_ms"
    printf 'elapsed_s=%s.%03d\n' "$((elapsed_ms / 1000))" "$((elapsed_ms % 1000))"
    printf 'flags=%s\n' "${flags[*]} --output $out"
    printf 'inputs=%s\n' "${inputs[*]}"
    if [[ -n "$declined_note" ]]; then
        printf 'o3_declined_note=%s\n' "$declined_note"
    else
        printf 'o3_declined_note=none\n'
    fi
} > "$meta_tmp"

mv -f "$out_tmp" "$out"
mv -f "$meta_tmp" "$meta"
cat "$meta"
