"""Bracket autosave latency by observing whether a reversible title edit survives force-stop."""

import argparse
import json
import subprocess
import time

from phone_benchmark import (
    BODY, Phone, ROOT, SURFACES, TITLE, VARIANTS, append_record, point, reopen, screen_line, select,
    type_surface_fixture,
)


MARKER = '7'


def normalized(text):
    return ''.join(text.casefold().split())


def editor_state(phone, variant):
    base = normalized(TITLE)
    expected_body = normalized(BODY.rstrip('.'))
    for _ in range(2):
        lines = phone.screen_text()
        stable_body = expected_body in normalized(' '.join(line['text'] for line in lines))
        for line in lines:
            title = normalized(line['text'])
            if title in (base, base + MARKER) and 165 < line['y'] < 465 and stable_body:
                return title.endswith(MARKER), (line['x'] + 15, line['y'] + line['height'] // 2)
        time.sleep(.25)
    if variant not in SURFACES:
        nodes = phone.nodes(VARIANTS[variant][0])
        select(nodes, BODY)
        matched = select(nodes, TITLE, TITLE + MARKER)
        marked = TITLE + MARKER in (matched.get('text'), matched.get('hint'), matched.get('content-desc'))
        return marked, point(matched)
    raise RuntimeError('Benchmark title and original body could not be verified in the editor')


def open_editor(phone, variant, card):
    for attempt_index in range(2 if variant == 'rust-tiny' else 1):
        try:
            phone.launch(variant)
            time.sleep(0.9)
            if variant == 'rust-tiny':
                card = screen_line(phone.screen_text(), TITLE)
            phone.tap(card)
            time.sleep(0.55)
            return editor_state(phone, variant)
        except RuntimeError:
            if variant != 'rust-tiny' or attempt_index:
                raise


def focus_title(phone, title_point):
    phone.tap(title_point)
    time.sleep(0.35)
    if not phone.keyboard_visible():
        raise RuntimeError('The keyboard did not open for editing the fixture title')
    phone.shell('cmd', 'input', 'keyevent', 123)


def attempt(phone, package, key, delay):
    command = ('stamp() { date +%s%N; }; stamp && '
               f'cmd input keyevent {key} && stamp && sleep {delay:.3f} && stamp && '
               f'cmd activity force-stop {package} && stamp')
    stamps = [int(line) for line in phone.shell(command, timeout=10).splitlines()]
    if len(stamps) != 4 or stamps != sorted(stamps):
        raise RuntimeError('Invalid device timing around edit and force-stop')
    input_start, input_end, stop_start, stop_end = stamps
    return {'requested_delay_ms': round(delay * 1000), 'input_command_ms': (input_end - input_start) / 1e6,
            'force_stop_command_ms': (stop_end - stop_start) / 1e6,
            'elapsed_min_ms': (stop_start - input_end) / 1e6,
            'elapsed_max_ms': (stop_end - input_start) / 1e6}


def bracket(samples):
    missing = [row['elapsed_min_ms'] for row in samples if not row['survived']]
    saved = [row['elapsed_max_ms'] for row in samples if row['survived']]
    return {'lower_ms': max(missing) if missing else None, 'upper_ms': min(saved) if saved else None}


def next_delay(samples):
    unsaved = [row['requested_delay_ms'] for row in samples if not row['survived']]
    saved = [row['requested_delay_ms'] for row in samples if row['survived']]
    if not unsaved:
        return .06
    if not saved:
        return 1.4
    if max(unsaved) < min(saved):
        return (max(unsaved) + min(saved)) / 2000
    return .8


def restore_marker(phone, variant, card, title_point):
    focus_title(phone, title_point)
    phone.shell('cmd', 'input', 'keyevent', 67)
    time.sleep(1.35)
    marked, title_point = open_editor(phone, variant, card)
    if marked and variant == 'rust-tiny':
        # The reference run exposed a Backspace issue in this build. This only replaces the
        # runner's own fixture after open_editor has verified its exact marked title and body.
        delete = screen_line(phone.screen_text(), 'Delete')
        if not (760 < delete[0] < 1050 and 55 < delete[1] < 300):
            raise RuntimeError('The marked benchmark note’s Delete control could not be verified')
        phone.tap(delete)
        time.sleep(.75)
        phone.launch(variant)
        if any(normalized(line['text']).startswith(normalized(TITLE + MARKER)) for line in phone.screen_text()):
            raise RuntimeError('The marked benchmark fixture still appears in the list')
        type_surface_fixture(phone, 1080, 390 / 160)
        reopen(phone, variant, width=1080, density=390 / 160)
        marked, title_point = open_editor(phone, variant, card)
    return marked, title_point


def measure(phone, variant, card):
    package, _ = VARIANTS[variant]
    result = {'variant': variant, 'trials': [], 'fixture_restored': False}
    marker, title_point = open_editor(phone, variant, card)
    if marker:
        marker, title_point = restore_marker(phone, variant, card, title_point)
        if marker:
            raise RuntimeError('The previous benchmark marker could not be removed')
    last_state_verified = True
    try:
        for index in range(4):
            if index < 3:
                delay = (.66, .78, .94)[index]
            else:
                observed = bracket(result['trials'])
                if observed['lower_ms'] is not None and observed['upper_ms'] is not None:
                    break
                delay = next_delay(result['trials'])
            focus_title(phone, title_point)
            last_state_verified = False
            row = attempt(phone, package, 67 if marker else 14, delay)
            reopened_marker, title_point = open_editor(phone, variant, card)
            row['survived'] = reopened_marker != marker
            row['edit'] = 'remove_marker' if marker else 'add_marker'
            result['trials'].append(row)
            marker = reopened_marker
            last_state_verified = True
        result['bracket'] = bracket(result['trials'])
    except (RuntimeError, ValueError, subprocess.SubprocessError) as error:
        result['error'] = str(error)
    finally:
        if not last_state_verified:
            marker, title_point = open_editor(phone, variant, card)
        if marker:
            marker, _ = restore_marker(phone, variant, card, title_point)
        result['fixture_restored'] = not marker
        if marker:
            result['error'] = 'The original benchmark title could not be restored'
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variants', nargs='+', choices=VARIANTS)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--output', default='save-samples.jsonl')
    args = parser.parse_args()
    source = ROOT / 'compatibility.jsonl'
    compatibility = {row['variant']: row for row in map(json.loads, source.read_text(encoding='utf-8').splitlines())}
    phone = Phone('adb', args.serial)
    phone.check_reference_display()
    for variant in args.variants:
        phone.check_display()
        try:
            result = measure(phone, variant, compatibility[variant]['card'])
        except (RuntimeError, ValueError, subprocess.SubprocessError) as error:
            result = {'variant': variant, 'error': str(error)}
        finally:
            phone.shell('am', 'force-stop', VARIANTS[variant][0])
        append_record(ROOT / args.output, result)
        print(f"{variant}: {len(result.get('trials', []))} save trials, "
              f"{result.get('bracket', {})}. {result.get('error', '')}", flush=True)


if __name__ == '__main__':
    main()
