from pathlib import Path
from statistics import median
from collections import defaultdict
def stamps(f,k):
    return [int(l.split()[k]) for l in f.read_text().splitlines()][24:]
root=Path('receivestudy/receive25')
samples=defaultdict(list)
for p in sorted(root.glob('*/raw0')):
    d=p.parent
    if not (d/'usage.json').exists(): continue
    starts=[]
    for f in d.glob('intervals-*'):
        marks=[l.split() for l in f.read_text().splitlines()]
        for i,(kind,t) in enumerate(marks):
            if kind=='grant':
                assert marks[i-1][0]=='start'
                starts.append((int(marks[i-1][1]),int(t)))
    values=[]
    for a,b in zip(stamps(p,2),stamps(d/'raw1',0)):
        matches=[(x,y) for x,y in starts if a<=x<=y<=b]
        assert len(matches)==1,(d,a,b,matches)
        x,y=matches[0]
        values.append((x-a,y-x,b-y,b-a))
    assert len(values)==50
    _,trial,arm,_,_,hz,_=d.name.split('-')
    samples[hz,arm].append([median(col)/1000 for col in zip(*values)])
print('hz,arm,launches,publish_to_receive,receive_and_map,grant_to_callback,delivery')
for (hz,arm),runs in sorted(samples.items()):
    print(hz,arm,len(runs),*(round(median(col),2) for col in zip(*runs)),sep=',')
if (root/'COMPLETE').exists():
    assert len(samples)==6 and all(len(v)==3 for v in samples.values())
