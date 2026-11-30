# Assembly Notepad Opt

An experimental build of the Assembly variant of [Notepad Showdown](https://github.com/vbs-0/notepad-showdown). It installs alongside the original as `com.vbs.anotepad.fast` and uses separate private note storage. Both builds use the same note layout and support multiple notes, titles, search, deletion, word counts, and autosave.

## Latency changes

- AArch64 scans ASCII title and body text directly, using NEON to check for code units outside ASCII. It uses Android's Unicode case comparison when the fast path cannot decide.
- List redraws reuse the current query's results. A query change or a change to the list's order invalidates the result.
- Keystroke callbacks mark the note dirty and schedule work. The word count refreshes after 120 ms without a body edit. The editor captures pending text before counting or saving. Autosave still waits 800 ms and editor exit or app pause flushes pending edits.

Android's Canvas and EditText provide platform drawing, font handling, keyboard and selection. The app continues to use Android's JSON implementation and Bionic file calls. Save serialization and the atomic disk commit still run synchronously when a save triggers.

## Build and verify

Use Bash, a JDK 17 or 21, ZIP utilities, and Android command-line tools. Set `ANDROID_HOME` to the SDK and run:

```sh
sdkmanager 'platforms;android-35' 'build-tools;35.0.0' 'ndk;28.2.13676358'
./build.sh
adb install build/assembly-notepad-opt.apk
```

The APK is ARM64 and requires Android API 26 or later. The [package index](../packages/android/) includes the signed compact APK. From an x86-64 Linux host with the specified NDK and QEMU user-mode, run `tests/run.sh` to exercise the ARM64 JNI model through a simulated JNI table.

The same 8,192-character ASCII search miss produced 8,189 Java `String.regionMatches` callbacks in the original build's native routine and zero in this build. That count measures one source of search overhead. The later [Moto G57 Power interaction benchmark](../benchmarks/moto-g57-power/interactions.md) measured visible search updates separately.

The benchmark runner can target both packages on one phone. It measures process cold start, idle PSS, installed APK bytes, and optional frame statistics for a supplied workload.

```sh
python3 benchmark.py device --runs 10 assembly assembly-opt
```
