"""Summarize per-launch percentiles and the three slowest measured callbacks."""
import csv
import statistics as st
import sys
from pathlib import Path

root = Path(sys.argv[1])
assert (root/'status').read_text().strip() == 'passed'
data = {}
for arm in ('base','packed','copy-trial','copy-profile-packed'):
    for i in range(1, 5 if arm.startswith('copy-') else 7):
        d = root / f'{i}-{arm}'
        assert (d/'passed').exists()
        files = sorted(d.glob('*.csv'))
        assert len(files) == (4 if arm == 'copy-trial' else 1)
        for f in files:
            with f.open() as src:
                rows = list(csv.DictReader(src))
            assert len(rows) == 60
            rows = rows[10:]
            for key in ('prepare','publish','admission','dispatch','delivery','total',
                        'before','reserve','assign','after','cpu'):
                if key not in rows[0]:
                    continue
                xs = sorted(int(r[key])/1000 for r in rows)
                for q, result in [('median',st.median(xs)), ('p95',xs[47])]:
                    data.setdefault((f.stem,arm,key,q),[]).append(result)
            if 'faults' in rows[0]:
                for label, group in [('all', rows), ('slow3',sorted(rows,key=lambda r:int(r['delivery']))[-3:])]:
                    for key in ('faults','switches','migration'):
                        n = sum(r['first']!=r['last'] if key=='migration' else int(r[key])>0 for r in group)
                        data.setdefault((f.stem,arm,key,label),[]).append(n)
                    for key in ('reserve','assign','dispatch','publish','cpu','delivery'):
                        data.setdefault((f.stem,arm,key,label),[]).append(st.median(int(r[key])/1000 for r in group))
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','arm','metric','summary','median_of_runs','ratio','wins','r1','r2','r3','r4','r5','r6'])
for (name,arm,key,q), xs in sorted(data.items()):
    ref={'packed':'base','copy-profile-packed':'copy-trial'}.get(arm)
    ys=data.get((name,ref,key,q))
    pair= [round(st.median(x/y for x,y in zip(xs,ys)),4),sum(x<y for x,y in zip(xs,ys))] if ys and min(ys)>0 else ['','']
    w.writerow([name,arm,key,q,round(st.median(xs),3),*pair,*(round(x,3) for x in xs)])
