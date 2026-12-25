from collections import defaultdict
from pathlib import Path
from statistics import median
import sys
root=Path(sys.argv[1])
rows=defaultdict(list)
for d in sorted(root.glob('*512')):
    if not (d/'usage.json').exists():continue
    label,trial,arm,_,_,hz,_=d.name.split('-')
    stamps=[]
    for pattern in ('intervals-*','markers-*'):
        for f in d.glob(pattern):
            for row in f.read_text().splitlines():
                k,t,*_=row.split()
                stamps.append((int(t),k,f.name.split('-')[-1]))
    stamps.sort()
    def times(file,i):
        return [int(l.split()[i]) for l in (d/file).read_text().splitlines()][24:]
    for a,b in zip(times('raw0',2),times('raw1',0)):
        frame=[(t,k,f) for t,k,f in stamps if a<=t<=b]
        owner,=[f for t,k,f in frame if k=='ready']
        receiver,=[f for t,k,f in frame if k=='enter']
        order=[k for t,k,f in frame if f==receiver]
        mark={k:t for t,k,f in frame if f==receiver or k in ('ready','notified')}
        if 'dump' in sys.argv:
            print(order)
            break
        keys='ready wait rmw_return rcl_return worked select selected execute subscription loan enter taken'.split()
        assert all(order.count(k)==1 for k in keys[1:]),(d,order)
        ts=[mark[k] for k in keys]+[b]
        assert sorted(ts)==ts
        parts=[y-x for x,y in zip(ts,ts[1:])]
        parts.extend([mark['wait']-mark['poll'],mark['enter']-mark['wait'],b-mark['ready'],b-a])
        rows[hz,arm,'exec' if owner==receiver else 'worker',int('quick' in order and order.index('quick')>len(order)-1-order[::-1].index('poll') and 'signal' not in order[order.index('quick'):])].append(parts)
if 'dump' in sys.argv:sys.exit()
print('hz,arm,admit,shortcut,n,ready_wait,wait_cleanup,rcl_wait,work,select_entry,selection,exec_entry,until_sub,can_loan,loan_enter,take,dispatch,last_poll_wait,wait_enter,ready_cb,delivery')
for key,v in sorted(rows.items()):
    print(*key,len(v),*(round(median(x)/1000,3) for x in zip(*v)),sep=',')
if (root/'COMPLETE').exists():assert sum(map(len,rows.values()))==1200
