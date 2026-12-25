"""Aggregate complete rounds only, including matched timings and CPU storage identity."""
import csv
import math
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
assert (root/'status').read_text().strip() == 'passed'
# The original harness targeted the second hop in a single-hop run.
wrong_topic = '989be33736122d8977e55a3d385a294e5709f7e569b338fdbecf2dd461dde51d'
unselected = wrong_topic in (root/'inputs').read_text().split()
arms = ['native', 'base', 'direct', 'early', 'cached-layout', 'packed']
metrics = ['prepare', 'publish', 'admission', 'dispatch', 'delivery', 'total']
values = {}
for i in range(1, 5):
    for arm in arms:
        d = root / f'{i}-{arm}'
        assert (d/'passed').exists()
        paths = sorted(d.glob('*.csv'))
        assert len(paths) == dict(native=5, base=7, direct=5, early=5).get(arm, 4)
        for path in paths:
            with path.open() as f:
                rows = list(csv.DictReader(f))
            assert len(rows) == 60
            for metric in metrics:
                if arm == 'native' and metric in ('publish','admission','dispatch'):
                    continue
                samples = sorted(int(r[metric])/1000 for r in rows[10:])
                for q, x in [('median',median(samples)), ('p95',samples[math.ceil(len(samples)*.95)-1])]:
                    values.setdefault((path.stem,arm,metric,q),[]).append(x)
w = csv.writer(sys.stdout, lineterminator='\n')
w.writerow(['case','arm','metric','quantile','us','vs_base','vs_native','wins_vs_base','r1','r2','r3','r4'])
for (name,arm,metric,q), xs in sorted(values.items()):
    assert len(xs) == 4
    control = values[name,'base',metric,q]
    native = values.get((name.replace('imageView','image'),'native',metric,q))
    def ratio(other):
        return round(median(a/b for a,b in zip(xs, other)),4) if other else ''
    label = "unselected-control" if unselected and arm == "direct" else arm
    w.writerow([name,label,metric,q,round(median(xs),3),ratio(control),ratio(native),
                sum(a < b for a,b in zip(xs,control)), *(round(x,3) for x in xs)])
