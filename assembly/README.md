# Assembly Notepad

The fifth version of [Notepad Showdown](https://github.com/vbs-0/notepad-showdown), based on the Kotlin version's Canvas layout and Android text fields. It supports multiple notes, titles, multiline editing, title and body search, previews, recent-first ordering, deletion, word counts, and autosave after 800 ms of idle time or on leaving the editor or app.

The launcher label is **Assembly Notepad** and the package is `com.vbs.anotepad`. It installs alongside the other versions and gives this variant its own private note data. The APK targets ARM64, with a minimum of Android 8.0 (API 26).

## Implementation

- `src/native/notes.S` implements note lookup, ID allocation, the case-insensitive search loop, word counting, and the JNI interface to storage. Search uses the platform's Unicode case comparison.
- `src/native/storage.S` reads the private snapshot and writes through a synced temp file and atomic rename. Its file format is UTF-8 JSON, using the same fields as the Kotlin source.
- `src/java/` holds Android UI, keyboard integration, lifecycle and debounce callbacks, and the JSON codec. Android's built-in EditText provides the keyboard and text selection.
- `benchmark.py` measures build wall time, process cold start, idle PSS, installed APK bytes, and optional interaction frame statistics for all five variants.

## Build and install

The [package index](../packages/android/) includes the signed Assembly APK. Use Bash, a JDK 17 or 21, Android command-line tools, and ZIP utilities on Linux x86-64 or macOS. Set `ANDROID_HOME` to your SDK.

```sh
sdkmanager "platforms;android-35" "build-tools;35.0.0" "ndk;28.2.13676358"
cd assembly
./build.sh
adb install -r build/assembly-notepad.apk
```

The build runs R8 for the Java layer, links AArch64 assembly into an ELF shared library, and signs the APK for local installation. The compact APK compresses the native library in the download, and Android extracts it on install. To measure uncompressed, page-aligned packaging with the same code, run `ASSEMBLY_PACKAGING=aligned ./build.sh`. Keep `build/debug.keystore` if you want to install a later self-built version over your own build. The distributed APK uses a different local development key.

## Reproduce measurements

From the Showdown root, with build dependencies already installed:

```sh
python3 assembly/benchmark.py build --label assembly --cwd assembly --runs 3 \
  --apk build/assembly-notepad.apk -- ./build.sh
python3 assembly/benchmark.py build --label kotlin --cwd kotlin --runs 3 \
  --apk 'app/build/outputs/apk/release/*arm64*.apk' -- \
  gradle --offline --no-daemon clean assembleRelease
python3 assembly/benchmark.py device --runs 10 assembly kotlin rust-tiny rust-slint flutter
```

Use the same device, test dataset, screen state, and background conditions for each runtime run. The runner force-stops each app before launching it. Use test installs and save any open edits first. For frame stats, supply `--workload /path/to/script` before the variant names. The script receives the variant, ADB serial (or an empty string), and package. Use the same sequence of interactions for each variant. For CPU load, frame timing across native surfaces, and power, record an identical device-side trace for that workload.

On an x86-64 Linux host with the Android NDK and QEMU user-mode installed, `tests/run.sh` verifies the AArch64 JNI model and atomic storage using simulated Android objects.

See [the comparison](COMPARISON.md) for APK contents, measured host build timings, and source differences. The [phone benchmark](../benchmarks/moto-g57-power/launch-ram.md) includes the subsequent runtime measurements.
