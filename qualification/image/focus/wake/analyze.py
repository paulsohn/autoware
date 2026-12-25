from pathlib import Path
import sys, statistics as st
from collections import defaultdict
root=Path(sys.argv[1])
assert (root/'COMPLETE').exists()
groups=defaultdict(list)
for folder in sorted(root.glob('*512')):
    probe,trial,arm,_,_,hz,_=folder.name.split('-')
    stamps=sorted((int(t),label,f.name) for f in folder.glob('intervals-*') for label,t in map(str.split,f.read_text().splitlines()))
    def times(p,i):
        return [int(l.split()[i]) for l in (folder/p).read_text().splitlines()][24:]
    for a,b in zip(times('raw0',2),times('raw1',0)):
        m=defaultdict(list)
        for t,k,f in stamps:
            if a<=t<=b:m[k].append((t,f))
        def val(k):return m[k][-1][0]
        assert all(len(m[k])==1 for k in ('ready','admit','wait','taken','enter','take')),m
        owner='executor' if m['ready'][0][1]==m['take'][0][1] else 'worker'
        polls=len(m['poll'])
        assert polls and polls==len(m['locked'])==len(m['locking'])
        ready=val('ready')
        notified=next(t for t,k,f in stamps if t>=ready and k=='notified' and f==m['ready'][0][1])
        groups[hz,owner,polls].append([notified-ready,val('poll')-ready,val('poll')-notified,val('locking')-val('poll'),val('locked')-val('locking'),val('wait')-val('locked'),val('wait')-ready,val('enter')-val('wait'),val('taken')-val('enter'),b-val('taken'),b-ready,b-a])
print('hz,owner,polls,n,notify,ready_poll,notifyend_poll,poll_lock,lock,locked_return,ready_return,return_take,take,dispatch,ready_callback,delivery')
for key,v in sorted(groups.items()):print(*key,len(v),*[round(st.median(x)/1000,3) for x in zip(*v)],sep=',')
assert sum(map(len,groups.values()))==50*len(list(root.glob('*512')))
