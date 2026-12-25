from collections import defaultdict
from statistics import median
from pathlib import Path
root=Path('dispatchstudy/dispatch25')
samples=defaultdict(list)
for p in sorted(root.glob('*/raw0')):
    d=p.parent
    if not (d/'usage.json').exists(): continue
    stamps=sorted((int(t),label,f.name) for f in d.glob('intervals-*') for label,t in map(str.split,f.read_text().splitlines()))
    def times(p,i):
        return [int(l.split()[i]) for l in p.read_text().splitlines()][24:]
    _,trial,arm,_,_,hz,_=d.name.split('-')
    for a,b in zip(times(p,2),times(d/'raw1',0)):
        marks=[(t,label,f) for t,label,f in stamps if a<=t<=b]
        grant,=[m for m in marks if m[1]=='grant']
        taken,=[m for m in marks if m[1]=='taken']
        owner=grant[2]
        exec_id=taken[2]
        t=[grant[0]]
        for label in ('admit','ready','wait','enter','take','taken'):
            tid=owner if label in ('admit','ready') else exec_id
            eligible=[x for x,l,f in marks if l==label and x>=t[-1] and f==tid]
            assert eligible,(d,marks)
            t.append(eligible[0])
        t.append(b)
        samples[hz,arm,'executor' if owner==exec_id else 'worker'].append([y-x for x,y in zip(t,t[1:])]+[b-grant[0]])
print('hz,arm,admission,frames,grant_admit,admit_ready,ready_wait,wait_enter,enter_take,take_taken,taken_callback,grant_callback')
for key,rows in sorted(samples.items()):
    print(*key,len(rows),*(round(median(v)/1000,2) for v in zip(*rows)),sep=',')
if (root/'COMPLETE').exists():
    assert sum(map(len,samples.values()))==600
