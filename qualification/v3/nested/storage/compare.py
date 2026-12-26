"""Check storage identities and matched publish calls. All process addresses stay local."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
import sys
from pathlib import Path
from statistics import median

root = Path('build/storage27')
here = Path('qualification/v3/nested')
base = json.loads((here / 'p5.json').read_text())
original = {Path(k).name: v for k, v in base.items()}
reference = {}
check_hybrid = '--hybrid' in sys.argv
control = 'selective' if check_hybrid else 'missing'
output = here / 'storage'
if check_hybrid:
    output = output / 'hybrid'


def traces(block, arm, test):
    if check_hybrid:
        block = 'hybrid-' + block
    folder = root / 'results' / block / arm / test
    libs = json.loads((folder / 'loaded.json').read_text())
    assert libs == reference.setdefault(arm, libs)
    if arm == 'base':
        assert libs == base
    for k, digest in libs.items():
        if k.startswith('/out/'):
            assert hashlib.sha256((root / k[5:]).read_bytes()).hexdigest() == digest
        else:
            assert original[Path(k).name] == digest
    seen = set()
    with (folder / 'writer.trace').open() as w, (folder / 'reader.trace').open() as r:
        for x, y in zip(w, r, strict=True):
            a, b = x.split(), y.split()
            key = tuple(a[:2])
            assert a[:2] == b[:2] and key not in seen
            seen.add(key)
            yield a, b
    assert len(seen) == dict(patterns=1000, replay=2039, cost=2200)[test]


def save(name, rows):
    with (output / name).open('w') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        for row in rows:
            if check_hybrid and row['arm'] == 'generated':
                row = dict(row, arm='hybrid')
            w.writerow(row)


with (here / 'patterns.csv').open() as f:
    patterns = {(x['type'], x['mode']): int(x['replaced']) > 0
                for x in csv.DictReader(f) if x['stack'] == 'p5'}
with (here / 'results.csv').open() as f:
    replay = {(x['name'], x['source']): (int(x['samples']), int(x['p5']))
              for x in csv.DictReader(f)}
meta = defaultdict(list)
with Path('build/nested26/data/metadata.csv').open() as f:
    for row in csv.DictReader(f):
        meta[row['name']].append(row['source'])


def check_patterns(block, arm):
    counts = defaultdict(Counter)
    for a, b in traces(block, arm, 'patterns'):
        name, _, mode = a[:3]
        assert a[:3] == b[:3] and a[9] == b[9] == '1' and b[7] == '0'
        changed = a[3] != b[3]
        expected = patterns[name, mode]
        if arm in ('selective', 'generated'):
            expected = False
        if arm == 'faults':
            expected = ((name in ('tracked', 'predicted') and expected) or
                        (name == 'detected' and mode in ('move', 'private_spare', 'private_live')))
        assert changed == expected, (name, mode)
        row = counts[name, mode]
        row['samples'] += 1
        row['roots'] += changed
        if changed:
            assert set(a[12:]).intersection(b[12:]) <= {'0'}
        elif mode == 'move':
            assert a[7:9] == ['2', '1'] and set(a[12:]).isdisjoint(b[12:])
        elif mode in ('private_spare', 'private_live'):
            # When Path's outer vector is private, only its address is visible
            # before publication. The reader checks all relocated children.
            assert a[4] == 'P' and a[5] != b[5] and a[7] == '1'
            for x, y in zip(a[12:], b[12:]):
                assert (x != y) == (x == a[5])
            if mode == 'private_spare':
                assert b[4] == 'N' and b[10] == '0'
        else:
            assert a[12:] == b[12:] and a[10] == b[10]
        if a[6] != '0':
            row['siblings'] += 1
            row['siblings_replaced'] += a[6] != b[6]
        if a[7] != '0':
            row['private_inputs'] += 1
    assert counts.keys() == patterns.keys() and all(x['samples'] == 20 for x in counts.values())
    return counts


def check_replay(block, arm):
    counts = defaultdict(Counter)
    for a, b in traces(block, arm, 'replay'):
        key = a[0], meta[a[0]][int(a[1])]
        changed = a[2] != b[2]
        assert all((x != y) == changed for x, y in zip(a[2:], b[2:], strict=True))
        counts[key]['samples'] += 1
        counts[key]['roots'] += changed
    assert counts.keys() == replay.keys()
    for k, (n, changed) in replay.items():
        assert counts[k]['samples'] == n
        assert counts[k]['roots'] == (0 if arm in ('selective', 'generated') else changed)
    return counts


storage = []
for test, check in [('patterns', check_patterns), ('replay', check_replay)]:
    for arm in ('base', control, 'generated'):
        counts = check('check1', arm)
        assert counts == check('check2', arm)
        print(test, arm, sum(counts.values(), Counter()))
        for (name, mode), c in counts.items():
            storage.append(dict(test=test, arm=arm, name=name, case=mode, samples=c['samples'],
                                root_replacements=c['roots'], siblings=c['siblings'],
                                sibling_replacements=c['siblings_replaced']))
save('storage.csv', storage)
faults = (root / ('hybrid-failure.log' if check_hybrid else 'failure.log')).read_text()
assert faults.count('interrupted after header replacement') == 20
assert faults.count('incomplete repair') == 40
print('faults', sum(check_patterns('check', 'faults').values(), Counter()))

blocks = []
groups = defaultdict(list)
for block in range(1, 7):
    for arm in ('base', control, 'generated'):
        samples = defaultdict(list)
        for a, b in traces(f'run{block}', arm, 'cost'):
            assert a[:3] == b[:3]
            name, serial, mode = a[:3]
            changed = ''.join(str(int(x != y)) for x, y in zip(a[3:7], b[3:7], strict=True))
            # Root, outer allocation, first child, last child. In the empty
            # footprint control the null pointer remains null on both sides.
            if mode == 'direct' or (name == 'path' and mode == 'empty'):
                expected = '0000'
            elif arm not in ('selective', 'generated'):
                expected = '1110' if mode == 'empty' else '1111'
            else:
                expected = dict(empty='0000', one_private='0001',
                                private_parent='0100', all_private='0111')[mode]
            assert changed == expected, (name, mode, changed)
            if int(serial) >= 100:
                samples[name, mode].append(tuple(map(int, a[-2:])))
        assert len(samples) == 10
        for (name, mode), values in samples.items():
            assert len(values) == 200
            stats = {}
            for clock, series in zip(('wall', 'cpu'), zip(*values)):
                stats[clock + '50'] = median(series) / 1000
                stats[clock + '95'] = sorted(series)[189] / 1000
            groups[name, mode, arm].append(stats)
            blocks.append(dict(block=block, name=name, mode=mode, arm=arm, **stats))
assert reference['generated'] == reference[control] == reference['faults']
save('blocks.csv', blocks)
rows = []
for (name, mode, arm), results in groups.items():
    assert len(results) == 6
    row = dict(name=name, mode=mode, arm=arm)
    for stat in results[0]:
        row[stat] = round(median(r[stat] for r in results), 3)
    row['faster_blocks'] = sum(x['wall50'] < y['wall50'] for x, y in
                               zip(results, groups[name, mode, 'base'], strict=True))
    rows.append(row)
save('cost.csv', rows)
