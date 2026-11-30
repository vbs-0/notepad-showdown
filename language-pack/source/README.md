# Notepad Showdown language pack

This adds eight Android APKs to [Notepad Showdown](https://github.com/vbs-0/notepad-showdown). All eight support a private note list, title and multiline body editing, case-insensitive search, deletion, word counts, and autosave. Each has its own Android package and private notes, so the apps can be installed together.

| Variant | Package suffix | Main implementation |
| --- | --- | --- |
| C | c | C model and storage through JNI with the shared Java Android UI |
| C++ | cpp | C++ model through JNI with the shared Java UI and C storage |
| Java | java | The common Android UI and an all-Java model and storage implementation |
| Ruby | ruby | Ruby model bytecode in mruby, with a C JNI bridge and storage |
| Mojo | mojo | Mojo model compiled to an ARM64 Android object and linked by the NDK, with a C JNI bridge and storage |
| Go | go | Go model in a C-shared library with the Go runtime, with a C JNI bridge and storage |
| Zig | zig | Zig model compiled to an ARM64 Android object with a C JNI bridge and storage |
| C# | csharp | C# model, storage and Android Views through .NET for Android and Mono |

The common Java UI comes from Assembly Opt. C# uses the same feature set and Android text fields, with a layout made from Android Views rather than the Canvas list. Native model variants use Android's Java string comparison for Unicode search fallback. The C# variant uses .NET ordinal case-insensitive comparison. Both persist a UTF-8 JSON note list and sync a temporary file before replacing the saved snapshot.

## Build

Set `ANDROID_HOME` and `JAVA_HOME`. For the common build use JDK 17 or 21, Bash, ZIP utilities, and the Android command-line tools.

```sh
sdkmanager 'platforms;android-35' 'build-tools;35.0.0' 'ndk;28.2.13676358'
./build.sh c
./build.sh cpp
./build.sh java
```

- **Mojo:** Install Mojo 1.2.0 with the package installer, then run `./build.sh mojo`. Set `MOJO_CLI` if the compiler is outside PATH. This uses experimental cross-object generation, followed by an Android NDK link. The model calls no Mojo runtime APIs.
- **Go:** Use Go 1.25.5 or a compatible newer Go version and run `./build.sh go`. Set `GO_CLI` if needed.
- **Zig:** Use Zig 0.15.2 and run `./build.sh zig`. Set `ZIG_CLI` if needed.
- **Ruby:** Use mruby 3.4.0 source, host Ruby with Rake, GNU Make, a C compiler, Bison and gperf. Set `MRUBY_ROOT`, `MRUBY_CONFIG` to this project's absolute `ruby/config.rb`, and `SHOWDOWN_NDK_BIN` to the NDK prebuilt LLVM bin directory. Run `rake -j4` in the mruby source directory and then `./build.sh ruby` here. The app bundles the mruby interpreter and uses bytecode compiled by the host mrbc.
- **C#:** Install the .NET 10 SDK and run `dotnet workload install android`. Install `platforms;android-36` and `build-tools;36.0.0`, then run `./build-csharp.sh`. The tested .NET SDK was 10.0.404. A restricted build worker needed the local in-process trimmer override. To reproduce that workaround, set `SHOWDOWN_TRIMMER_ASSEMBLY` to the full path of the restored SDK's `ILLink.Tasks.dll` under `tools/net`.

The signed APKs are written to `build/`. Download the benchmark APKs from the [package index](../../packages/android/). Compiler installations and private signing keys are local dependencies. The C# APK uses a development certificate from the .NET Android build.

## Tests and benchmarks

`tests/native-check.sh` runs the model fixture through a test JNI table under ARM64 QEMU for C, C++, Ruby, Mojo and Zig. Set `QEMU_AARCH64` to the emulator if needed. Set `SHOWDOWN_BENCH=1` to capture repeated timings for the ASCII search miss. It also accepts `assembly-opt` with `SHOWDOWN_ASSEMBLY_SOURCE` pointing to that project.

`tests/java-check.sh` runs the Java model with a host stub for the Android directory sync call. `go -C go test` and `dotnet run --project tests/csharp/ModelCheck.csproj` run model checks under their host runtimes.

The device runner accepts all 14 variant IDs. After installing the selected APKs on the same Android device, it records cold-start wall time, idle PSS and installed APK bytes. Provide an optional workload script to collect per-variant frame statistics.

```sh
python3 benchmark.py device --runs 10 assembly assembly-opt c cpp java ruby mojo go zig csharp kotlin rust-tiny rust-slint flutter
```
