"""Export validated road timings and retain failed launches with blank timings."""
import csv
import json
import re
import sys
from itertools import product
from pathlib import Path

root = Path(sys.argv[1])
measure = root / 'measure'
arms = ('p5', 'cpu', 'legacy', 'native', 'coupled', 'cyclone', 'zenoh')
metrics = ('readable', 'private', 'cloud', 'cluster', 'tracker')
jobs = json.loads((measure / 'plan.json').read_text())
expected = set(product(range(6), ('road-fine', 'road-coarse'), arms, [60]))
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
columns += [f'{name}_{stat}_us' for name in metrics for stat in ('p50', 'p95')]
writer = csv.DictWriter(sys.stdout, columns + ['cpu_s', 'peak_child_kib'], lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
