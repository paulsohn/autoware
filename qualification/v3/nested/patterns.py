"""Compare loan addresses and storage classes, keeping process addresses local."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
root = Path('build/allocation26')
types = ('detected', 'tracked', 'predicted', 'trajectory', 'path')
modes = ('direct', 'copy', 'move', 'no_storage', 'shared_spare', 'private_spare',
         'private_live', 'shared_move', 'copy_leaf', 'copy_cleared')
groups = defaultdict(Counter)
columns = ('samples', 'replaced', 'sibling_checked', 'sibling_replaced', 'private_live',
           'private_empty', 'value_checked', 'empty_capacity_retained')

for arm in ('p5', 'coupled', 'native'):
    folder = root / arm
    assert json.loads((folder / 'loaded.json').read_text()) == json.loads(
        (here / (arm + '.json')).read_text())
    seen = set()
    with (folder / 'writer.trace').open() as w, (folder / 'reader.trace').open() as r:
        for before, after in zip(w, r, strict=True):
            a, b = before.split(), after.split()
            assert a[:3] == b[:3] and a[9] == '1'
            name, serial, mode = a[:3]
            assert name in types and 1 <= int(serial) <= 200 and mode in modes
            assert (name, serial) not in seen
            seen.add((name, serial))
            row = groups[arm, name, mode]
            row['samples'] += 1
            # Verify the intended input condition independently from the outcome.
            if mode == 'move':
                assert int(a[7]) == 2 and a[8] == '1'
            elif mode in ('private_live', 'private_spare'):
                assert a[4] == 'P' and a[7] == '1' and a[5] == a[11]
            elif mode in ('no_storage', 'copy_cleared'):
                assert a[4] == 'N' and a[7] == a[10] == '0'
            else:
                assert a[4] == 'S' and a[7] == '0'
            if mode in ('shared_spare', 'private_spare'):
                assert int(a[10]) >= 32 and a[8] == '0'
                row['empty_capacity_retained'] += int(b[5] == a[5] and a[3] == b[3])
            changed = a[3] != b[3]
            row['replaced'] += changed
            if not changed:
                assert a[4:9] == b[4:9] and a[12:] == b[12:]
            else:
                # Every inspected non-null source allocation must have changed.
                assert set(a[12:]).intersection(b[12:]) <= {'0'}
            if name in types[:3] and mode != 'move':
                assert a[6] != '0' and b[6] != '0'
                row['sibling_checked'] += 1
                row['sibling_replaced'] += a[6] != b[6]
            if int(b[7]):
                assert b[9] == '0'
                row['private_live' if int(b[8]) else 'private_empty'] += 1
            else:
                assert b[9] == '1'
                row['value_checked'] += 1
    assert len(seen) == 1000

assert len(groups) == 150 and all(v['samples'] == 20 for v in groups.values())
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['stack', 'type', 'mode', *columns])
for key, row in groups.items():
    out.writerow([*key, *(row[c] for c in columns)])
