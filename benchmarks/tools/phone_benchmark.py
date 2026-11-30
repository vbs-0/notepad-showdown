"""Run the Notepad Showdown smoke test and interleaved physical-device measurements."""

import argparse
import json
import math
import os
import random
import re
import runpy
import statistics
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path


TOOL_DIR = Path(__file__).resolve().parent
PROJECT = TOOL_DIR.parents[1]
ROOT = Path(os.environ.get('NOTEPAD_BENCHMARK_DIR', PROJECT / 'benchmarks' / 'runs')).resolve()
VARIANTS = runpy.run_path(str(PROJECT / 'language-pack/source/benchmark.py'))['VARIANTS']
TITLE = 'Showdown Run 20261130'
BODY = 'The quick brown fox jumps over the lazy dog.'
VIEWS = {'csharp', 'flutter'}
SURFACES = {'rust-tiny', 'rust-slint'}
UI_FILE = '/data/local/tmp/notepad-showdown-benchmark-ui.xml'


class Phone:
    def __init__(self, adb, serial):
        self.prefix = [adb, '-s', serial]

    def shell(self, *command, timeout=20):
        result = subprocess.run(self.prefix + ['shell', *map(str, command)], capture_output=True,
                                text=True, encoding='utf-8', errors='replace', timeout=timeout)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip() or str(result.returncode))
        return result.stdout.strip()

    def launch(self, variant):
        package, activity = VARIANTS[variant]
        self.shell('am', 'force-stop', package)
        output = self.shell('am', 'start', '-W', '-n', f'{package}/{activity}', timeout=25)
        timing = re.search(r'^TotalTime:\s+(\d+)', output, re.M)
        if 'Status: ok' not in output or 'LaunchState: COLD' not in output or not timing:
            raise RuntimeError(f'Cold launch failed: {output}')
        return int(timing[1])

    def tap(self, point):
        self.shell('input', 'tap', *point)

    def type(self, value):
        self.shell('input', 'text', value.replace(' ', '%s'))

    def nodes(self, package):
        output = self.shell(f'uiautomator dump {UI_FILE} >/dev/null && cat {UI_FILE}; rm -f {UI_FILE}')
        start = output.find('<?xml')
        if start < 0:
            raise RuntimeError('UI hierarchy unavailable')
        nodes = [node.attrib for node in ET.fromstring(output[start:]).iter('node')
                 if node.get('package') == package]
        if not nodes:
            raise RuntimeError('App is missing from the foreground UI hierarchy')
        return nodes

    def pss(self, package):
        output = self.shell('dumpsys', 'meminfo', package)
        match = re.search(r'TOTAL PSS:\s+([\d,]+)', output)
        if not match:
            match = re.search(r'^\s*TOTAL\s+([\d,]+)\s', output, re.M)
        if not match:
            raise RuntimeError('Process PSS unavailable')
        return int(match[1].replace(',', ''))

    def check_display(self):
        power = self.shell('dumpsys', 'power')
        policy = self.shell('dumpsys', 'window', 'policy')
        if 'mWakefulness=Awake' not in power or re.search(r'\bshowing=true\b', policy):
            raise RuntimeError('Phone display is asleep or locked')

    def check_reference_display(self):
        size = re.findall(r'\d+x\d+', self.shell('wm', 'size'))[-1]
        density = int(re.findall(r'\d+', self.shell('wm', 'density'))[-1])
        if size != '1080x2400' or density != 390:
            raise RuntimeError('This workload expects the reference portrait display at 1080x2400 and 390 dpi')

    def check_foreground(self, package):
        current = self.shell('dumpsys window | grep mCurrentFocus')
        if not re.search(rf'\b{re.escape(package)}/', current):
            raise RuntimeError('App lost foreground focus')

    def keyboard_visible(self):
        state = self.shell('dumpsys input_method | grep mInputShown=')
        return 'mInputShown=true' in state

    def screen_text(self):
        png = subprocess.check_output(self.prefix + ['exec-out', 'screencap', '-p'], timeout=12)
        with tempfile.TemporaryDirectory(prefix='notepad-showdown-') as scratch:
            screenshot = Path(scratch) / 'screen.png'
            screenshot.write_bytes(png)
            output = subprocess.run(['powershell.exe', '-NoProfile', '-File', str(TOOL_DIR / 'read_screen.ps1'),
                                     str(screenshot)], capture_output=True, timeout=20)
        if output.returncode:
            raise RuntimeError('Windows OCR failed to read the app screen')
        return json.loads(output.stdout)


def region(node):
    return tuple(map(int, re.findall(r'\d+', node['bounds'])))


def point(node, near_top=False):
    left, top, right, bottom = region(node)
    return (left + right) // 2, top + min(40 if near_top else bottom - top, bottom - top) // 2


def select(nodes, *labels):
    for node in nodes:
        values = (node.get('text'), node.get('hint'), node.get('content-desc'))
        if any(label in values for label in labels):
            return node
    raise RuntimeError(f'UI control unavailable: {labels[0]}')


def canvas_controls(nodes, width, density):
    left, top, _, _ = region(next(node for node in nodes if node['resource-id'] == 'android:id/content'))
    return {'add': (round(width - 50 * density), round(top + 54 * density)),
            'card': (round(left + 12 * density), round(top + 206 * density))}


def fields(nodes):
    return select(nodes, 'Title'), select(nodes, 'Start writing…', 'Start writing...')


def screen_line(lines, label):
    for line in lines:
        if line['text'].casefold().startswith(label.casefold()):
            return line['x'] + 12, line['y'] + line['height'] // 2
    raise RuntimeError(f'Expected app label unavailable: {label}')


def validate_surface_fixture(lines):
    title_point = screen_line(lines, TITLE)
    body_point = screen_line(lines, 'The quick brown fox')
    screen_text = ' '.join(line['text'] for line in lines).casefold()
    if BODY.casefold().rstrip('.') not in screen_text:
        raise RuntimeError('The complete fixture body was missing from the editor')
    if body_point[1] - title_point[1] < 85:
        raise RuntimeError('Fixture was visible in the list preview, but the editor was not open')
    return body_point


def reopen(phone, variant, *, width, density):
    package, _ = VARIANTS[variant]
    phone.launch(variant)
    if variant in SURFACES:
        time.sleep(2.0)
        card_point = screen_line(phone.screen_text(), TITLE)
        phone.tap(card_point)
        time.sleep(1.2)
        body_point = validate_surface_fixture(phone.screen_text())
        return {'reopened': True, 'card': card_point, 'body': body_point,
                'evidence': 'Fixture title and all body words matched in the editor after relaunch using screen OCR'}
    nodes = phone.nodes(package)
    if variant in VIEWS:
        card = next((node for node in nodes if TITLE in node.get('content-desc', '') or
                     node.get('text') == TITLE), None)
        if not card:
            raise RuntimeError('Fixture missing from note list after restart')
        card_point = point(card)
    else:
        card_point = canvas_controls(nodes, width, density)['card']
    phone.tap(card_point)
    nodes = phone.nodes(package)
    select(nodes, TITLE)
    body = select(nodes, BODY)
    return {'reopened': True, 'card': card_point, 'body': point(body, near_top=True),
            'evidence': 'Both fixture fields matched after force-stop and relaunch'}


def type_surface_fixture(phone, width, density):
    time.sleep(2.0)
    lines = phone.screen_text()
    _, heading_center = screen_line(lines, 'Notes')
    phone.tap((round(width - 50 * density), heading_center))
    time.sleep(1.2)
    lines = phone.screen_text()
    title_point = screen_line(lines, 'Title')
    body_point = screen_line(lines, 'Start writing')
    phone.tap(title_point)
    time.sleep(0.35)
    phone.type(TITLE)
    phone.tap(body_point)
    time.sleep(0.35)
    phone.type(BODY)
    time.sleep(1.4)
    validate_surface_fixture(phone.screen_text())


def smoke(phone, variant, width, density):
    package, _ = VARIANTS[variant]
    result = {'launch': False, 'typed': False, 'reopened': False}
    try:
        result['preview_ms'] = phone.launch(variant)
        phone.check_foreground(package)
        result['launch'] = True
        if variant in SURFACES:
            type_surface_fixture(phone, width, density)
            result['typed'] = True
            result.update(reopen(phone, variant, width=width, density=density))
            return result
        nodes = phone.nodes(package)
        if variant in VIEWS:
            add_point = point(select(nodes, '+', 'Add', 'New note'))
        else:
            controls = canvas_controls(nodes, width, density)
            add_point = controls['add']
        phone.tap(add_point)
        nodes = phone.nodes(package)
        title, body = fields(nodes)
        body_point = point(body, near_top=True)
        phone.tap(point(title))
        phone.type(TITLE)
        phone.tap(body_point)
        phone.type(BODY)
        time.sleep(1.4)
        nodes = phone.nodes(package)
        select(nodes, TITLE)
        select(nodes, BODY)
        result['typed'] = True
        result.update(reopen(phone, variant, width=width, density=density))
    except (RuntimeError, subprocess.TimeoutExpired, ET.ParseError, StopIteration) as error:
        result['error'] = str(error) or 'Required control unavailable'
    finally:
        phone.shell('am', 'force-stop', package)
    return result


def append_record(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as stream:
        print(json.dumps(row, ensure_ascii=False), file=stream)


def fixture(phone, args):
    width_match = re.findall(r'\d+x\d+', phone.shell('wm', 'size'))[-1]
    width = int(width_match.split('x')[0])
    density = int(re.findall(r'\d+', phone.shell('wm', 'density'))[-1]) / 160
    for variant in args.variants:
        phone.check_display()
        if args.mode == 'reopen':
            result = {'launch': True, 'typed': True, 'reopened': False}
            try:
                result.update(reopen(phone, variant, width=width, density=density))
            except (RuntimeError, subprocess.TimeoutExpired, ET.ParseError, StopIteration) as error:
                result['error'] = str(error) or 'Required control unavailable'
            finally:
                phone.shell('am', 'force-stop', VARIANTS[variant][0])
        else:
            result = smoke(phone, variant, width, density)
        print(json.dumps({'variant': variant, **result}, ensure_ascii=False), flush=True)
        append_record(ROOT / 'compatibility.jsonl', {'variant': variant, **result})


def summarize(values):
    if not values:
        return None
    ordered = sorted(values)
    return {'count': len(values), 'median': statistics.median(values),
            'p90_nearest_rank': ordered[math.ceil(0.9 * len(ordered)) - 1],
            'min': ordered[0], 'max': ordered[-1]}


def measure(phone, args):
    source = ROOT / 'compatibility.jsonl'
    compatibility = {row['variant']: row for row in map(json.loads, source.read_text(encoding='utf-8').splitlines())}
    randomizer = random.Random(20261130)
    output = ROOT / args.output
    if output.exists() and not args.resume:
        raise RuntimeError(f'Sample file already exists: {output.name}')
    if args.resume and not output.is_file():
        raise RuntimeError(f'No sample file to resume: {output.name}')
    saved = [json.loads(line) for line in output.read_text(encoding='utf-8').splitlines()] if args.resume else []
    schedule = []
    for repeat in range(1, args.runs + 1):
        order = list(args.variants)
        randomizer.shuffle(order)
        schedule.append(order)
    planned = [(repeat, variant) for repeat, order in enumerate(schedule, 1) for variant in order]
    completed = [(row['round'], row['variant']) for row in saved]
    if completed != planned[:len(completed)]:
        raise RuntimeError('Saved samples do not match the requested run order')
    completed = set(completed)
    records = {variant: [] for variant in args.variants}
    for row in saved:
        records[row['variant']].append(row)
    for repeat, order in enumerate(schedule, 1):
        pending = [variant for variant in order if (repeat, variant) not in completed]
        if not pending:
            continue
        phone.check_display()
        for variant in pending:
            package, _ = VARIANTS[variant]
            row = {'round': repeat, 'variant': variant}
            try:
                row['total_time_ms'] = phone.launch(variant)
                time.sleep(1.5)
                phone.check_foreground(package)
                row['idle_pss_kib'] = phone.pss(package)
                setup = compatibility.get(variant, {})
                if repeat in (2, 5, 8) and setup.get('reopened'):
                    phone.tap(setup['card'])
                    time.sleep(0.3)
                    phone.tap(setup['body'])
                    time.sleep(1.0)
                    if not phone.keyboard_visible():
                        raise RuntimeError('Active sample omitted because the keyboard was hidden')
                    phone.check_foreground(package)
                    row['active_pss_kib'] = phone.pss(package)
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                row['error'] = str(error)
            finally:
                append_record(output, row)
                records[variant].append(row)
                phone.shell('am', 'force-stop', package)
        print(f'Finished round {repeat}/{args.runs}', flush=True)
    summary = {}
    for variant, rows in records.items():
        summary[variant] = {key: summarize([row[key] for row in rows if key in row])
                            for key in ('total_time_ms', 'idle_pss_kib', 'active_pss_kib')}
    output.with_suffix('.summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['fixture', 'reopen', 'measure'])
    parser.add_argument('variants', nargs='+', choices=list(VARIANTS))
    parser.add_argument('--serial', required=True)
    parser.add_argument('--adb', default='adb')
    parser.add_argument('--runs', type=int, default=10)
    parser.add_argument('--output', default='phone-samples.jsonl')
    parser.add_argument('--resume', action='store_true', help='Continue a partial measurement file with the same order')
    args = parser.parse_args()
    phone = Phone(args.adb, args.serial)
    if args.mode == 'measure':
        measure(phone, args)
    else:
        fixture(phone, args)


if __name__ == '__main__':
    main()
