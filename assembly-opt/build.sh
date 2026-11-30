#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}
if [[ -z "$sdk" ]]; then
    echo "Set ANDROID_HOME to an Android SDK with platform 35, build tools 35.0.0 and NDK 28.2.13676358." >&2
    exit 1
fi

tools="$sdk/build-tools/35.0.0"
android_jar="$sdk/platforms/android-35/android.jar"
ndk="$sdk/ndk/28.2.13676358"
case "$(uname -s)" in
    Linux) ndk_host=linux-x86_64 ;;
    Darwin) ndk_host=darwin-x86_64 ;;
    *) echo "Run this script on Linux or macOS." >&2; exit 1 ;;
esac
clang="$ndk/toolchains/llvm/prebuilt/$ndk_host/bin/aarch64-linux-android26-clang"
javac=${JAVA_HOME:+$JAVA_HOME/bin/}javac
keytool=${JAVA_HOME:+$JAVA_HOME/bin/}keytool
java=${JAVA_HOME:+$JAVA_HOME/bin/}java
packaging=${ASSEMBLY_PACKAGING:-compact}
case "$packaging" in
    compact) apk_name=assembly-notepad-opt.apk ;;
    aligned) apk_name=assembly-notepad-opt-aligned.apk ;;
    *) echo "ASSEMBLY_PACKAGING must be compact or aligned." >&2; exit 1 ;;
esac

mkdir -p build
temp=$(mktemp -d "$PWD/build/work.XXXXXXXX")
trap 'rm -rf -- "$temp"' EXIT
mkdir -p "$temp"/{classes,dex,lib/arm64-v8a}
cp src/AndroidManifest.xml "$temp/AndroidManifest.xml"
if [[ $packaging == compact ]]; then
    sed 's/android:extractNativeLibs="false"/android:extractNativeLibs="true"/' \
        src/AndroidManifest.xml > "$temp/AndroidManifest.xml"
fi

"$tools/aapt2" compile --dir src/res -o "$temp/resources.zip"
"$tools/aapt2" link -I "$android_jar" --manifest "$temp/AndroidManifest.xml" \
    -o "$temp/unsigned.apk" "$temp/resources.zip"

"$javac" --release 8 -classpath "$android_jar" -d "$temp/classes" \
    src/java/com/vbs/anotepad/*.java
"$java" -cp "$tools/lib/d8.jar" com.android.tools.r8.R8 --release --min-api 26 \
    --lib "$android_jar" --pg-conf r8.pro --output "$temp/dex" \
    "$temp"/classes/com/vbs/anotepad/*.class
"$clang" -shared -fPIC -O2 -Wl,-z,defs,-z,max-page-size=16384 \
    -Wl,-soname,libasmnotepad.so -Wl,--strip-all \
    src/native/notes.S src/native/storage.S -o "$temp/lib/arm64-v8a/libasmnotepad.so"

(
    cd "$temp"
    zip -q -j unsigned.apk dex/classes.dex
    if [[ $packaging == aligned ]]; then
        zip -q -0 unsigned.apk lib/arm64-v8a/libasmnotepad.so
    else
        zip -q -9 unsigned.apk lib/arm64-v8a/libasmnotepad.so
    fi
)
"$tools/zipalign" -P 16 -f 4 "$temp/unsigned.apk" "$temp/aligned.apk"

keystore="$PWD/build/debug.keystore"
if [[ ! -f "$keystore" ]]; then
    "$keytool" -genkeypair -keystore "$temp/debug.keystore" -storepass android \
        -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 \
        -validity 10000 -dname 'CN=Android Debug,O=Android,C=US'
    mv -n "$temp/debug.keystore" "$keystore"
fi
"$tools/apksigner" sign --ks "$keystore" --ks-key-alias androiddebugkey \
    --ks-pass pass:android --key-pass pass:android --v4-signing-enabled false \
    --out "$temp/signed.apk" "$temp/aligned.apk"
"$tools/apksigner" verify "$temp/signed.apk"
"$tools/zipalign" -c -P 16 4 "$temp/signed.apk"
mv "$temp/signed.apk" build/$apk_name
echo "Built $PWD/build/$apk_name"
