"""Validate the saved per-arm evidence, including the expected negative controls."""
from ast import literal_eval
import csv
from pathlib import Path

def read(name):
    with open(name+'.csv') as stream:
        return list(csv.DictReader(stream))

for version in ('race', 'guarded'):
    suffix = '' if version == 'race' else '-guarded'
    tests = Path('tests'+suffix+'.txt').read_text()
    assert tests.count('Passed') == 25 and 'Skipped' not in tests
    data = Path('check'+suffix+'.txt').read_text().splitlines()
    assert sum(line.startswith('worker ') for line in data) == data.count('variant base')*6 + 6
    for line in data:
        if line.startswith('burst '):
            assert literal_eval(line.split(' ',4)[4]) == list(range(16))
        if line.startswith('worker '):
            assert line.split()[2] == line.split()[3]
    assert sum(line.startswith('burst ') for line in data) == (24 if suffix == '' else 12)
    hold = Path('hold'+suffix+'.txt').read_text()
    assert '16/16' in hold
    assert 'guard while notification is held: ready' in hold
    assert ('guard while notification is held: blocked' in hold) == (version == 'race')
assert sum(line.startswith('direct hold ') and line.endswith(': 2')
           for line in Path('control.txt').read_text().splitlines()) == 3
assert len(read('runs')) == 40 and len(read('paired')) == 16
assert len(read('winners')) == 32
for row in read('winners'):
    assert int(row['executor']) + int(row['worker']) == 50
print('Verified 40 launches, 50 contracts, 36 bursts, retirement and guard controls')
