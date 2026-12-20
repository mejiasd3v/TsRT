#!/usr/bin/env bash
# Build build/tsrs-check from the pinned upstream .tools/tsrs clone using cargo --release.
# Generates an isolated standalone crate under gitignored build/checker-ref/ so .tools/tsrs
# is never written to, while linking the exact pinned tsrs_core/tsrs_ast/tsrs_parser/tsrs_binder/
# tsrs_checker crates plus mimalloc-safe with the same release profile as upstream .tools/tsrs/Cargo.toml.
set -euo pipefail

export PATH="$HOME/.cargo/bin:$PATH"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TSRS_DIR="$REPO_ROOT/.tools/tsrs"
TSRS_PIN="9551cbe0ec390411cd563b46068ea008ab336dfb"
REF_DIR="$REPO_ROOT/build/checker-ref"
TARGET_DIR="$REF_DIR/target"
OUT_BIN="$REPO_ROOT/build/tsrs-check"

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
name = "tsrs_check_bench"
version = "0.1.0"
edition = "2024"
publish = false

[dependencies]
tsrs_core = { path = "$TSRS_DIR/crates/tsrs_core" }
tsrs_ast = { path = "$TSRS_DIR/crates/tsrs_ast" }
tsrs_parser = { path = "$TSRS_DIR/crates/tsrs_parser" }
tsrs_binder = { path = "$TSRS_DIR/crates/tsrs_binder" }
tsrs_checker = { path = "$TSRS_DIR/crates/tsrs_checker" }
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

cp "$REPO_ROOT/bench/tsrs_check.rs" "$REF_DIR/src/main.rs"

cargo build \
    --release \
    --offline \
    --manifest-path "$REF_DIR/Cargo.toml" \
    --target-dir "$TARGET_DIR"

tmp_out="$OUT_BIN.tmp.$$"
trap 'rm -f "$tmp_out"' EXIT
cp "$TARGET_DIR/release/tsrs_check_bench" "$tmp_out"
chmod +x "$tmp_out"
mv -f "$tmp_out" "$OUT_BIN"
echo "built $OUT_BIN (tsrs $ACTUAL_REV, $(rustc --version))"
