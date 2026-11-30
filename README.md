# Notepad Showdown

Fourteen Android notepads implement the same basic workflow. Create a note, edit it, search the list, and reopen the saved text. The variants compare how the implementation and UI toolkit affect package size and behavior on a physical phone.

## Downloads

[Download the 14 signed Android APKs](packages/android/). The package index lists Android requirements, sizes, and SHA-256 checksums. [Build the apps from source](BUILDING.md).

## Phone benchmark

All 14 variants passed the open, edit, autosave, and reopen checks on a Moto G57 Power running Android 17 (ARM64). The launch comparison used 10 cold launches per app. The interaction run recorded frame timing, CPU usage, visible search updates, and save persistence.

**Best overall on this phone — Assembly Opt.** Its median cold launch was **197 ms**, idle PSS was **16.6 MiB**, and the visible search miss took **42.3 ms** at the median. Its launch p90 was **226 ms**. It passed the editing and persistence checks.

**Fastest launch and lowest memory — Rust no_std.** Its median launch was **187 ms** and idle PSS was **9.9 MiB**. Its median visible search miss took **66.7 ms**. Backspace failed during fixture cleanup, and the test note was recreated and verified.

[Launch, RAM, and compatibility](benchmarks/moto-g57-power/launch-ram.md) · [Frame times, CPU, search, and save](benchmarks/moto-g57-power/interactions.md) · [Raw samples](benchmarks/moto-g57-power/samples.json) · [Benchmark tools](benchmarks/tools/README.md)

## Implementations

| Variants | Source | UI and model |
| --- | --- | --- |
| Kotlin | [kotlin](kotlin/) | Android Canvas and text fields, Kotlin model |
| Flutter | [flutter](flutter/) | Flutter widgets, Dart model |
| Rust + Slint | [rust-slint](rust-slint/) | Slint UI, Rust model |
| Rust no_std | [rust-tiny](rust-tiny/) | NativeActivity and hand-drawn UI, Rust model |
| Assembly | [assembly](assembly/) | Java Android UI, AArch64 model and storage |
| Assembly Opt | [assembly-opt](assembly-opt/) | Java Android UI, optimized AArch64 search and deferred editor work |
| C, C++, Java, Ruby, Mojo, Go, Zig, C# | [language pack](language-pack/source/) | Shared Java Android UI for seven variants, Android Views for C# |

The [benchmark archive](benchmarks/) covers the earlier build-size, build-time, and native search experiments. Runtime results above describe the packages published here.
