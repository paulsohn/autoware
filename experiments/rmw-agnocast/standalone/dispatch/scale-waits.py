"""Summarize within-launch wait times and paired changes, not pooled tails."""
import csv
from pathlib import Path
from statistics import median
import sys

results = {}
expected = 26 if '--unlocked' in sys.argv else 20
candidate = 'grouped' if '--grouped' in sys.argv else 'selective'
metrics = ['first_us', 'first_p95_us', 'last_us', 'last_p95_us', 'process_ms', 'idle_ms']
if '--unlocked' in sys.argv:
    candidate = 'unlocked'
for arm in ('baseline', candidate):
    for n in range(1, 7):
        path = Path(sys.argv[1]) / f'{arm}-{n}.log'
        records = [line for line in path.read_text().splitlines() if line.startswith('scale,')]
        assert len(records) == expected, path
        for _, workers, width, matches, *raw in csv.reader(records):
            key = (int(workers), int(width), int(matches))
            assert len(raw) == len(metrics)
            values = [int(x) / unit for x, unit in zip(raw, [1000]*4 + [1000000]*2)]
            assert 0 < values[0] <= values[2] and 0 < values[1] <= values[3]
            runs = results.setdefault(key, {}).setdefault(arm, [])
            assert len(runs) == n - 1
            runs.append(values)

rows = []
assert len(results) == expected
for (workers, width, matches), arms in sorted(results.items()):
    row = dict(workers=workers, width=width, matches=matches)
    assert len(arms['baseline']) == len(arms[candidate]) == 6
    for i, metric in enumerate(metrics):
        a, b = ([run[i] for run in arms[variant]] for variant in ('baseline', candidate))
        row['baseline_' + metric] = round(median(a), 4)
        row[candidate + '_' + metric] = round(median(b), 4)
        row['paired_delta_' + metric] = round(median(y-x for x, y in zip(a, b)), 4)
        row['lower_' + metric] = sum(y < x for x, y in zip(a, b))
    rows.append(row)
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
