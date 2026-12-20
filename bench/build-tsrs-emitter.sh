#!/usr/bin/env bash
# Build build/tsrs-emit from the pinned upstream .tools/tsrs clone using cargo --release.
# Generates an isolated standalone crate under gitignored build/emitter-ref/ so .tools/tsrs
# is never written to, while linking the exact pinned tsrs_core/tsrs_ast/tsrs_parser/tsrs_binder/
# tsrs_checker/tsrs_printer/tsrs_transformers crates plus mimalloc-safe with the same release
# profile as upstream .tools/tsrs/Cargo.toml.
#
# Fresh checkout workflow (after .tools/tsrs is present at TSRS_PIN):
#   1. If Cargo's offline cache lacks emitter dependencies:
#        ./bench/build-tsrs-emitter.sh --fetch
#      Explicitly prefetches only the isolated emitter-ref manifest's locked dependencies
#      (seeded from .tools/tsrs/Cargo.lock), then performs the offline release build.
#   2. Otherwise (default, strictly offline):
#        ./bench/build-tsrs-emitter.sh
#
# Optional environment overrides (for isolated reproducibility builds):
#   TSRS_EMIT_REF_DIR  scratch Cargo workspace (default: build/emitter-ref)
#   TSRS_EMIT_OUT_BIN  output binary path (default: build/tsrs-emit)
set -euo pipefail

export PATH="$HOME/.cargo/bin:$PATH"

DO_FETCH=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --fetch)
            DO_FETCH=1
            shift
            ;;
        -h|--help)
            echo "usage: $0 [--fetch]"
            echo "  --fetch  explicitly prefetch locked dependencies before building offline"
            exit 0
            ;;
        *)
            echo "error: unknown option: $1 (usage: $0 [--fetch])" >&2
            exit 1
            ;;
    esac
done

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TSRS_DIR="$REPO_ROOT/.tools/tsrs"
TSRS_PIN="9551cbe0ec390411cd563b46068ea008ab336dfb"
REF_DIR="${TSRS_EMIT_REF_DIR:-$REPO_ROOT/build/emitter-ref}"
TARGET_DIR="$REF_DIR/target"
OUT_BIN="${TSRS_EMIT_OUT_BIN:-$REPO_ROOT/build/tsrs-emit}"

if [[ ! -d "$TSRS_DIR/.git" ]]; then
    echo "error: missing upstream clone at $TSRS_DIR" >&2
    exit 1
fi

ACTUAL_REV="$(git -C "$TSRS_DIR" rev-parse HEAD)"
if [[ "$ACTUAL_REV" != "$TSRS_PIN" ]]; then
    echo "error: .tools/tsrs HEAD is $ACTUAL_REV, expected pinned $TSRS_PIN" >&2
    exit 1
fi

if [[ -n "$(git -C "$TSRS_DIR" status --porcelain --untracked-files=no)" ]]; then
    echo "error: .tools/tsrs has tracked local modifications" >&2
    git -C "$TSRS_DIR" status --short >&2
    exit 1
fi

mkdir -p "$REF_DIR/src" "$TARGET_DIR" "$(dirname "$OUT_BIN")"

cat > "$REF_DIR/Cargo.toml" <<EOF
[package]
name = "tsrs_emit_bench"
version = "0.1.0"
edition = "2024"
publish = false

[dependencies]
tsrs_core = { path = "$TSRS_DIR/crates/tsrs_core" }
tsrs_ast = { path = "$TSRS_DIR/crates/tsrs_ast" }
tsrs_parser = { path = "$TSRS_DIR/crates/tsrs_parser" }
tsrs_binder = { path = "$TSRS_DIR/crates/tsrs_binder" }
tsrs_checker = { path = "$TSRS_DIR/crates/tsrs_checker" }
tsrs_printer = { path = "$TSRS_DIR/crates/tsrs_printer" }
tsrs_transformers = { path = "$TSRS_DIR/crates/tsrs_transformers" }
tsrs_module = { path = "$TSRS_DIR/crates/tsrs_module" }
tsrs_modulespecifiers = { path = "$TSRS_DIR/crates/tsrs_modulespecifiers" }
tsrs_tsoptions = { path = "$TSRS_DIR/crates/tsrs_tsoptions" }
rustc-hash = "2"
mimalloc-safe = { version = "0.2.0", features = ["v3", "no_thp"] }

[profile.release]
opt-level = 3
lto = "fat"
codegen-units = 1
strip = "symbols"
debug = false
panic = "unwind"
EOF

cp "$REPO_ROOT/bench/tsrs_emit.rs" "$REF_DIR/src/main.rs"
cp "$REPO_ROOT/bench/tsrs_iterable_lib.d.ts" "$REF_DIR/src/"

# Always seed Cargo.lock from pinned upstream .tools/tsrs/Cargo.lock so neither fresh
# nor existing workspaces retain drifted transitive crate versions.
cp "$TSRS_DIR/Cargo.lock" "$REF_DIR/Cargo.lock"

if [[ "$DO_FETCH" -eq 1 ]]; then
    cargo fetch --manifest-path "$REF_DIR/Cargo.toml"
elif ! cargo fetch --offline --manifest-path "$REF_DIR/Cargo.toml"; then
    echo "hint: run '$0 --fetch' once to prefetch pinned emitter dependencies into Cargo's cache" >&2
    exit 1
fi

cargo build \
    --release \
    --offline \
    --manifest-path "$REF_DIR/Cargo.toml" \
    --target-dir "$TARGET_DIR"

tmp_out="$OUT_BIN.tmp.$$"
trap 'rm -f "$tmp_out"' EXIT
cp "$TARGET_DIR/release/tsrs_emit_bench" "$tmp_out"
chmod +x "$tmp_out"
mv -f "$tmp_out" "$OUT_BIN"
echo "built $OUT_BIN (tsrs $ACTUAL_REV, $(rustc --version))"
