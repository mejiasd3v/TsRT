#!/usr/bin/env bash
# Quick logic check while bootstrapping. This binary has no Rattle verdict.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
sed '/^#!\[dialect(Rust)\]$/d' src/main.rt |
    rustc --edition=2021 - -o build/rts-host
python3 tests/differential.py --compiler build/rts-host
