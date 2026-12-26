"""Summarize observed publisher-to-reader storage changes without recording pointers."""
import csv
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

root = Path('build/nested26')
meta = defaultdict(list)
with (root / 'data/metadata.csv').open() as f:
    for row in csv.DictReader(f):
        meta[row['name']].append(row)
arms = ('p5', 'coupled', 'native')
counts = defaultdict(Counter)
for name, group in meta.items():
    for row in group:
        count = counts[name, row['source']]
        count['samples'] += 1
        count['outer_empty'] += int(int(row['size']) == 0)
        for col in ('size', 'no_class', 'no_footprint', 'no_paths', 'no_poses',
                    'boxes', 'cylinders', 'polygons', 'cdr_bytes'):
            count[col] += int(row[col])
        count['with_empty_footprint'] += int(int(row['no_footprint']) > 0)

hook = set()
for arm in arms:
    folder = root / arm
    loaded = json.loads((folder / 'loaded.json').read_text())
    hook.add(loaded['/ws/install/agnocastlib/lib/libagnocast_heaphook.so'])
    seen = set()
    with (folder / 'writer.trace').open() as writer, (folder / 'reader.trace').open() as reader:
        for a, b in zip(writer, reader, strict=True):
            x, y = a.split(), b.split()
            assert x[:2] == y[:2] and len(x) >= 3
            name, index = x[0], int(x[1])
            assert (name, index) not in seen and index >= 0
            seen.add((name, index))
            row = meta[name][index]
            copied = x[2] != y[2]
            # Equal roots must preserve all observed addresses. A fallback
            # creates a second object while the source is still alive.
            assert all((s != t) == copied for s, t in zip(x[2:], y[2:], strict=True))
            count = counts[name, row['source']]
            count[arm] += int(copied)
            if arm == 'p5':
                count['copied_cdr_bytes'] += copied * int(row['cdr_bytes'])
                empty = not int(row['size']) or any(int(row[k]) for k in
                    ('no_class', 'no_footprint', 'no_paths', 'no_poses'))
                if empty != copied:
                    print('empty-sequence rule mismatch', name, index, file=sys.stderr)
    assert len(seen) == sum(map(len, meta.values()))
assert len(hook) == 1
columns = ['name', 'source', 'samples', *arms, 'outer_empty', 'with_empty_footprint',
           'size', 'no_class', 'no_footprint', 'no_paths', 'no_poses',
           'boxes', 'cylinders', 'polygons', 'cdr_bytes', 'copied_cdr_bytes']
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(columns)
for key, count in counts.items():
    out.writerow([*key] + [count[c] for c in columns[2:]])
