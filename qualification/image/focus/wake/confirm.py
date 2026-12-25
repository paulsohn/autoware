import json
from pathlib import Path
from statistics import median
root=Path('confirmstudy/confirm25')
assert (root/'COMPLETE').exists()
events=[l.split() for l in (root/'host').read_text().splitlines() if l[0].isdigit()]
assert all(row[4:7]==['True','True','87B998E64119975CFE16348'] and row[2:4]==events[0][2:4] for row in events)
print('min_MiB',min(int(x[1]) for x in events))
d={}
for p in (Path(__file__).with_name('paired.jsonl'),root/'results.jsonl'):
    for r in map(json.loads,p.read_text().splitlines()):
        if r['probe']=='path80' and r['hz']==10:
            d.setdefault(r['trial'],{})[r['arm']]=r
assert sorted(d)==list(range(12))
for key in ('steady_prep','steady_delivery','steady_total'):
    for k in (1,2):
        ratios=[v['early']['metrics'][key][k]/v['p5']['metrics'][key][k] for v in d.values()]
        print(key,[0,50,95][k],round(median(ratios),4),sum(v<1 for v in ratios),'wins of 12')
print('CPU', round(median(v['early']['cpu_s']/v['p5']['cpu_s'] for v in d.values()),4))
