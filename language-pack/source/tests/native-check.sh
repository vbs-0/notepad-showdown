#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
variant=${1:?Specify assembly-opt, c, cpp, ruby, mojo, or zig}
: "${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK}"
qemu=${QEMU_AARCH64:-qemu-aarch64}
bin="$ANDROID_HOME/ndk/28.2.13676358/toolchains/llvm/prebuilt/linux-x86_64/bin"
clang="$bin/aarch64-linux-android26-clang"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
if [[ $variant == assembly-opt ]]; then
    : "${SHOWDOWN_ASSEMBLY_SOURCE:?Set SHOWDOWN_ASSEMBLY_SOURCE to the Assembly Opt project}"
    "$clang" -O2 -c "$SHOWDOWN_ASSEMBLY_SOURCE/src/native/storage.S" -o "$tmp/storage.o"
else
    "$clang" -O2 -c -I native native/storage.c -o "$tmp/storage.o"
fi
flags=(-O2)
if [[ ${SHOWDOWN_BENCH:-0} == 1 ]]; then flags+=(-DSHOWDOWN_BENCH); fi
"$clang" "${flags[@]}" -c tests/native.c -o "$tmp/test.o"
case "$variant" in
    assembly-opt)
        "$clang" -O2 -c "$SHOWDOWN_ASSEMBLY_SOURCE/src/native/notes.S" -o "$tmp/model.o"
        ;;
    c)
        "$clang" -O2 -c native/model.c -o "$tmp/model.o"
        ;;
    cpp)
        "$clang++" -std=c++20 -O2 -fno-exceptions -fno-rtti -c native/model.cpp -o "$tmp/model.o"
        ;;
    ruby)
        : "${MRUBY_ROOT:?Set MRUBY_ROOT}"
        "$MRUBY_ROOT/build/host/bin/mrbc" -Bshowdown_ruby_code -o "$tmp/ruby_code.c" ruby/model.rb
        "$clang" -O2 -c -I native -I "$MRUBY_ROOT/include" ruby/bridge.c -o "$tmp/model.o"
        "$clang" -O2 -c "$tmp/ruby_code.c" -o "$tmp/program.o"
        ;;
    mojo)
        "${MOJO_CLI:-mojo}" build --target-triple aarch64-unknown-linux-android26 --emit object \
            mojo/model.mojo -o "$tmp/program.o"
        "$clang" -O2 -c native/foreign_bridge.c -o "$tmp/model.o"
        ;;
    zig)
        "${ZIG_CLI:-zig}" build-obj -target aarch64-linux-android -O ReleaseFast \
            -femit-bin="$tmp/program.o" zig/model.zig
        "$clang" -O2 -c native/foreign_bridge.c -o "$tmp/model.o"
        ;;
    *) echo "Unknown native check: $variant" >&2; exit 1 ;;
esac
extra=()
if [[ $variant == ruby ]]; then
    extra+=("$MRUBY_ROOT/build/android/lib/libmruby.a" -lm)
fi
"$clang++" -static "$tmp"/*.o "${extra[@]}" -o "$tmp/test"
"$qemu" "$tmp/test"
