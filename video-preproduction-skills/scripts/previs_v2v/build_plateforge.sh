#!/bin/sh
# Build the vendored plateforge binary (DES-46). Pinned bonedry workspace, no network beyond crates.io index.
# If `cc` is missing we fall back to zig cc, then to a direct glibc ld wrapper when its CRT files exist.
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
elif [ -x /usr/bin/ld ] && [ -f /usr/lib/x86_64-linux-gnu/Scrt1.o ] && [ -f /usr/lib/x86_64-linux-gnu/crti.o ] && [ -f /usr/lib/x86_64-linux-gnu/crtn.o ] && [ -e /lib64/ld-linux-x86-64.so.2 ] && [ -e /usr/lib/x86_64-linux-gnu/libgcc_s.so.1 ]; then
    LINKROOT="${TMPDIR:-/tmp}/plateforge-direct-ld"
    mkdir -p "$LINKROOT/libgcc"
    ln -sf /usr/lib/x86_64-linux-gnu/libgcc_s.so.1 "$LINKROOT/libgcc/libgcc_s.so"
    WRAPPER="$LINKROOT/ld-wrapper"
    cat > "$WRAPPER" <<'EOF'
#!/bin/sh
LINKROOT=$(cd "$(dirname "$0")" && pwd)
shared=0
for arg in "$@"; do
    [ "$arg" = "-shared" ] && shared=1
done
if [ "$shared" = 1 ]; then
    exec /usr/bin/ld --dynamic-linker /lib64/ld-linux-x86-64.so.2 "-L$LINKROOT/libgcc" /usr/lib/x86_64-linux-gnu/crti.o "$@" /usr/lib/x86_64-linux-gnu/crtn.o
else
    exec /usr/bin/ld --dynamic-linker /lib64/ld-linux-x86-64.so.2 "-L$LINKROOT/libgcc" /usr/lib/x86_64-linux-gnu/Scrt1.o /usr/lib/x86_64-linux-gnu/crti.o "$@" /usr/lib/x86_64-linux-gnu/crtn.o
fi
EOF
    chmod +x "$WRAPPER"
    RUSTFLAGS="-C linker=$WRAPPER -C linker-flavor=ld" cargo build --release -p plateforge
else
    echo "no C linker found: install gcc/clang or zig; direct glibc ld prerequisites are absent" >&2
    exit 1
fi
echo "built: $ROOT/target/release/plateforge"
