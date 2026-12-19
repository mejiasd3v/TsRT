#!/usr/bin/env bash
# Quick logic check while bootstrapping. This binary has no Rattle verdict.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.cargo/bin:$PATH"
export RUSTUP_TOOLCHAIN=1.100.1
mkdir -p build
tmp=$(mktemp -d)
out_tmp=build/rts-host.tmp.$$
trap 'rm -rf "$tmp" "$out_tmp"' EXIT
while IFS= read -r -d '' rel; do
    rel=${rel#./}
    dst=$tmp/src/${rel%.rt}.rs
    mkdir -p "$(dirname "$dst")"
    sed '/^#!\[dialect(Rust)\][[:space:]]*$/d' "src/$rel" > "$dst"
done < <(cd src && find . -type f -name '*.rt' -print0 | LC_ALL=C sort -z)
rustc -O --edition=2021 "$tmp/src/main.rs" -o "$out_tmp"
mv -f "$out_tmp" build/rts-host
python3 tests/differential.py --compiler build/rts-host
