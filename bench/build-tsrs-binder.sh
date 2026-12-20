#!/usr/bin/env bash
# Build build/tsrs-bind from the pinned upstream .tools/tsrs clone using cargo --release.
# Generates an isolated standalone crate under gitignored build/binder-ref/ so .tools/tsrs
# is never written to, while linking the exact pinned tsrs_core/tsrs_ast/tsrs_parser/tsrs_binder
# crates plus mimalloc-safe with the same release profile as upstream .tools/tsrs/Cargo.toml.
# Seeds Cargo.lock from the pinned checkout. Override TSRS_BIND_REF_DIR and
# TSRS_BIND_OUT_BIN to stage a private build before installing a verified driver.
set -euo pipefail

export PATH="$HOME/.cargo/bin:$PATH"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TSRS_DIR="$REPO_ROOT/.tools/tsrs"
TSRS_PIN="9551cbe0ec390411cd563b46068ea008ab336dfb"
REF_DIR="${TSRS_BIND_REF_DIR:-$REPO_ROOT/build/binder-ref}"
TARGET_DIR="$REF_DIR/target"
OUT_BIN="${TSRS_BIND_OUT_BIN:-$REPO_ROOT/build/tsrs-bind}"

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

mkdir -p "$REF_DIR/src" "$TARGET_DIR"

cat > "$REF_DIR/Cargo.toml" <<EOF
[package]
name = "tsrs_bind_bench"
version = "0.1.0"
edition = "2024"
publish = false

[dependencies]
tsrs_core = { path = "$TSRS_DIR/crates/tsrs_core" }
tsrs_ast = { path = "$TSRS_DIR/crates/tsrs_ast" }
tsrs_parser = { path = "$TSRS_DIR/crates/tsrs_parser" }
tsrs_binder = { path = "$TSRS_DIR/crates/tsrs_binder" }
mimalloc-safe = { version = "0.2.0", features = ["v3", "no_thp"] }

[profile.release]
opt-level = 3
lto = "fat"
codegen-units = 1
strip = "symbols"
debug = false
panic = "unwind"
EOF

cp "$REPO_ROOT/bench/tsrs_bind.rs" "$REF_DIR/src/main.rs"
cp "$TSRS_DIR/Cargo.lock" "$REF_DIR/Cargo.lock"

cargo build \
    --release \
    --offline \
    --manifest-path "$REF_DIR/Cargo.toml" \
    --target-dir "$TARGET_DIR"

tmp_out="$OUT_BIN.tmp.$$"
trap 'rm -f "$tmp_out"' EXIT
cp "$TARGET_DIR/release/tsrs_bind_bench" "$tmp_out"
chmod +x "$tmp_out"
mv -f "$tmp_out" "$OUT_BIN"
echo "built $OUT_BIN (tsrs $ACTUAL_REV, $(rustc --version))"
