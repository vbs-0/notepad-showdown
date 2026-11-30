# Phone benchmark tools

The [published dataset](../moto-g57-power/samples.json) came from a Moto G57 Power on Android 17. The runner uses ADB and Windows PowerShell for on-screen OCR. Install Python with Pillow, NumPy, and OpenCV for the interaction and search tools. The frame collector also needs [Perfetto Trace Processor](https://perfetto.dev/docs/reference/trace-processor-cli).

Install the matching [signed packages](../../packages/android/) on an authorized test phone. Use the reference phone in portrait at 1080 × 2400 and 390 dpi for the interaction, video, and save scripts. The fixture and save commands create or edit a benchmark note. Run them on test installs with no previous copy of the benchmark fixture. Keep the phone awake and unlocked during the run. Run one workload at a time.

From the repository root in PowerShell:

```powershell
$serial = 'YOUR_ADB_SERIAL'
$traceProcessor = 'C:/path/to/trace_processor_shell.exe'
$variants = @((Get-Content packages/android/manifest.json -Raw | ConvertFrom-Json).variant)
adb devices -l
python benchmarks/tools/phone_benchmark.py fixture @variants --serial $serial
python benchmarks/tools/phone_benchmark.py measure @variants --serial $serial --runs 10
python benchmarks/tools/interaction_benchmark.py @variants --serial $serial --trace-processor $traceProcessor
python benchmarks/tools/video_search_benchmark.py @variants --serial $serial
python benchmarks/tools/video_search_benchmark.py rust-tiny --serial $serial --use-clear
python benchmarks/tools/save_benchmark.py @variants --serial $serial
```

The benchmark writes to `benchmarks/runs/` by default. Set `NOTEPAD_BENCHMARK_DIR` to give a run its own output path. Use `--resume` with the same variants, order, and round count to resume a partial `measure` run. The interaction runner’s screenshot readings are diagnostic. The published search comparison uses the separate video runner’s device timestamps.
