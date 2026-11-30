# Notepad Showdown language expansion

This report records the original build and model runs. See the [physical phone results](moto-g57-power/launch-ram.md) for the later runtime benchmark.

Eight additional APKs bring the Showdown to 14 APK variants, counting the original four and the two earlier Assembly builds.

## New Android packages

| Variant | Signed APK bytes | Warm rebuild | DEX bytes | ARM64 ELF bytes |
| --- | ---: | ---: | ---: | ---: |
| C | 25,263 | 4.787 s | 16,076 | 8,792 |
| C++ | 25,263 | 4.856 s | 16,076 | 8,504 |
| Java | 21,067 | 4.236 s | 18,040 | 0 |
| Ruby + mruby | 189,103 | 4.422 s | 16,076 | 424,792 |
| Mojo | 25,263 | 7.672 s | 16,076 | 9,280 |
| Go | 516,881 | 5.156 s | 16,076 | 1,205,064 |
| Zig | 25,263 | 4.304 s | 16,076 | 9,776 |
| C# + .NET Android | 3,196,306 | 17.800 s | 23,540 | 6,767,104 |

The signed package totals include APK overhead. DEX and ELF columns show bytes before ZIP compression. C, C++, Mojo and Zig can have equal APK totals even when their native library payloads differ. Java is ABI-neutral. All other new builds package ARM64 native code.

Build timing was one sequential timed rebuild on one Linux x86-64 host per new app, with previously installed tools and caches. The common build recompiles the application and repackages and signs the APK. The Go build can reuse its Go cache. The Ruby build uses a prebuilt mruby interpreter and recompiles the note bytecode. The C# run follows a project clean and includes trimming and development signing. Initial setup and runtime library compilation are excluded.

C, C++, Ruby, Mojo, Go, and Zig use the Assembly Opt Java UI and C storage shim. Java implements the model and storage in Java. C# uses .NET Android and Mono with the same feature set and Android Views for its list and editor. The different stacks exercise different launch paths.

## Native search test

| Variant | ASCII miss median µs | Min–max µs |
| --- | ---: | ---: |
| Assembly Opt | 38.30 | 37.70–43.21 |
| C | 42.19 | 41.95–43.95 |
| C++ | 51.90 | 50.77–55.44 |
| Ruby + mruby | 27,415.83 | 26,356.37–28,164.14 |
| Mojo | 64.82 | 63.74–67.78 |
| Zig | 58.18 | 54.70–67.26 |

The six routines ran the same 8,192-character ASCII miss under user-mode ARM64 QEMU with mocked JNI. One CPU was pinned. Each variant discarded a warm-up batch and timed seven batches of 350 searches. Android ART, actual JNI, rendering, keyboard input and storage were outside the timing scope. Go, Java and C# have host functional test results and are omitted from this ARM64 search table.

## Verification and device metrics

All eight APK signatures, package names and launchable Activities were inspected. C, C++, Ruby, Mojo and Zig passed the same emulated ARM64 JNI fixture for ID lookup, ASCII and Unicode search cases, word counts and failed-save preservation. Java, C# and Go passed host model checks. The Mojo ARM64 object was linked by the Android NDK with no Mojo runtime dependency in the APK.

ADB listed no connected phone. No launch, idle RAM, CPU, frames, battery or typing latency timings were collected for these APKs. The source includes the same-device runner for all 14 variants.

## Earlier release APKs

| Variant | Signed APK | Recorded build |
| --- | ---: | ---: |
| Assembly original | 21,167 B | 4.075 s |
| Assembly Opt | 25,263 B | 4.062 s |
| Rust no_std | 33,544 B | 14.615 s |
| Kotlin | 34,257 B | 25.645 s |
| Rust + Slint | 7,213,832 B | 19.920 s |
| Dart + Flutter | 16,572,898 B | 39.467 s |

Earlier figures come from the preceding Showdown and Assembly A/B results. They are retained for reference from their separate build sessions.
