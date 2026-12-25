"""Separate successful executor acquisition from acquisition by a different thread."""
from pathlib import Path
from statistics import median
import csv,sys

out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow('hz arm acquirer n delivery receive_to_wait wait_to_callback'.split())
for hz in (10,50):
    for arm in sys.argv[2:]:
        groups={'worker':[], 'executor':[]}
        for i in range(3):
            root=Path(sys.argv[1])/f'{i}-{hz}-{arm}'
            def rows(name):
                return [l.split() for l in (root/name).read_text().splitlines()]
            rr=[r for r in rows('trace1') if r[0]=='R']
            waits=[r for r in rows('trace1') if r[0]=='W']
            for j,(r,t,x) in enumerate(zip(rr,rows('raw0'),rows('raw1'))):
                if j<10: continue
                begin,end,received=int(t[2]),int(x[0]),int(r[3])
                hit,=[w for w in waits if received<=int(w[2])<=end]
                assert hit[5]==x[7]
                ready=int(hit[2])
                groups['executor' if r[5]==x[7] else 'worker'].append((end-begin,ready-received,end-ready))
        assert sum(map(len,groups.values()))==150
        for label,data in groups.items():
            out.writerow([hz,arm,label,len(data),*[round(median(col)/1e3,3) for col in zip(*data)]])
