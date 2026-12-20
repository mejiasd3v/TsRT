#!/usr/bin/env bash
# Build build/tsrs-parse from the pinned upstream .tools/tsrs clone using cargo --release --locked.
# Copies bench/tsrs_parse.rs transiently into examples/ and removes it on exit so .tools/tsrs
# stays clean (zero tracked or untracked changes left behind).
set -euo pipefail

export PATH="$HOME/.cargo/bin:$PATH"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TSRS_DIR="$REPO_ROOT/.tools/tsrs"
TSRS_PIN="9551cbe0ec390411cd563b46068ea008ab336dfb"
EXAMPLE_DST="$TSRS_DIR/crates/tsrs_parser/examples/tsrs_parse_bench.rs"
TARGET_DIR="$REPO_ROOT/build/tsrs-target"
OUT_BIN="$REPO_ROOT/build/tsrs-parse"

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

cleanup() {
    rm -f "$EXAMPLE_DST"
}
trap cleanup EXIT

cp "$REPO_ROOT/bench/tsrs_parse.rs" "$EXAMPLE_DST"

mkdir -p "$TARGET_DIR"
cargo build \
    --release \
    --locked \
    --manifest-path "$TSRS_DIR/Cargo.toml" \
    -p tsrs_parser \
    --example tsrs_parse_bench \
    --target-dir "$TARGET_DIR"

cp "$TARGET_DIR/release/examples/tsrs_parse_bench" "$OUT_BIN"
chmod +x "$OUT_BIN"
echo "built $OUT_BIN (tsrs $ACTUAL_REV, $(rustc --version))"
