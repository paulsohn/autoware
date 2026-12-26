"""Validate all transfers, then calculate paired publisher-only statistics."""
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

test = sys.argv[1] if len(sys.argv) > 1 else 'cost'
assert test in ('cost', 'confirm', 'breadth')
probe = 'breadth' if test == 'breadth' else 'cost'
root = Path('build/storage27')
dest = Path(__file__).parent
original = json.loads((dest.parent.parent / 'p5.json').read_text())
expected_libs = {Path(k).name: v for k, v in original.items()}
arms = ('base', 'generated', 'early', 'typed')
summary = defaultdict(list)
records = []
for block in range(1, 9):
    for arm in arms:
        folder = root / 'results' / f'{test}{block}' / arm / probe
        libs = json.loads((folder / 'loaded.json').read_text())
        if arm == 'base':
            assert libs == original
        else:
            assert {Path(k).name for k in libs} == set(expected_libs)
            assert {k for k in libs if k.startswith('/out/')} == {
                '/out/install/agnocast_transport/lib/libagnocast.so',
                '/out/install/rmw_agnocast/lib/librmw_agnocast.so',
            }
            for path, digest in libs.items():
                actual = (hashlib.sha256((root / path[5:]).read_bytes()).hexdigest()
                          if path.startswith('/out/') else expected_libs[Path(path).name])
                assert digest == actual
        results = defaultdict(list)
        counts = defaultdict(int)
        with (folder / 'writer.trace').open() as w, (folder / 'reader.trace').open() as r:
            for x, y in zip(w, r, strict=True):
                a, b = x.split(), y.split()
                assert a[:3] == b[:3]
                name, serial, mode = a[:3]
                assert int(serial) == counts[name]
                counts[name] += 1
                # Compare root, outer sequence, first leaf and last leaf, in that order.
                changed = ''.join(str(int(i != j)) for i, j in zip(a[3:7], b[3:7], strict=True))
                if mode == 'direct' or (name == 'path' and mode == 'empty'):
                    expected = '0000'
                elif arm == 'base' or (arm == 'early' and mode in ('all_private', 'short')):
                    expected = '1110' if mode == 'empty' else '1111'
                else:
                    expected = dict(empty='0000', one_private='0001', private_parent='0100',
                                    all_private='0111', short='0111', last_shared='0110',
                                    shared_header='0111')[mode]
                assert changed == expected, (name, mode, arm, changed, expected)
                if int(serial) >= 100:
                    results[name, mode].append(tuple(map(int, a[-2:])))
        expected_counts = ({'path': 1100, 'detected': 1100} if probe == 'cost'
                           else {f'path{n}': 900 for n in (10, 128, 512)})
        assert counts == expected_counts
        assert len(results) == (10 if probe == 'cost' else 12)
        for (name, mode), values in results.items():
            assert len(values) == 200
            stats = {}
            for key, series in zip(('wall', 'cpu'), zip(*values)):
                stats[key + '50'] = median(series) / 1000
                stats[key + '95'] = sorted(series)[189] / 1000
            summary[name, mode, arm].append(stats)
            records.append(dict(block=block, name=name, mode=mode, arm=arm, **stats))

def save(label, rows):
    with (dest / (test + '-' + label + '.csv')).open('w') as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

save('blocks', records)
rows = []
for (name, mode, arm), values in summary.items():
    stats = {k: round(median(row[k] for row in values), 3) for k in values[0]}
    row = dict(name=name, mode=mode, arm=arm, **stats)
    for ref in ('base', 'generated'):
        diffs = [x['wall50'] - y['wall50'] for x, y in
                 zip(values, summary[name, mode, ref], strict=True)]
        row['delta_' + ref] = round(median(diffs), 3)
        row['wins_' + ref] = sum(x < 0 for x in diffs)
    rows.append(row)
save('summary', rows)
for name, mode in sorted({key[:2] for key in summary}):
    print(name, mode, *(f"{row['arm']} {row['wall50']}/{row['wall95']} ({row['wins_generated']})"
                       for row in rows if (row['name'], row['mode']) == (name, mode)))
