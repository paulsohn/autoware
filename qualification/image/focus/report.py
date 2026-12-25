"""Summarize complete focused rounds. Pair each arm with its own round."""
import csv
import json
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
records = [json.loads(line) for line in (root/'results.jsonl').read_text().splitlines()]
if not (root/'COMPLETE').exists() or len(records) != 105:
    raise SystemExit('Incomplete run')
groups = {}
for r in records:
    if r['probe'] == 'timing':
        key = r['kind'], r['hz'], r['size']
        block = groups.setdefault(key, {}).setdefault(r['trial'], {})
        assert r['arm'] not in block
        block[r['arm']] = r
assert len(groups) == 5
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow('kind hz size metric native p5 C p5_native C_native C_p5 C_p5_min C_p5_max C_faster_rounds'.split())
for key, rounds in groups.items():
    assert set(rounds) == set(range(6))
    for label in [*rounds[0]['native']['metrics'], 'cpu_s', 'peak_child_kib']:
        for index in ([None] if label in ('cpu_s','peak_child_kib') else [1,2]):
            def value(row):
                if index is None:
                    return row[label]
                return row['metrics'][label][index]
            samples = [[value(group[arm]) for group in rounds.values()] for arm in ('native','p5','C')]
            native, base, candidate = samples
            def ratios(a,b):
                return [x/y for x,y in zip(a,b)]
            relative = ratios(candidate,base)
            name = label if index is None else label + ('50_us' if index == 1 else '95_us')
            metrics = [*map(median,samples),median(ratios(base,native)),median(ratios(candidate,native)),
                       median(relative),min(relative),max(relative)]
            out.writerow([*key,name,*(round(x,4) for x in metrics),sum(x<1 for x in relative)])

