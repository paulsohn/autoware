"""Export validated road timings and retain failed launches with blank timings."""
import argparse
import csv
import json
import re
import sys
from itertools import product
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('root', type=Path)
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--historical', action='store_true', help='earlier synchronizer-only comparison')
mode.add_argument('--udp-control', action='store_true', help='separate two-round DDS control')
args = parser.parse_args()
root = args.root
measure = root / 'measure'
optimized = not args.historical
arms = ('p5', 'cpu', 'legacy', 'native', 'coupled', 'cyclone', 'zenoh')
metrics = ('readable', 'private', 'cloud', 'cluster', 'tracker')
jobs = json.loads((measure / 'plan.json').read_text())
expected = set(product(range(6), ('road-fine', 'road-coarse'), arms, [60]))
if args.udp_control:
    expected = set(product(range(2), ('road-fine', 'road-coarse'),
                           ('coupled', 'p5', 'native', 'cyclone'), [60]))
elif optimized:
    expected = {(k, case, arm, n) for k, case, arm, n in expected
                if arm != 'legacy' and (arm in ('p5', 'native', 'coupled')
                                        or k % 2 == int(case == 'road-coarse'))}
if set(map(tuple, jobs)) != expected or len(jobs) != len(expected):
    raise ValueError('unexpected road schedule')
failed = json.loads((measure / 'failures.json').read_text())
completion = json.loads((measure / 'completion.json').read_text())
if completion != dict(planned=len(jobs), validated=len(jobs)-len(failed), failed=len(failed)):
    raise ValueError('incomplete road campaign')
rows = []
for job in jobs:
    k, case, arm, _ = job
    folder = measure / f'{k}-{case}' / arm
    result = folder / 'result.json'
    if result.exists() == (job in failed):
        raise ValueError(f'inconsistent validation status for {folder}')
    row = dict(round=k+1, grid=case[5:], arm=arm, status='ok' if result.exists() else 'failed')
    log = folder / 'road/graph.log'
    if log.exists():
        counts = re.findall(r'sync_input views=(\d+) copies=(\d+)', log.read_text())
        if counts:
            row['views'], row['copies'] = map(sum, zip(*[(int(a), int(b)) for a, b in counts]))
        if optimized:
            crop = re.findall(r'crop_input views=(\d+) copies=(\d+)', log.read_text())
            if crop:
                row['crop_views'], row['crop_copies'] = map(sum, zip(*[(int(a), int(b)) for a, b in crop]))
    if optimized and folder.with_suffix('.log').exists():
        output = folder.with_suffix('.log').read_text()
        for role, minor, major, user, kernel in re.findall(
                r'node_stats (\w+) (\d+) (\d+) (\d+) (\d+)', output):
            name = 'crop' if role in ('component_container', 'native_crop_container') else 'sync'
            row[name+'_minflt'] = int(minor)
            row[name+'_majflt'] = int(major)
            row[name+'_cpu_ticks'] = int(user) + int(kernel)
    counter = root / 'road-counters' / f'{k}-{case}-{arm}.csv'
    if counter.exists():
        with counter.open() as stream:
            samples = [int(sample['RcvbufErrors']) for sample in csv.DictReader(stream)]
        if len(samples) > 1:
            row['udp_rcvbuf_errors'] = samples[-1] - samples[0]
    if result.exists():
        data = json.loads(result.read_text())
        for name in metrics:
            count, median, tail = data['metrics'][name]
            if count != 120 or not 0 < median <= tail:
                raise ValueError(f'invalid {name} series in {folder}')
            row[name+'_p50_us'], row[name+'_p95_us'] = median, tail
        row['cpu_s'] = data['cpu_s']
        row['peak_child_kib'] = data['peak_child_kib']
    rows.append(row)
columns = ['round', 'grid', 'arm', 'status', 'views', 'copies', 'udp_rcvbuf_errors']
if optimized:
    columns += ['crop_views', 'crop_copies']
    columns += [f'{node}_{field}' for node in ('crop', 'sync')
                for field in ('minflt', 'majflt', 'cpu_ticks')]
columns += [f'{name}_{stat}_us' for name in metrics for stat in ('p50', 'p95')]
writer = csv.DictWriter(sys.stdout, columns + ['cpu_s', 'peak_child_kib'], lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
