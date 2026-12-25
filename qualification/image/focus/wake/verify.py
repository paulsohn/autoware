from pathlib import Path
import json
from statistics import median as mid
from collections import defaultdict
import sys
dest=Path(__file__).parent
data=defaultdict(dict)
for study,run,expected in [('wake','wake',12),('exec','detail',24),('early','early',32),('late','late',32)]:
    path=Path(study+'study')/(run+'25')
    assert (path/'COMPLETE').exists()
    events=[s.split() for s in (path/'host').read_text().splitlines() if s[0].isdigit()]
    assert all(row[4:7]==['True','True','87B998E64119975CFE16348'] for row in events)
    assert all(row[2:4]==events[0][2:4] for row in events)
    (dest/(run+'.sha256')).write_bytes((path/'inputs.sha256').read_bytes())
    rows=list(map(json.loads,(path/'results.jsonl').read_text().splitlines()))
    assert len(rows)==expected
    print(run,len(rows),min(int(row[1]) for row in events))
    for r in rows:
        folder=path/'{probe}-{trial}-{arm}-micro-path-{hz}-{size}'.format(**r)
        tx=(folder/'raw0').read_text().splitlines()
        rx=(folder/'raw1').read_text().splitlines()
        assert len(tx)==len(rx)==74
        assert all(a.split()[6]!=b.split()[5] for a,b in zip(tx,rx))
        if study in ('early','late'):
            key=r['probe'],r['hz'],r['trial']
            assert r['arm'] not in data[key]
            data[key][r['arm']]=r
assert len(data)==32
print('metric,percentile,baseline,candidate,paired_ratio,paired_delta_us,wins,min_ratio,max_ratio')
for phase in ['steady_delivery','steady_total']:
    for k in [1,2]:
        pairs=[(r['p5']['metrics'][phase][k],r['early']['metrics'][phase][k]) for r in data.values()]
        ratios=[b/a for a,b in pairs]
        print(phase,[0,50,95][k],*(round(x,4) for x in [mid(a for a,b in pairs),mid(b for a,b in pairs),mid(ratios),mid(b-a for a,b in pairs),sum(b<a for a,b in pairs),min(ratios),max(ratios)]),sep=',')
