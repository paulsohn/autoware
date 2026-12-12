"""Summarize within-launch wait times and paired changes, not pooled tails."""
import argparse
import csv
from pathlib import Path
from statistics import median
import sys

results = {}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
variants = parser.add_mutually_exclusive_group()
for name in ('grouped', 'unlocked', 'unlink', 'batch'):
    variants.add_argument('--' + name, dest='candidate', action='store_const', const=name)
parser.add_argument('--reference', choices=['baseline', 'unlocked', 'unlink'], default='baseline')
parser.set_defaults(candidate='selective')
args = parser.parse_args()
candidate, reference = args.candidate, args.reference
if reference != 'baseline' and (reference, candidate) not in {('unlocked', 'unlink'), ('unlink', 'batch')}:
    parser.error('choose baseline or the preceding candidate as reference')
expected = 26 if candidate in ('unlocked', 'unlink', 'batch') else 20
metrics = ['first_us', 'first_p95_us', 'last_us', 'last_p95_us', 'process_ms', 'idle_ms']
for arm in (reference, candidate):
    for n in range(1, 7):
        path = args.directory / f'{arm}-{n}.log'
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
    assert len(arms[reference]) == len(arms[candidate]) == 6
    for i, metric in enumerate(metrics):
        a, b = ([run[i] for run in arms[variant]] for variant in (reference, candidate))
        row[reference + '_' + metric] = round(median(a), 4)
        row[candidate + '_' + metric] = round(median(b), 4)
        row['paired_delta_' + metric] = round(median(y-x for x, y in zip(a, b)), 4)
        row['lower_' + metric] = sum(y < x for x, y in zip(a, b))
    rows.append(row)
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
