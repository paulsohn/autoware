"""Reconcile the frozen run, including controls that did not complete."""
import csv
from pathlib import Path
from collections import Counter

results=Path(__file__).parent/'results'
def rows(name):
    with (results/f'{name}.csv').open() as f:
        return list(csv.DictReader(f))

assert Counter(r['stack'] for r in rows('mapped'))==dict(candidate=106,native=74,zenoh=74,cyclone=72)
assert len(rows('launches'))==302
assert len(rows('churn'))==6
assert len(rows('road-checks'))==22
assert len(rows('failures'))==4 and all(r['arm']=='cyclone' for r in rows('failures'))
assert len(rows('gateway'))==36 and all(r['delivered']=='110' for r in rows('gateway'))
assert len(rows('payload'))==160 and all(r['frames']=='60' for r in rows('payload'))
graphs={(r['hz'],r['round'],r['arm'],r['topology']) for r in rows('composition')}
assert len(graphs)==126
assert all(r['frames']=='100' for r in rows('composition'))
assert all(float(r['suspend_seconds'])<.01 for r in rows('host'))
assert all(r['far']=='32' for r in rows('delivery') if r['expected']=='32')
for r in rows('road-checks'):
    if r['trial'].startswith('cpp'):
        assert r['status']=='pass'
        assert r['sync_input']==('views=0 copies=855' if 'cpu' in r['trial'] else 'views=855 copies=0')
print('Verified 652 workload runs, including four failed road controls')
