# Signed Android APKs

These are the exact signed packages used for the [Moto G57 Power benchmark](../../benchmarks/moto-g57-power/launch-ram.md). The package IDs are distinct, so the variants can be installed alongside one another.

Native packages include ARM64. Java and Kotlin are ABI-neutral, and Flutter also includes ARMv7 and x86-64. The table shows the minimum Android API declared by each APK.

| APK | Package ID | Minimum API | Bytes | Source |
| --- | --- | ---: | ---: | --- |
| [Assembly](assembly.apk?raw=1) | `com.vbs.anotepad` | 26 | 21,167 | [Source](../../assembly/) |
| [Assembly Opt](assembly-opt.apk?raw=1) | `com.vbs.anotepad.fast` | 26 | 25,263 | [Source](../../assembly-opt/) |
| [C](c.apk?raw=1) | `com.vbs.anotepad.c` | 26 | 25,263 | [Source](../../language-pack/source/native/) |
| [C++](cpp.apk?raw=1) | `com.vbs.anotepad.cpp` | 26 | 25,263 | [Source](../../language-pack/source/native/) |
| [Java](java.apk?raw=1) | `com.vbs.anotepad.java` | 26 | 21,067 | [Source](../../language-pack/source/java/) |
| [Ruby](ruby.apk?raw=1) | `com.vbs.anotepad.ruby` | 26 | 189,103 | [Source](../../language-pack/source/ruby/) |
| [Mojo](mojo.apk?raw=1) | `com.vbs.anotepad.mojo` | 26 | 25,263 | [Source](../../language-pack/source/mojo/) |
| [Go](go.apk?raw=1) | `com.vbs.anotepad.go` | 26 | 516,881 | [Source](../../language-pack/source/go/) |
| [Zig](zig.apk?raw=1) | `com.vbs.anotepad.zig` | 26 | 25,263 | [Source](../../language-pack/source/zig/) |
| [C#](csharp.apk?raw=1) | `com.vbs.anotepad.csharp` | 26 | 3,196,306 | [Source](../../language-pack/source/csharp/) |
| [Kotlin](kotlin.apk?raw=1) | `com.vbs.knotepad` | 26 | 34,257 | [Source](../../kotlin/) |
| [Rust no_std](rust-tiny.apk?raw=1) | `com.vbs.tinynotepad` | 26 | 33,544 | [Source](../../rust-tiny/) |
| [Rust + Slint](rust-slint.apk?raw=1) | `com.vbs.notepad` | 26 | 7,213,832 | [Source](../../rust-slint/) |
| [Flutter](flutter.apk?raw=1) | `com.vbs.dnotepad` | 24 | 16,938,208 | [Source](../../flutter/) |

Verify downloads with [SHA256SUMS](SHA256SUMS). The [manifest](manifest.json) also records the signing certificate fingerprints and launcher activities.

To install one variant, replace the serial with the value from `adb devices -l`.

```sh
adb -s YOUR_ADB_SERIAL install packages/android/assembly-opt.apk
```

Android checks the signing certificate when an existing package or its retained app data is present. A locally rebuilt APK can use a different certificate.
