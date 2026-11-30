#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
variant=${1:?Usage: ./build.sh c|cpp|java|ruby|mojo|go|zig}
case "$variant" in
    c) label="C Notepad" ;;
    cpp) label="C++ Notepad" ;;
    java) label="Java Notepad" ;;
    ruby) label="Ruby Notepad" ;;
    mojo) label="Mojo Notepad" ;;
    go) label="Go Notepad" ;;
    zig) label="Zig Notepad" ;;
    *) echo "Unknown variant: $variant" >&2; exit 1 ;;
esac

sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}
: "${sdk:?Set ANDROID_HOME to the Android SDK}"
tools="$sdk/build-tools/35.0.0"
android_jar="$sdk/platforms/android-35/android.jar"
case "$(uname -s)" in
    Linux) host=linux-x86_64 ;;
    Darwin) host=darwin-x86_64 ;;
    *) echo "This build uses Linux or macOS Android SDK tools." >&2; exit 1 ;;
esac
toolchain="$sdk/ndk/28.2.13676358/toolchains/llvm/prebuilt/$host/bin"
clang="$toolchain/aarch64-linux-android26-clang"
javac=${JAVA_HOME:+$JAVA_HOME/bin/}javac
java=${JAVA_HOME:+$JAVA_HOME/bin/}java
keytool=${JAVA_HOME:+$JAVA_HOME/bin/}keytool
signing=build/debug.keystore
mkdir -p build
work=$(mktemp -d "$PWD/build/work.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work"/{classes,dex,lib/arm64-v8a}

sed -e "s/com.vbs.anotepad.fast/com.vbs.anotepad.$variant/" \
    -e "s/Assembly Notepad Opt/$label/" \
    -e 's/android:extractNativeLibs="false"/android:extractNativeLibs="true"/' \
    common/src/AndroidManifest.xml > "$work/AndroidManifest.xml"
"$tools/aapt2" compile --dir common/src/res -o "$work/resources.zip"
"$tools/aapt2" link -I "$android_jar" --manifest "$work/AndroidManifest.xml" \
    -o "$work/unsigned.apk" "$work/resources.zip"

src=common/src/java/com/vbs/anotepad
bridge="$src/NativeNotes.java"
if [[ $variant == java ]]; then bridge=java/NativeNotes.java; fi
"$javac" --release 8 -classpath "$android_jar" -d "$work/classes" \
    "$src/MainActivity.java" "$src/Note.java" "$bridge"
"$java" -cp "$tools/lib/d8.jar" com.android.tools.r8.R8 --release --min-api 26 \
    --lib "$android_jar" --pg-conf common/r8.pro --output "$work/dex" \
    "$work"/classes/com/vbs/anotepad/*.class

library="$work/lib/arm64-v8a/libasmnotepad.so"
flags=(-O2 -Wall -Wextra -Werror -fPIC)
link=(-shared -Wl,-z,defs,-z,max-page-size=16384 -Wl,-soname,libasmnotepad.so -Wl,--strip-all)
if [[ $variant != java ]]; then
    "$clang" "${flags[@]}" -c native/storage.c -o "$work/storage.o"
fi
case "$variant" in
    c)
        "$clang" "${flags[@]}" "${link[@]}" native/model.c "$work/storage.o" -o "$library"
        ;;
    cpp)
        "$clang++" "${flags[@]}" "${link[@]}" -std=c++20 -fno-exceptions -fno-rtti -static-libstdc++ \
            native/model.cpp "$work/storage.o" -o "$library"
        ;;
    ruby)
        : "${MRUBY_ROOT:?Set MRUBY_ROOT to the prepared mruby checkout}"
        "$MRUBY_ROOT/build/host/bin/mrbc" -Bshowdown_ruby_code -o "$work/ruby_code.c" ruby/model.rb
        "$clang" "${flags[@]}" "${link[@]}" -I native -I "$MRUBY_ROOT/include" -I "$work" \
            ruby/bridge.c "$work/ruby_code.c" "$work/storage.o" \
            "$MRUBY_ROOT/build/android/lib/libmruby.a" -lm -o "$library"
        ;;
    zig)
        : "${ZIG_CLI:=zig}"
        "$ZIG_CLI" build-obj -target aarch64-linux-android -O ReleaseFast -fPIC \
            -femit-bin="$work/zig.o" zig/model.zig
        "$clang" "${flags[@]}" "${link[@]}" native/foreign_bridge.c "$work/zig.o" "$work/storage.o" -o "$library"
        ;;
    go)
        : "${GO_CLI:=go}"
        GOOS=android GOARCH=arm64 CGO_ENABLED=1 CC="$clang" \
            "$GO_CLI" -C go build -buildvcs=false -buildmode=c-shared \
                -ldflags '-s -w -extldflags=-Wl,-soname,libgo_notes.so,-z,max-page-size=16384' \
                -o "$work/lib/arm64-v8a/libgo_notes.so" .
        "$clang" "${flags[@]}" "${link[@]}" native/foreign_bridge.c "$work/storage.o" \
            -L "$work/lib/arm64-v8a" -lgo_notes -o "$library"
        ;;
    mojo)
        : "${MOJO_CLI:=mojo}"
        "$MOJO_CLI" build --target-triple aarch64-unknown-linux-android26 --emit object \
            mojo/model.mojo -o "$work/mojo.o"
        "$clang" "${flags[@]}" "${link[@]}" -I native native/foreign_bridge.c "$work/mojo.o" "$work/storage.o" -o "$library"
        ;;
esac

(
    cd "$work"
    zip -q -j unsigned.apk dex/classes.dex
    if [[ -f lib/arm64-v8a/libasmnotepad.so ]]; then
        zip -q -9 unsigned.apk lib/arm64-v8a/*.so
    fi
)
"$tools/zipalign" -P 16 -f 4 "$work/unsigned.apk" "$work/aligned.apk"
if [[ ! -f "$signing" ]]; then
    "$keytool" -genkeypair -keystore "$work/debug.keystore" -storepass android \
        -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 \
        -validity 10000 -dname 'CN=Android Debug,O=Android,C=US'
    mv -n "$work/debug.keystore" "$signing"
fi
apk="$PWD/build/$variant-notepad.apk"
"$tools/apksigner" sign --ks "$signing" --ks-key-alias androiddebugkey \
    --ks-pass pass:android --key-pass pass:android --v4-signing-enabled false \
    --out "$work/signed.apk" "$work/aligned.apk"
"$tools/apksigner" verify "$work/signed.apk"
"$tools/zipalign" -c -P 16 4 "$work/signed.apk"
mv "$work/signed.apk" "$apk"
echo "$apk"
