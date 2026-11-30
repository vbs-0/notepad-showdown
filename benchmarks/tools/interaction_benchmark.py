"""Measure visible search updates, Android frame timelines and process CPU on the Showdown phone."""

import argparse
import csv
import io
import re
import shlex
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

from phone_benchmark import Phone, ROOT, TITLE, VARIANTS, append_record, screen_line


TRACE_NAME = '/data/misc/perfetto-traces/notepad-showdown-interaction.perfetto-trace'
TRACE_MS = 6400
KEYPRESS_BATCH = ' '.join(['54', '67'] * 12)


def screenshot(phone):
    png = subprocess.check_output(phone.prefix + ['exec-out', 'screencap', '-p'], timeout=10)
    return Image.open(io.BytesIO(png)).convert('RGB')


def ocr_has(lines, text):
    return any(text.casefold() in line['text'].casefold() for line in lines)


def launch_search(phone, variant):
    package, _ = VARIANTS[variant]
    phone.launch(variant)
    time.sleep(0.9)
    for attempt in range(4):
        try:
            phone.check_foreground(package)
            break
        except RuntimeError:
            if attempt == 3:
                raise
            time.sleep(0.4)
    search = screen_line(phone.screen_text(), 'Search notes')
    phone.tap(search)
    time.sleep(0.45)
    phone.type(TITLE)
    time.sleep(0.32)


def search_crop(phone, area):
    return screenshot(phone).crop(area).convert('L')


def distance(first, second):
    return ImageStat.Stat(ImageChops.difference(first, second)).mean[0]


def search_latency(phone, samples):
    hit_lines = phone.screen_text()
    title_rows = [line for line in hit_lines if TITLE.casefold() in line['text'].casefold()]
    if len(title_rows) < 2:
        raise RuntimeError('Could not verify both the benchmark query and matching note')
    card = max(title_rows, key=lambda line: line['y'])
    x, y, height = card['x'], card['y'], card['height']
    area = (max(0, x - 8), max(0, y - 12), min(x + 540, 1080), y + height + 16)
    hit = search_crop(phone, area)
    phone.shell('cmd', 'input', 'keyevent', 54)
    try:
        time.sleep(0.25)
        if not ocr_has(phone.screen_text(), 'Nothing found'):
            raise RuntimeError('Could not verify the empty search result')
        miss = search_crop(phone, area)
    finally:
        phone.shell('cmd', 'input', 'keyevent', 67)
    gap = distance(hit, miss)
    if gap < .8:
        raise RuntimeError('The search-result crop could not distinguish hit and miss')

    readings = []
    for trial in range(samples):
        target, previous, key = (miss, hit, 54) if trial % 2 == 0 else (hit, miss, 67)
        time.sleep(0.22)
        start = time.perf_counter_ns()
        phone.shell('cmd', 'input', 'keyevent', key)
        input_ms = (time.perf_counter_ns() - start) / 1e6
        last_old_ms = 0.0
        while time.perf_counter_ns() - start < 1_600_000_000:
            shot_start = (time.perf_counter_ns() - start) / 1e6
            current = search_crop(phone, area)
            elapsed_ms = (time.perf_counter_ns() - start) / 1e6
            to_target, to_previous = distance(current, target), distance(current, previous)
            if to_target < gap * .45 and to_target < to_previous:
                readings.append({'direction': 'hit_to_miss' if key == 54 else 'miss_to_hit',
                                 'observed_by_ms': round(elapsed_ms, 3),
                                 'last_prior_capture_began_ms': round(last_old_ms, 3),
                                 'input_command_ms': round(input_ms, 3),
                                 'matching_capture_ms': round(elapsed_ms - shot_start, 3)})
                break
            if to_previous < gap * .45:
                last_old_ms = shot_start
        else:
            raise RuntimeError(f'No matching screenshot after search key {trial + 1}')
    return readings


def cpu_windows(phone, pid, clock_hz, workload):
    stat = f'snap() {{ printf "%s " "$(date +%s%N)"; cat /proc/{pid}/stat; }}'
    action = (f'cmd input keyevent --delay 110 {KEYPRESS_BATCH}' if workload else 'sleep 1.5')
    commands = [stat, 'snap', action, 'snap']
    if workload:
        commands.extend([action, 'snap'])
    output = phone.shell(' && '.join(commands), timeout=12)
    snapshots = []
    for row in output.splitlines():
        stamp = int(row.split()[0])
        values = row.rsplit(')', 1)[1].split()
        snapshots.append((stamp, int(values[11]) + int(values[12])))
    expected = 3 if workload else 2
    if len(snapshots) != expected:
        raise RuntimeError('Missing CPU counter snapshot')
    windows = []
    for (start, initial_ticks), (end, final_ticks) in zip(snapshots, snapshots[1:]):
        elapsed = (end - start) / 1e9
        ticks = final_ticks - initial_ticks
        if elapsed <= 0 or ticks < 0:
            raise RuntimeError('Invalid CPU counter window')
        windows.append({'wall_ms': round(1000 * elapsed, 3), 'cpu_ms': 1000 * ticks / clock_hz,
                        'one_core_percent': round(100 * ticks / clock_hz / elapsed, 4)})
    return windows


@contextmanager
def collect_frame_rows(phone, trace_path):
    config = ('buffers { size_kb: 4096 fill_policy: DISCARD } '
              'data_sources { config { name: "android.surfaceflinger.frametimeline" } } '
              f'duration_ms: {TRACE_MS}')
    trace_start = time.monotonic()
    subprocess.run(phone.prefix + ['shell', 'perfetto', '--txt', '-c', '-', '-o', TRACE_NAME, '--background-wait'],
                   input=config, text=True, capture_output=True, timeout=25, check=True)
    try:
        yield
    finally:
        time.sleep(max(0, TRACE_MS / 1000 + 0.45 - (time.monotonic() - trace_start)))
        try:
            subprocess.run(phone.prefix + ['pull', TRACE_NAME, str(trace_path)], capture_output=True,
                           check=True, timeout=15)
        finally:
            phone.shell('rm', '-f', TRACE_NAME)


def analyze_trace(trace, trace_processor, pid):
    query = ("SELECT f.ts, f.dur, f.layer_name, f.surface_frame_token, f.jank_type, f.present_type "
             "FROM actual_frame_timeline_slice f JOIN process p USING(upid) "
             f"WHERE p.pid={pid} AND f.dur>0 AND f.layer_name IS NOT NULL ORDER BY f.ts")
    prefix = [sys.executable, str(trace_processor)] if trace_processor.suffix != '.exe' else [str(trace_processor)]
    result = subprocess.run(prefix + ['query', '--format', 'csv', str(trace), query], capture_output=True,
                            text=True, encoding='utf-8', check=True, timeout=20)
    entries = list(csv.DictReader(io.StringIO(result.stdout)))
    if not entries:
        return {'frames': [], 'error': 'FrameTimeline returned no rows for the app process'}
    layers = Counter(row['layer_name'] for row in entries)
    rendered = Counter({name: count for name, count in layers.items() if 'SurfaceView' in name})
    layer = (rendered or layers).most_common(1)[0][0]
    seen = set()
    frames = []
    for row in entries:
        token = row['surface_frame_token']
        if row['layer_name'] != layer or token in seen:
            continue
        seen.add(token)
        frames.append({'ts_ns': int(row['ts']), 'duration_ms': int(row['dur']) / 1e6,
                       'jank_type': row['jank_type'], 'present_type': row['present_type']})
    return {'layer': layer, 'layer_frame_counts': dict(layers), 'frames': frames}


def compositor_snapshot(phone, package):
    layers = []
    for entry in phone.shell('dumpsys SurfaceFlinger --list').splitlines():
        match = re.match(r'RequestedLayerState\{(.*?) parentId=', entry)
        if match and package + '/' in match[1] and ('(BLAST)' in match[1] or 'VRI-' in match[1]):
            layers.append(match[1])
    captures = {}
    for layer in layers:
        rows = phone.shell('dumpsys SurfaceFlinger --latency ' + shlex.quote(layer)).splitlines()
        captures[layer] = [tuple(map(int, row.split())) for row in rows[1:] if len(row.split()) == 3]
    return captures


def compositor_frames(before, after):
    layers = {}
    for layer, rows in after.items():
        baseline = {row[1] for row in before.get(layer, [])}
        frames = [{'present_ns': present, 'ready_to_present_ms': (present - ready) / 1e6}
                  for _, present, ready in rows if ready > 0 and ready <= present < 2**63 - 1
                  and present not in baseline]
        if frames:
            layers[layer] = frames
    if not layers:
        return {'frames': [], 'error': 'No new app-layer presentation timestamps'}
    preferred = {name: data for name, data in layers.items() if '(BLAST)' in name and len(data) >= 5}
    layer = max(preferred or layers, key=lambda name: len(layers[name]))
    return {'layer': layer, 'frames': layers[layer]}


def measure(phone, variant, clock_hz, trace_processor):
    package, _ = VARIANTS[variant]
    result = {'variant': variant}
    launch_search(phone, variant)
    try:
        result['search'] = search_latency(phone, 6)
    except (RuntimeError, subprocess.SubprocessError) as error:
        result['search_error'] = str(error)
        launch_search(phone, variant)
    phone.check_foreground(package)
    pid = int(phone.shell('pidof', package))
    result['idle_cpu'] = cpu_windows(phone, pid, clock_hz, workload=False)
    before = compositor_snapshot(phone, package)
    with tempfile.TemporaryDirectory(prefix='notepad-frames-') as scratch:
        trace = Path(scratch) / 'workload.perfetto-trace'
        with collect_frame_rows(phone, trace):
            result['active_cpu'] = cpu_windows(phone, pid, clock_hz, workload=True)
        try:
            result['frame_timeline'] = analyze_trace(trace, trace_processor, pid)
        except (ValueError, subprocess.SubprocessError) as error:
            result['frame_timeline'] = {'frames': [], 'error': str(error)}
    result['compositor'] = compositor_frames(before, compositor_snapshot(phone, package))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variants', nargs='+', choices=VARIANTS)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--trace-processor', required=True, type=Path)
    parser.add_argument('--output', default='interaction-samples.jsonl')
    args = parser.parse_args()
    output = ROOT / args.output
    phone = Phone('adb', args.serial)
    phone.check_reference_display()
    clock_hz = int(phone.shell('getconf', 'CLK_TCK'))
    for variant in args.variants:
        phone.check_display()
        try:
            result = measure(phone, variant, clock_hz, args.trace_processor)
        except (RuntimeError, ValueError, subprocess.SubprocessError) as error:
            result = {'variant': variant, 'error': str(error)}
        finally:
            phone.shell('am', 'force-stop', VARIANTS[variant][0])
        append_record(output, result)
        frames = len(result.get('frame_timeline', {}).get('frames', []))
        compositor = len(result.get('compositor', {}).get('frames', []))
        print(f"{variant}: {frames} FrameTimeline frames, {compositor} compositor frames, {len(result.get('search', []))} search samples, "
              f"{len(result.get('active_cpu', []))} active CPU windows. {result.get('error', result.get('search_error', ''))}",
              flush=True)


if __name__ == '__main__':
    main()
