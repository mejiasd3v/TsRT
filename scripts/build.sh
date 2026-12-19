#!/usr/bin/env bash
# Build the .rt files with Rattle's reference front end and AnTT backend.
set -euo pipefail
cd "$(dirname "$0")/.."
project=$PWD
revision=3237c1496bb7566637d2bacf51c67d8c984d4e56
export PATH="$HOME/.cargo/bin:$PATH"
mkdir -p .tools build
if [[ ! -d .tools/rattle ]]; then
    git clone --revision="$revision" --depth=1 https://github.com/anthropics/rattle .tools/rattle
fi
if [[ $(git -C .tools/rattle rev-parse HEAD) != "$revision" ]]; then
    echo "Expected Rattle revision $revision in .tools/rattle" >&2
    exit 1
fi

cd .tools/rattle/rattle
if [[ ! -x build/cargo/release/antt ]]; then
    (cd ../antt && rustup toolchain install && rustup target add x86_64-unknown-linux-musl)
    (source bootstrap/steps.sh && build_antt)
fi

export ANTT=$PWD/build/cargo/release/antt
export ANTT_CACHE_DIR=$project/.tools/antt-cache
export JOBS=${JOBS:-6}
# Stage 0 resumes by filename. Never reuse intermediates from another source.
key=$(
    cd "$project/src"
    find . -type f -name '*.rt' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum |
        sha256sum | cut -d' ' -f1
)
export WORK=$project/.tools/stage0-$key
manifest=$project/build/crates
cat > "$manifest" <<CRATES
core $PWD/library/core/src/lib.rt
os $PWD/library/os/src/lib.rt core
access $PWD/library/access/src/lib.rt core os
heap $PWD/library/heap/src/lib.rt core access os
global $PWD/library/global/src/lib.rt core
alloc $PWD/library/alloc/src/lib.rt core global
std $PWD/library/std/src/lib.rt core access alloc global heap os
rts $project/src/main.rt core std
CRATES
reference/stage0/stage0.sh --unproved "$manifest" "$project/build/rts"
