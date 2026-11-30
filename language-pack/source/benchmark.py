#!/usr/bin/env python3
"""Run repeatable build and Android device measurements for Notepad Showdown."""

import argparse
import glob
import json
import re
import shlex
import statistics
import subprocess
import sys
import time
from pathlib import Path


VARIANTS = {
    "assembly-opt": ("com.vbs.anotepad.fast", "com.vbs.anotepad.MainActivity"),
    "assembly": ("com.vbs.anotepad", ".MainActivity"),
    "c": ("com.vbs.anotepad.c", "com.vbs.anotepad.MainActivity"),
    "cpp": ("com.vbs.anotepad.cpp", "com.vbs.anotepad.MainActivity"),
    "java": ("com.vbs.anotepad.java", "com.vbs.anotepad.MainActivity"),
    "ruby": ("com.vbs.anotepad.ruby", "com.vbs.anotepad.MainActivity"),
    "mojo": ("com.vbs.anotepad.mojo", "com.vbs.anotepad.MainActivity"),
    "go": ("com.vbs.anotepad.go", "com.vbs.anotepad.MainActivity"),
    "zig": ("com.vbs.anotepad.zig", "com.vbs.anotepad.MainActivity"),
    "csharp": ("com.vbs.anotepad.csharp", ".MainActivity"),
    "kotlin": ("com.vbs.knotepad", ".MainActivity"),
    "flutter": ("com.vbs.dnotepad", ".MainActivity"),
    "rust-tiny": ("com.vbs.tinynotepad", "android.app.NativeActivity"),
    "rust-slint": ("com.vbs.notepad", ".MainActivity"),
}


def summary(samples):
    if not samples:
        return None
    return {
        "samples": samples,
        "median": statistics.median(samples),
        "min": min(samples),
        "max": max(samples),
    }


def build(args):
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        raise SystemExit("Pass the build command after --")
    cwd = Path(args.cwd).resolve()
    clean = shlex.split(args.clean) if args.clean else None
    samples = []
    for index in range(args.runs):
        if clean:
            subprocess.run(clean, cwd=cwd, check=True, stdout=sys.stderr)
        start = time.monotonic()
        subprocess.run(command, cwd=cwd, check=True, stdout=sys.stderr)
        elapsed = round(time.monotonic() - start, 3)
        samples.append(elapsed)
        print(f"Run {index + 1}: {elapsed:.3f} s", file=sys.stderr, flush=True)
    apks = {}
    for pattern in args.apk:
        for artifact in sorted(glob.glob(str(cwd / pattern))):
            path = Path(artifact)
            apks[str(path.relative_to(cwd))] = path.stat().st_size
    if args.apk and not apks:
        raise SystemExit("No APK matched --apk")
    return {"label": args.label, "build_seconds": summary(samples), "apk_bytes": apks}


def device(args):
    prefix = [args.adb]
    if args.serial:
        prefix += ["-s", args.serial]

    def shell(*command):
        return subprocess.check_output(prefix + ["shell", *command], text=True, timeout=90)

    def measure(variant):
        package, activity = VARIANTS[variant]
        paths = [line.removeprefix("package:") for line in shell("pm", "path", package).splitlines()
                 if line.startswith("package:")]
        if not paths:
            raise SystemExit(f"{variant} is not installed")
        files = {Path(path).name: int(shell("stat", "-c", "%s", shlex.quote(path))) for path in paths}
        starts, memory = [], []
        for _ in range(args.runs):
            shell("am", "force-stop", package)
            output = shell("am", "start", "-W", "-n", f"{package}/{activity}")
            timing = re.search(r"^TotalTime:\s+(\d+)", output, re.M)
            if "Status: ok" not in output or not timing:
                raise SystemExit(f"Startup measurement failed for {variant}\n{output}")
            starts.append(int(timing.group(1)))
            time.sleep(args.settle)
            info = shell("dumpsys", "meminfo", package)
            pss = re.search(r"TOTAL PSS:\s+([\d,]+)", info)
            if not pss:
                # Older Android versions label the table's first column TOTAL.
                pss = re.search(r"^\s*TOTAL\s+([\d,]+)\s", info, re.M)
            if not pss:
                raise SystemExit(f"Could not read PSS for {variant}\n{info}")
            memory.append(int(pss.group(1).replace(",", "")))

        result = {
            "total_time_ms": summary(starts),
            "idle_pss_kib": summary(memory),
            "installed_apk_files_bytes": files,
            "installed_apks_total_bytes": sum(files.values()),
        }
        if args.workload:
            shell("dumpsys", "gfxinfo", package, "reset")
            subprocess.run([args.workload, variant, args.serial or "", package], check=True)
            frames = shell("dumpsys", "gfxinfo", package, "framestats")
            total = re.search(r"Total frames rendered:\s*(\d+)", frames)
            jank = re.search(r"Janky frames:\s*(\d+)", frames)
            result["gfxinfo_frames"] = int(total.group(1)) if total else None
            result["gfxinfo_janky_frames"] = int(jank.group(1)) if jank else None
            sample_path = Path(f"{variant}-framestats.txt")
            sample_path.write_text(frames)
            result["gfxinfo_trace"] = str(sample_path)
        return result

    return {
        "device": shell("getprop", "ro.product.model").strip(),
        "android": shell("getprop", "ro.build.version.release").strip(),
        "abi": shell("getprop", "ro.product.cpu.abi").strip(),
        "variants": {variant: measure(variant) for variant in args.variants},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    build_args = commands.add_parser("build")
    build_args.add_argument("--label", required=True)
    build_args.add_argument("--cwd", default=".")
    build_args.add_argument("--runs", type=int, default=3)
    build_args.add_argument("--clean", help="Command run before each timed build")
    build_args.add_argument("--apk", action="append", default=[])
    build_args.add_argument("command", nargs=argparse.REMAINDER)
    device_args = commands.add_parser("device")
    device_args.add_argument("--adb", default="adb")
    device_args.add_argument("--serial")
    device_args.add_argument("--runs", type=int, default=5)
    device_args.add_argument("--settle", type=float, default=2)
    device_args.add_argument("--workload", help="Executable called as WORKLOAD variant serial package")
    device_args.add_argument("variants", nargs="+", choices=VARIANTS)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    if args.mode == "device" and args.settle < 0:
        parser.error("--settle cannot be negative")
    print(json.dumps(build(args) if args.mode == "build" else device(args), indent=2))


if __name__ == "__main__":
    main()
