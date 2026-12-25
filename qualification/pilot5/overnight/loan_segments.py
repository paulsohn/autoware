"""Compare Stage 9 loan timestamps in paired launches and balanced repeats."""
import csv
import json
from pathlib import Path
import sys

import numpy as np

original, repeat = map(Path, sys.argv[1:])
columns = 'prepare entry access ready private_copy complete ready95 complete95 cpu_s'.split()


def measure(path):
    def stream(name):
        with (path/'cloud'/'separate'/f'{name}.csv').open() as f:
            rows = list(csv.DictReader(f))
        if [int(row['seq']) for row in rows] != list(range(1, 61)):
            raise ValueError(path)
        return rows[10:]

    def stamps(rows, field):
        return np.array([int(row[field + '_ns']) for row in rows])

    source, reader = stream('source'), stream('reader')
    if any(a['payload'] != b['payload'] for a, b in zip(source, reader)):
        raise ValueError(f'Unexpected payload copy {path}')
    send = stamps(source, 'ready')
    entry = stamps(reader, 'begin')
    ready = stamps(reader, 'ready')
    end = stamps(reader, 'copy')
    us = np.stack([send-stamps(source, 'begin'), entry-send, ready-entry,
                   ready-send, end-ready, end-send])/1000
    return np.r_[np.median(us, axis=1), np.percentile(us[[3,5]], 95, axis=1),
                 json.loads((path/'usage.json').read_text())['cpu_s']]


def report(label, pairs):
    a, b = np.array(pairs).transpose(1, 0, 2)
    ratio = b/a
    print(label, len(a), 'paired comparisons')
    print('ratio', *np.median(ratio, axis=0).round(3))
    print('delta', *np.median(b-a, axis=0).round(3))
    print('slower', *(b>a).sum(axis=0))
    rng = np.random.default_rng(20261224)
    indices = rng.integers(len(a), size=(10000, len(a)))
    print('complete p50 and p95 descriptive bootstrap intervals',
          np.percentile(np.median(ratio[:, [5,7]][indices], axis=1), [2.5,97.5], axis=0).round(3))


print(*columns)
baseline = [[measure(original/f'{i}-cloud-cie-50-loan'/arm) for arm in ('p4','p5')]
            for i in range(24)]
report('Stage 9', baseline)
report('Mixed workload rounds', baseline[:6])
report('Loan-only rounds', baseline[6:])
ab, balanced, controls = [], [], []
for folder in sorted(repeat.glob('??-????-0')):
    group, order, _ = folder.name.split('-')
    values = [measure(repeat/f'{group}-{order}-{i}'/f'p{arm}') for i, arm in enumerate(order)]
    if order[0] == order[1]:
        controls.extend([values[:2], values[2:]])
    else:
        for i in (0,2):
            pair = values[i:i+2]
            ab.append(pair if order[i] == '4' else pair[::-1])
        # Average each version's two launches before forming a block ratio.
        balanced.append(np.mean(ab[-2:], axis=0))
if (len(ab), len(controls)) != (24, 8):
    raise ValueError('Incomplete repeat')
report('Repeat', ab)
report('Balanced repeat', balanced)
report('Same version, second vs first', controls)
print('Same-version complete p50 ratios', [round(b[5]/a[5], 3) for a,b in controls])
