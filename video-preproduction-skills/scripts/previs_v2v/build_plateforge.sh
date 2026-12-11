#!/bin/sh
# Build the vendored plateforge binary (DES-46). Pinned bonedry workspace, no network beyond crates.io index.
# This machine has no system cc: if `cc` is missing we fall back to zig cc when available.
set -e
ROOT="$(cd "$(dirname "$0")/../../vendor/bonedry" && pwd)"
cd "$ROOT"
if command -v cc >/dev/null 2>&1; then
    cargo build --release -p plateforge
elif command -v zig >/dev/null 2>&1; then
    WRAPPER="${TMPDIR:-/tmp}/plateforge-zigcc"
    printf '#!/bin/sh\nexec zig cc "$@"\n' > "$WRAPPER"
    chmod +x "$WRAPPER"
    RUSTFLAGS="-C linker=$WRAPPER" cargo build --release -p plateforge
elif [ -x /tmp/zigcc ]; then
    RUSTFLAGS="-C linker=/tmp/zigcc" cargo build --release -p plateforge
else
    echo "no C linker found: install gcc/clang, or zig (https://ziglang.org) for the zig-cc fallback" >&2
    exit 1
fi
echo "built: $ROOT/target/release/plateforge"
