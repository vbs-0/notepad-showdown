# Notepad Showdown on Moto G57 Power

November 30, 2026. Android 17 (API 37), ARM64, connected over USB. The display ran at 1080 × 2400 with a density of 390 dpi.

## ADB and builds

ADB initially listed no device. After the phone connected, it reported one authorized USB device. Nine APKs from the handoff installed successfully. The original Assembly APK already on the phone matched the handoff APK byte for byte.

The installed Kotlin and Flutter release APKs matched existing local builds byte for byte. The Flutter APK contains three ABIs and ran its ARM64 code on this phone. Both Rust apps were rebuilt as ARM64 release APKs from the handoff sources and installed as updates with the existing signing certificate. The test preserved existing notes and left the benchmark note in each app.

## Method

- Each round ran one cold launch per variant in a seeded, shuffled order. ADB force-stopped the package before `am start -W`. Launch time is Android's reported `TotalTime` for `LaunchState: COLD`. The p90 uses the nearest-rank method.
- Idle RAM is the app's proportional set size (PSS) 1.5 seconds after cold launch on the note list. Active RAM samples come from rounds 2, 5 and 8, one second after focusing the benchmark note's body with the keyboard visible. The table reports median PSS in MiB.
- The test created and typed the same note in each app, waited for autosave, force-stopped the process and reopened the note. The Android UI hierarchy verified both fields in 12 apps. Screen OCR verified the title and all body words in the two Rust apps. Existing note libraries may contain additional notes.
- CPU, frame pacing, search and save latency, and energy use were outside this run.

## Results

The run resumed after the PC shutdown using the original sample order. The first session captured 107 launches and the resumed session captured 33. The phone stayed connected by USB in both sessions.

### Launch time

Rust no_std had the lowest median cold launch at 187 ms, with a p90 of 230 ms. Each variant contributed 10 cold launches.

### RAM

Rust no_std had the lowest median idle PSS at 9.9 MiB. Rust no_std had the lowest median editor PSS at 17.7 MiB. Each variant contributed 10 list-screen samples and three editor samples.

### Compatibility

All 14 variants passed launch, edit, autosave and reopen on this phone.

### Per-variant measurements

| Variant | Cold launch median (ms) | Cold launch p90 (ms) | Idle PSS median (MiB) | Editor PSS median (MiB) | Compatibility |
| --- | ---: | ---: | ---: | ---: | --- |
| Rust no_std | 187 | 230 | 9.9 | 17.7 | Passed |
| Assembly | 196.5 | 268 | 16.8 | 41.6 | Passed |
| Assembly Opt | 197 | 226 | 16.6 | 40.5 | Passed |
| C | 202.5 | 241 | 16.6 | 40.5 | Passed |
| Zig | 204.5 | 226 | 16.5 | 40.2 | Passed |
| Java | 206.5 | 241 | 16.6 | 40.7 | Passed |
| Mojo | 209 | 233 | 16.6 | 40.5 | Passed |
| Kotlin | 218.5 | 240 | 16.6 | 40.4 | Passed |
| Go | 220.5 | 241 | 18.3 | 42.2 | Passed |
| Ruby | 223.5 | 228 | 16.7 | 40.6 | Passed |
| C++ | 227 | 238 | 16.7 | 42.4 | Passed |
| Rust + Slint | 236 | 250 | 58.9 | 71.5 | Passed |
| Flutter | 447.5 | 570 | 105.0 | 123.4 | Passed |
| C# | 630 | 654 | 46.3 | 54.8 | Passed |

[Raw samples and compatibility evidence](samples.json) · [APK manifest and checksums](../../packages/android/)

[Frame times, CPU, search and save follow-up](interactions.md)
