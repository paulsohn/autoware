from pathlib import Path
from statistics import median,quantiles
import sys
def times(p,i):
    return [int(l.split()[i]) for l in p.read_text().splitlines()][24:]
print("run,entry,borrow,header,resize,assign,stamp,ipc_admit,queue,wake,take,dispatch,copy_to_send,publish_to_ipc,ipc_to_callback,delivery,delivery95")
for p in sorted(Path(sys.argv[1]).glob('*/raw0')):
    d=p.parent
    if not (d/'usage.json').exists(): continue
    stamps=sorted((int(t),label) for f in d.glob('intervals-*') for label,t in map(str.split,f.read_text().splitlines()))
    rows=[]
    for a,b in zip(times(p,2),times(d/'raw1',0)):
        marks=[(t,label) for t,label in stamps if a<=t<=b]
        assert [label for t,label in marks]=='borrow copy resize assign send ipc admit ready take taken'.split(),(d,a,b,marks)
        t=[a]+[t for t,label in marks]+[b]
        rows.append([v-u for u,v in zip(t,t[1:])]+[t[5]-t[2],t[6]-a,b-t[6],b-a])
    assert len(rows)==50
    cols=list(zip(*rows))
    print(d.name,*(round(v/1000,2) for v in [*map(median,cols),quantiles(cols[-1],n=100,method='inclusive')[94]]),sep=',')
