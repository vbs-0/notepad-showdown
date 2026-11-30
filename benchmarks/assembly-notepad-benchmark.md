# Assembly Notepad A/B benchmark

This report records the original build and model runs. See the [physical phone results](moto-g57-power/launch-ram.md) for the later runtime benchmark.

Original Showdown APK `com.vbs.anotepad` and Assembly Notepad Opt `com.vbs.anotepad.fast`.

## All six signed ARM64 release outputs

| App | APK | Cached-dependency clean build |
| --- | ---: | ---: |
| Assembly original | 21,167 B | 4.075 s |
| Assembly Opt | 25,263 B | 4.062 s |
| Rust no_std | 33,544 B | 14.615 s |
| Kotlin | 34,257 B | 25.645 s |
| Rust + Slint | 7,213,832 B | 19.920 s |
| Dart + Flutter | 16,572,898 B | 39.467 s |

Assembly rows are fresh three-run medians from this session. The other four rows are the recorded release builds for [Showdown revision 8e4185f](https://github.com/vbs-0/notepad-showdown/tree/8e4185f871bb54280b8235c65d06c6f4ba1352da). Those are one build sample per app from the previous session. Packaging and signing are included. The two Assembly APKs use compact packaging.

## Native search

| Workload | Original median µs | Opt median µs | Original time ÷ Opt time | Java comparisons per query |
| --- | ---: | ---: | ---: | ---: |
| 64-char ASCII early hit | 0.68 | 0.39 | 1.77× | 1 → 0 |
| 64-char ASCII miss | 4.42 | 0.74 | 5.95× | 61 → 0 |
| 8192-char ASCII miss | 422.59 | 46.19 | 9.15× | 8,189 → 0 |
| 8192-char ASCII late hit | 437.46 | 42.68 | 10.25× | 8,189 → 0 |
| 8192-char ASCII repeated prefix | 816.25 | 291.18 | 2.80× | 8,187 → 0 |
| 8192-char mixed text ASCII miss | 528.21 | 477.62 | 1.11× | 8,189 → 8,189 |
| 8192-char Telugu query miss | 390.41 | 432.47 | 0.90× | 8,190 → 8,190 |
| 200-note mixed list | 6,002.82 | 1,861.45 | 3.22× | 101,240 → 20,360 |

The benchmark linked the original and optimized ARM64 assembly into one executable and ran it in QEMU user mode on a Linux x86-64 host. A C test table represented JNI strings and method calls. Its Unicode comparison is a test stub, and its per-position callbacks use C rather than ART. The timing scope is the search routine and these simulated calls. Text input, Android rendering, and real Java/JNI overhead are outside that timing scope.

Each case had one discarded warm-up and seven timed batches per build. Within each batch, the harness repeated each workload 35 to 12,000 times, alternated A/B order, ran on one pinned logical CPU, and checked the two search routines returned identical results for the fixtures. The mixed list contains 200 notes with 512 UTF-16 code units each. Every fifth note includes a Telugu code unit and 20 ASCII notes contain a hit near the end. The Unicode cases exercise fallback overhead. Their timing ranges overlap, so the apparent changes are inconclusive.

### Search sample ranges

| Workload | Original min–max µs | Opt min–max µs |
| --- | ---: | ---: |
| 64-char ASCII early hit | 0.67–1.02 | 0.37–0.61 |
| 64-char ASCII miss | 3.45–5.29 | 0.57–1.01 |
| 8192-char ASCII miss | 378.92–497.44 | 37.75–59.25 |
| 8192-char ASCII late hit | 378.12–515.63 | 38.62–56.88 |
| 8192-char ASCII repeated prefix | 730.30–1,023.16 | 276.23–428.33 |
| 8192-char mixed text ASCII miss | 391.79–683.96 | 403.16–641.33 |
| 8192-char Telugu query miss | 344.13–492.67 | 388.25–500.83 |
| 200-note mixed list | 5,037.34–7,968.35 | 1,445.79–2,188.92 |

## APK size and clean build

| Metric | Original | Opt |
| --- | ---: | ---: |
| Signed APK | 21,167 B | 25,263 B |
| Clean build, median of three | 4.075 s | 4.062 s |
| Clean build samples | 4.250 s, 4.034 s, 4.075 s | 4.525 s, 3.977 s, 4.062 s |

Both APKs were signed and packaged for ARM64. Timed rebuilds used the same SDK, NDK, JDK, and test signing key on a AMD EPYC 9V74 80-Core Processor host. Toolchains were installed and one warm-up build per variant was discarded. Each run recompiled and repackaged the app.

## Android runtime

The emulator installed assembly and did not produce a paired cold-start or memory benchmark.

The original Assembly app installed, and Android’s launch command timed out at 90 seconds. That command timeout yielded no startup measurement. No physical device appeared in ADB.

A six-app launch, RAM, CPU, frame pacing, typing, save-latency and battery ranking remains unavailable. APK sizes and build times measure separate parts of the workflow.

The source bundle’s device runner supports all six variants and can capture cold-start wall time, idle PSS, installed APK bytes, and frame stats for a supplied workload on one device.

```sh
python3 benchmark.py device --runs 10 assembly assembly-opt kotlin rust-tiny rust-slint flutter
```

Physical-device typing latency, frame pacing, and battery use remain unmeasured. The reported search timing excludes the effects of cached list redraws and debounced word counting, which are separate changes in the optimized UI.
