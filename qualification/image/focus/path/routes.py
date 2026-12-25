from pathlib import Path
from statistics import median
from collections import defaultdict
print('route,label,poses,admitted_by,n,ipc_to_admit,admit_to_take,taken_to_callback,ipc_to_callback,delivery')
rows=defaultdict(list)
for root in ('diag25','direct25'):
    assert (Path(root)/'COMPLETE').exists()
    for p in sorted(Path(root).glob('*-trace*/raw0')):
        d=p.parent
        stamps=sorted((int(t),label,f.name) for f in d.glob('intervals-*') for label,t in map(str.split,f.read_text().splitlines()))
        def times(p,i):
            return [int(l.split()[i]) for l in p.read_text().splitlines()][24:]
        for a,b in zip(times(p,2),times(d/'raw1',0)):
            marks=[(t,label,f) for t,label,f in stamps if a<=t<=b]
            assert [label for t,label,f in marks]=='borrow copy resize assign send ipc admit ready take taken'.split()
            ipc,admit,ready,take,taken=marks[-5:]
            same=admit[2]==take[2]
            key=('direct' if 'direct' in d.name else 'p5',d.name.split('-')[0],int(d.name.split('-')[-1]),'executor' if same else 'worker')
            rows[key].append([admit[0]-ipc[0],take[0]-admit[0],b-taken[0],b-ipc[0],b-a])
for key,v in sorted(rows.items()):
    print(*key,len(v),*[round(median(t)/1000,2) for t in zip(*v)],sep=',')
