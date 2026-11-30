# Notepad Showdown interaction benchmark

November 30, 2026 · Moto G57 Power · Android 17 (API 37) · ARM64 · USB ADB. The follow-up used the same installed builds and test note as the [launch and RAM benchmark](launch-ram.md).

## Frame times

The workload sent two batches of 24 alternating search keys, with Android instructed to wait 110 ms between keys. FrameTimeline reports actual app-frame duration where the renderer exposed it. The compositor column measures from buffer-ready to actual presentation and covers all 14 apps. That timing begins at a later point in the frame pipeline. [Perfetto FrameTimeline](https://perfetto.dev/docs/data-sources/frametimeline) · [Android SurfaceFlinger timestamps](https://android.googlesource.com/platform/frameworks/native/+/cb31cabec0411d3647be742d9be0605a4dcf6622/services/surfaceflinger/FrameTracker.cpp)

## CPU usage

Percentages are relative to one CPU core. They use the app main process’s accumulated user and system CPU time from Linux process counters divided by elapsed wall time. Idle is a 1.5-second window on the focused search screen. Active combines the two 24-key batches. The figures cover the app process and exclude separate system, compositor and keyboard processes.

## Search latency

A final key turned the matching benchmark-note title into a miss. Backspace restored the match in the standard run. Timing started on the phone immediately before issuing the input command and ended at the first recorded display frame showing the expected result. This includes input dispatch and capture and represents the visible result for the test note. [Android screen recording clock metadata](https://android.googlesource.com/platform/frameworks/av/+/master/cmds/screenrecord/screenrecord.cpp)

## Save latency

Each trial added or removed one digit at the end of the benchmark-note title, waited a measured interval, force-stopped the process, then reopened the note to check the title and original body. The persistence window uses the latest failed trial and earliest successful trial, with conservative timing around the input and force-stop commands. The interval includes autosave debounce and applies to process restart.

## Per-variant results

Frame and search timings are median / nearest-rank p90 in milliseconds, with the sample count in parentheses. Save timings show the persistence window in milliseconds and the trial count. A dash marks an unavailable measurement.

| Variant | App frame (ms) | Compositor ready→present (ms) | Idle app CPU | Active app CPU | Search hit→miss (ms) | Search miss→hit (ms) | Save window (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Assembly | 8.9 / 10.1 (48) | 23.9 / 29.2 (54) | 1.3% | 6.7% | 44.1 / 47.8 (4) | 49.3 / 50.8 (3) | 685–937 (3) |
| Assembly Opt | 9.0 / 10.2 (48) | 23.6 / 27.9 (55) | 0.6% | 6.6% | 42.3 / 48.4 (4) | 47.1 / 49.8 (3) | 690–920 (3) |
| C | 8.9 / 9.9 (48) | 23.8 / 29.0 (53) | 1.3% | 6.5% | 48.7 / 52.3 (4) | 47.1 / 50.1 (3) | 684–952 (3) |
| C++ | 8.6 / 10.5 (48) | 23.9 / 29.3 (53) | 1.3% | 6.6% | 47.4 / 49.8 (4) | 42.5 / 45.9 (3) | 691–935 (3) |
| Java | 8.7 / 10.5 (48) | 24.0 / 29.2 (53) | 1.3% | 6.6% | 47.3 / 48.8 (4) | 50.3 / 51.0 (3) | 685–927 (3) |
| Ruby | 8.8 / 10.0 (47) | 23.8 / 28.9 (53) | 1.3% | 7.0% | 44.1 / 50.1 (4) | 47.9 / 54.5 (3) | 686–913 (3) |
| Mojo | 8.7 / 9.9 (48) | 24.0 / 29.2 (53) | 1.3% | 6.9% | 45.4 / 51.4 (4) | 48.2 / 56.4 (3) | 686–916 (3) |
| Go | 9.0 / 10.4 (47) | 23.7 / 28.8 (53) | 0.6% | 7.1% | 42.2 / 44.1 (4) | 42.4 / 43.9 (3) | 685–919 (3) |
| Zig | 8.7 / 10.1 (48) | 23.9 / 29.4 (56) | 1.3% | 6.6% | 48.1 / 50.1 (4) | 45.8 / 48.1 (3) | 685–928 (3) |
| C# | 8.7 / 10.1 (47) | 13.6 / 28.3 (49) | 0.6% | 7.8% | 42.0 / 46.8 (4) | 48.1 / 48.6 (3) | 744–1004 (4) |
| Kotlin | 8.8 / 9.8 (49) | 23.9 / 29.1 (53) | 1.3% | 6.6% | 48.7 / 55.1 (4) | 42.0 / 54.1 (3) | 749–990 (4) |
| Rust no_std | — | 19.3 / 25.1 (30) | 2.6% | 6.8% | 66.7 / 70.4 (4) | — | 810–1084 (3) |
| Rust + Slint | — | 19.2 / 25.0 (54) | 1.9% | 7.1% | 43.2 / 45.3 (4) | 38.6 / 45.6 (3) | 634–869 (4) |
| Flutter | — | 24.7 / 27.8 (61) | 2.6% | 13.4% | 46.5 / 52.5 (4) | 45.4 / 49.6 (3) | 747–953 (4) |

## Measurement limits

- Rust no_std used the Clear control and retyped the query between miss trials. The return-to-hit timing was omitted for that input sequence.
- Rust no_std could add the save-test digit, but the tested Backspace routes did not remove it. The benchmark note was recreated with the original title and body, then verified after reopening.

[Raw frame, CPU, search and save samples](samples.json)
