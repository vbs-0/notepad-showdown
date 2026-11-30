# Notepad Showdown with Assembly

This report records the original build and model runs. See the [physical phone results](../benchmarks/moto-g57-power/launch-ram.md) for the later runtime benchmark.

Reference revision [8e4185f](https://github.com/vbs-0/notepad-showdown/tree/8e4185f871bb54280b8235c65d06c6f4ba1352da). The Assembly version uses the Kotlin version's list and editor layout and implements the same core workload. All five implementations have local notes, titles and bodies, search, deletion, and delayed autosave. The Assembly version also shows explicit save and load errors and uses Unicode whitespace for its word count.

## APK and build measurements

| Variant | Signed APK | Clean app build | App source lines | Declared app dependencies |
| --- | ---: | ---: | ---: | --- |
| Assembly + Java Android UI | 21,167 B | 4.250 s | 1,111 | Android SDK and Bionic system APIs |
| Kotlin | 34,257 B | 25.645 s | 504 | Kotlin standard library and Android SDK |
| Rust without std | 33,544 B | 14.615 s | 2,141 | `linked_list_allocator` and Android system APIs |
| Rust + Slint | 7,213,832 B | 19.920 s | 765 | Slint, Serde, and Serde JSON |
| Dart + Flutter | 16,572,898 B | 39.467 s | 568 | Flutter SDK, Cupertino Icons, and Path Provider |

All APK sizes are from signed, ARM64 release builds. Build tests ran on one Linux x86-64 host with an AMD EPYC 9V74 and nine visible CPUs. Toolchains were installed and dependency caches were populated first. Timed builds include APK assembly and development signing. Gradle also includes its startup, lint and, where configured, shrinking. Rust rebuilds the app crate and packages its ARM64 library while reusing compiled dependencies. The Assembly median is from 4.250, 4.150 and 4.361 seconds. Each other timed row is one sample. Native-only rebuilds took 1.18 seconds for tiny Rust and 7.14 seconds for Slint in those runs. Full initial Slint native compilation separately took 3m 33s while building on this host. First-time setup costs and end-user performance require separate measurements.

Source counts are physical lines in app source and the Android launcher, including Slint UI markup and including comments and blanks. Build scripts, manifests, XML resources, tests and generated files are excluded. Assembly contributes 581 lines of AArch64 and 530 of Java.

APK size includes the signature, ZIP padding and resources. The unsigned tiny Rust APK was 24,689 B. Its signed counterpart measured 33,544 B. With an uncompressed and 16 KiB-aligned native library, the exact same Assembly source builds to **33,455 B**. Packaging alone added **12,288 B** to this APK. The compact Assembly APK extracts its compressed library at install time, so download bytes and installed disk use measure different things.

APK entries before ZIP compression account for much of the size difference.

| Variant | DEX bytes | ARM64 ELF bytes |
| --- | ---: | ---: |
| Assembly | 15,440 | 7,096 |
| Kotlin | 29,616 | 0 |
| Rust without std | 1,584 | 38,184 |
| Rust + Slint | 1,764 | 14,194,784 |
| Dart + Flutter | 522,336 | 16,039,216 |

Assembly and Kotlin use Android API 26 as the minimum and target 34. Both Rust apps use minimum 26 and target 35. Flutter uses minimum 24 and target 36. The Kotlin artifact has no ABI-specific library.

## How the apps work

| Variant | UI and input | Storage and save behavior | Build and maintenance scope |
| --- | --- | --- | --- |
| Assembly | Android Canvas for the list and decorations, platform EditText for search, title and body. The AArch64 core handles ID allocation and lookup, search, word count and disk I/O. | Shared Kotlin JSON field layout. Syncs a temporary file then atomically renames it. Saves after 800 ms and flushes when leaving the editor or app. Surfaces read and write failures. | Java and Android resources plus AArch64, JNI, manual calling conventions and ABI-specific builds. Android ARM64 in this project. |
| Kotlin | Android Canvas and EditText, with the application and UI logic in one activity. | Writes JSON directly to its final path after 800 ms and flushes when leaving the editor or app. | Uses the Android toolkit already on the device. A small source tree and one Android build pipeline. |
| Rust without std | NativeActivity and direct JNI calls into Android Canvas. A hidden EditText provides IME input while Rust draws visible fields. | Binary snapshot, temp-file replacement and 800 ms delayed saves. Search uses ASCII case folding. Fixed-size JNI text buffers constrain long text. | Small native dependencies. Owns layout, hit testing, runtime glue and native text transfer in Rust. |
| Rust + Slint | Declarative Slint UI plus its input and rendering stack. A small Android launcher starts the Rust library. | JSON with temporary-file replacement. A 700 ms timer debounces edits. | Less handwritten UI code, with the Slint toolchain and renderer included. The repository also provides a desktop entry point. |
| Dart + Flutter | Flutter widgets, text editing and a bundled rendering engine. | Asynchronous JSON writes to the final file, with a roughly 800 ms save timer. The save method catches file exceptions internally. | Shared Flutter UI across supported targets, plus Dart tooling and Android packaging through Gradle. |

The Kotlin and Assembly ports paint list rows and some controls on Canvas. Existing text inputs have native accessibility behavior, while Canvas controls need their own accessibility semantics. Tiny Rust additionally manages offsets between its displayed text and the hidden input field. Those are implementation differences relevant to IME behavior, Unicode, text selection and long notes.

Hardware-independent APK observations cover downloaded bytes, code size, library composition, and successful build times. ARM64 native tests passed for ID allocation, lookup, text search, Unicode word counts, reading larger snapshots, and preservation of the existing note after a failed write. These tests use simulated JNI objects. The Android software emulator exited before the app UI test completed.

## Device measurements

Cold start, idle memory, typing latency, frame pacing, CPU and energy remain unmeasured across the variants. Run each version on the same ARM64 phone with the same note set. The included `benchmark.py device` collects cold-start `TotalTime`, idle PSS, and installed APK bytes. It can run a shared interaction workload and retain Android frame statistics. For runs that include custom native surfaces, capture device-side frame timing, CPU and power traces with the same interaction sequence.

A representative workload includes a fresh launch, opening a note with multilingual text, typing and pasting, searching a full list, scrolling, saving, reopening, and deleting a test note. The runtime comparisons should record elapsed time and failures as well as averages.
