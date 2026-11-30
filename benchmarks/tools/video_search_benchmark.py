"""Measure key-to-visible-search-update latency on the Android device clock."""

import argparse
import struct
import subprocess
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

from interaction_benchmark import launch_search, ocr_has
from phone_benchmark import Phone, ROOT, TITLE, VARIANTS, append_record


REMOTE = '/data/local/tmp/notepad-showdown-search.mp4'
MAGIC = b'#VV1NSC0PET1ME2#'
KEYS = [54, 67, 54, 67, 54, 67, 54]


def record(phone, video, reset_y):
    restores = (f'cmd input tap 985 {reset_y} && sleep .12 && '
                f'cmd input text {TITLE.replace(" ", "%s")} && cmd input keyevent 123')
    actions = [restores if reset_y and key == 67 else f'cmd input keyevent {key}' for key in KEYS]
    recorder = subprocess.Popen(phone.prefix + ['shell', 'screenrecord', '--size', '360x800', '--bit-rate',
                                                 '2000000', '--bframes', '0', '--time-limit', '6' if reset_y else '5', REMOTE],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        time.sleep(.7)
        command = 'stamp() { date +%s%N; }; ' + ' && '.join(
            f'stamp && {action} && stamp && sleep .36' for action in actions)
        stamps = [int(stamp) for stamp in phone.shell(command, timeout=9).splitlines()]
        if len(stamps) != 2 * len(KEYS) or sorted(stamps) != stamps:
            raise RuntimeError('Missing Android timestamps for search keys')
        _, errors = recorder.communicate(timeout=8)
        if recorder.returncode:
            raise RuntimeError(errors.decode(errors='replace').strip() or 'Screen recording failed')
        subprocess.run(phone.prefix + ['pull', REMOTE, str(video)], capture_output=True, check=True, timeout=10)
        return list(zip(stamps[::2], stamps[1::2]))
    finally:
        if recorder.poll() is None:
            recorder.terminate()
            recorder.communicate(timeout=4)
        phone.shell('rm', '-f', REMOTE)


def timestamps(video):
    payload = video.read_bytes()
    start = payload.find(MAGIC)
    if start < 0:
        raise RuntimeError('Screen recording lacked Winscope clock metadata')
    offset = start + len(MAGIC)
    version, clock_offset, count = struct.unpack_from('<IqI', payload, offset)
    if version != 2 or not 4 <= count < 1500:
        raise RuntimeError('Unexpected Winscope frame timestamp format')
    elapsed = struct.unpack_from(f'<{count}Q', payload, offset + struct.calcsize('<IqI'))
    result = [clock_offset + frame for frame in elapsed]
    if result != sorted(result):
        raise RuntimeError('Video timestamps were not in display order')
    return result


def load_crops(video, card):
    capture = cv2.VideoCapture(str(video))
    try:
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        x, y, text_height = card['x'], card['y'], card['height']
        left, right = round(max(0, x - 8) * width / 1080), round((x + 540) * width / 1080)
        top, bottom = round(max(0, y - 12) * height / 2400), round((y + text_height + 16) * height / 2400)
        crops = []
        while True:
            ok, image = capture.read()
            if not ok:
                break
            crop = image[top:bottom, left:right]
            crops.append(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY).astype(np.float32))
        return crops
    finally:
        capture.release()


def analyze(video, card, stamps):
    frame_times = timestamps(video)
    crops = load_crops(video, card)
    if len(crops) != len(frame_times):
        raise RuntimeError(f'Decoded frame count {len(crops)} differs from timestamp count {len(frame_times)}')
    if not frame_times[0] <= stamps[0][0] < frame_times[-1]:
        raise RuntimeError('The video and key events did not share the expected device clock range')
    first = stamps[0][0]
    first_resume = stamps[1][0]
    hit_index = max(i for i, stamp in enumerate(frame_times) if stamp < first)
    misses = [i for i, stamp in enumerate(frame_times) if first + 35_000_000 < stamp < first_resume]
    if not misses:
        raise RuntimeError('No recorded frame in the first miss window')
    hit, miss = crops[hit_index], crops[misses[-1]]
    separation = float(np.mean(np.abs(hit - miss)))
    if separation < 1.5:
        raise RuntimeError('The video did not distinguish the searchable note from the miss')
    states = []
    for crop in crops:
        a, b = float(np.mean(np.abs(crop - hit))), float(np.mean(np.abs(crop - miss)))
        states.append('hit' if a < .55 * separation and a < b else
                      'miss' if b < .55 * separation and b < a else 'transition')

    samples = []
    failures = []
    for trial, (send, complete) in enumerate(stamps):
        desired = 'miss' if KEYS[trial] == 54 else 'hit'
        earlier = 'hit' if desired == 'miss' else 'miss'
        end = stamps[trial + 1][0] if trial + 1 < len(stamps) else send + 420_000_000
        prior = [i for i, stamp in enumerate(frame_times) if stamp < send and states[i] != 'transition']
        observed = [i for i, stamp in enumerate(frame_times) if send <= stamp < end and states[i] == desired]
        if not prior or states[prior[-1]] != earlier or not observed:
            failures.append({'trial': trial + 1, 'direction': f'{earlier}_to_{desired}',
                             'prior': states[prior[-1]] if prior else None})
            continue
        i = observed[0]
        samples.append({'trial': trial + 1, 'direction': f'{earlier}_to_{desired}',
                        'key_to_visible_ms': (frame_times[i] - send) / 1e6,
                        'key_command_ms': (complete - send) / 1e6,
                        'last_captured_frame_gap_ms': (frame_times[i] - frame_times[i - 1]) / 1e6})
    return {'samples': samples, 'missing_transitions': failures, 'video_frame_count': len(crops),
            'template_distance': separation}


def measure(phone, variant, use_clear=False):
    launch_search(phone, variant)
    query_text = ''.join(TITLE.casefold().split())
    for _ in range(3):
        lines = phone.screen_text()
        matches = [line for line in lines if query_text in ''.join(line['text'].casefold().split())]
        if len(matches) >= 2:
            break
        time.sleep(.24)
    else:
        raise RuntimeError('Could not verify the benchmark query and a matching note')
    card = max(matches, key=lambda line: line['y'])
    query = min(matches, key=lambda line: line['y'])
    reset_y = query['y'] + query['height'] // 2 if use_clear else None
    phone.shell('cmd', 'input', 'keyevent', 123)
    with tempfile.TemporaryDirectory(prefix='notepad-search-video-') as directory:
        video = Path(directory) / 'search.mp4'
        clocks = record(phone, video, reset_y)
        final = phone.screen_text()
        result = analyze(video, card, clocks)
        if use_clear:
            result['reset'] = 'Cleared and retyped the query between miss trials'
            result['samples'] = [row for row in result['samples'] if row['direction'] == 'hit_to_miss']
        return {'variant': variant, 'final_empty_label_seen': ocr_has(final, 'Nothing found'), **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variants', nargs='+', choices=VARIANTS)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--use-clear', action='store_true', help='Reset from a miss using the Rust no_std Clear control')
    args = parser.parse_args()
    phone = Phone('adb', args.serial)
    phone.check_reference_display()
    for variant in args.variants:
        phone.check_display()
        try:
            row = measure(phone, variant, args.use_clear)
        except (RuntimeError, ValueError, subprocess.SubprocessError, struct.error) as error:
            row = {'variant': variant, 'error': str(error)}
        finally:
            phone.shell('am', 'force-stop', VARIANTS[variant][0])
        append_record(ROOT / 'video-search-samples.jsonl', row)
        print(f"{variant}: {len(row.get('samples', []))} video-timed search transitions. {row.get('error', '')}", flush=True)


if __name__ == '__main__':
    main()
