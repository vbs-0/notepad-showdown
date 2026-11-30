# Build Notepad Showdown

The [package index](packages/android/) lists the exact builds used in the phone benchmark. Rebuilds depend on compiler versions and signing keys. Use your own development signing key for local builds.

## Kotlin and Flutter

Set `ANDROID_HOME` to your Android SDK and use JDK 17 or 21. Install Android platform 35 for Kotlin. From the repository root, use Gradle 8.14 for the Kotlin project. For Flutter, install the Flutter SDK and the Android SDK platform it requests.

```sh
gradle -p kotlin :app:assembleRelease
cd flutter
flutter pub get
flutter build apk --release
```

The Flutter command produces the universal APK at `flutter/build/app/outputs/flutter-apk/app-release.apk` when viewed from the repository root. The Kotlin output is in `kotlin/app/build/outputs/apk/release/`.

## Rust no_std and Rust + Slint

Install the Rust Android ARM64 target, `cargo-ndk`, Android NDK `28.2.13676358`, Android platform 35 and build tools 36.0.0. Set `JAVA_HOME` and `ANDROID_HOME`, then run this from either Rust project’s directory.

```sh
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
export ANDROID_JAR="$ANDROID_HOME/platforms/android-35/android.jar"
export ANDROID_BUILD_TOOLS_VERSION=36.0.0
rustup target add aarch64-linux-android
cargo ndk --platform 26 -t arm64-v8a -o android/app/src/main/jniLibs build --release --locked
gradle -p android :app:assembleRelease
```

On Windows with the GNU Rust toolchain, put the MinGW `gcc` on `PATH`. Use `cargo +stable-x86_64-pc-windows-gnu ndk` and install the Android target for that toolchain. `ANDROID_JAR` explicitly locates the Android classes during the Slint build.

The ARM64 package is written to `android/app/build/outputs/apk/release/app-arm64-v8a-release-unsigned.apk` under the selected Rust project. Sign it with Android SDK build-tools before sideloading.

```sh
apksigner sign --ks /path/to/development.keystore \
  --out notepad-release.apk android/app/build/outputs/apk/release/app-arm64-v8a-release-unsigned.apk
apksigner verify notepad-release.apk
```

## Assembly, Assembly Opt, and language pack

- [Assembly build and host tests](assembly/README.md)
- [Assembly Opt build and host tests](assembly-opt/README.md)
- [C, C++, Java, Ruby, Mojo, Go, Zig, and C# toolchains and tests](language-pack/source/README.md)

The Assembly and common language-pack build scripts use Linux or macOS Android SDK tools. The language pack includes [third-party notices](language-pack/notices/).
