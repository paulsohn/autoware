"""Reject incomplete launch matrices or mislabelled diagnostic builds."""
import csv
from pathlib import Path


def read(name):
    with open(name + '.csv') as stream:
        return list(csv.DictReader(stream))


runs = read('runs')
traces = {f'{arm}-loan-branched-{hz}-{i}' for arm in ('probe', 'probePipe')
          for hz in (10, 50) for i in range(1, 3)}
timed = {f'{arm}-loan-branched-{hz}-{i}' for arm in ('base', 'pipe')
         for hz in (10, 50) for i in range(1, 9)}
assert {r['run'] for r in runs} == traces | timed
assert {r['run'] for r in read('split')} == traces
assert len(read('paired')) == 16
assert len(read('windows')) == 64
assert sum(int(r['timed']) for r in read('placement')) == 1200
for name in traces:
    for role in ('filter','filter2','sub'):
        events = Path(f'traces/{name}.{role}').read_text()
        assert (',polled,' in events) == name.startswith('probePipe')
        assert 'overflow' not in events
print('Verified 32 timed runs and 8 diagnostic runs')
