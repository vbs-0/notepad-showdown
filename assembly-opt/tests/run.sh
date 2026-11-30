#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
: "${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK}"
qemu=${QEMU_AARCH64:-qemu-aarch64}
clang="$ANDROID_HOME/ndk/28.2.13676358/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android26-clang"
test_binary=$(mktemp)
trap 'rm -f -- "$test_binary"' EXIT
"$clang" -static -Wall -Wextra -Werror -Wno-unused-parameter tests/native.c \
    src/native/notes.S src/native/storage.S -o "$test_binary"
"$qemu" "$test_binary"
