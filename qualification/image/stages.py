from pathlib import Path
import statistics as st
import csv, sys
out=csv.writer(sys.stdout,lineterminator='\n')
keys='received admit queued wait take read detach metadata collect retain install done finish taken callback'.split()
out.writerow(['hz','acquirer','n',*keys[:-1],'notify_duration','delivery'])
for hz in (10,50):
    groups={'worker':[], 'executor':[]}
    for folder in Path('stages').glob(f'*-{hz}-D'):
        def rows(name):
            return [line.split() for line in (folder/name).read_text().splitlines()]
        marks={}
        for log in folder.glob('intervals-*'):
            for name,t in rows(log.name):
                marks.setdefault(name,[]).append(int(t))
        for values in marks.values():
            assert len(values)==60
            values.sort()
        receive=[r for r in rows('trace1') if r[0]=='R']
        waits=[int(r[2]) for r in rows('trace1') if r[0]=='W']
        for i,(r,tx,rx) in enumerate(zip(receive, rows('raw0'),rows('raw1'))):
            if i<10: continue
            d={k:v[i] for k,v in marks.items()}
            d.update(received=int(r[3]),callback=int(rx[0]))
            d['wait'],=[w for w in waits if d['received']<=w<=d['take']]
            spans=[(d[b]-d[a])/1000 for a,b in zip(keys,keys[1:])]
            assert min(spans)>=0
            groups['executor' if r[5]==rx[7] else 'worker'].append(spans+[(d['notified']-d['queued'])/1000,(d['callback']-int(tx[2]))/1000])
    assert sum(map(len,groups.values()))==150
    for name, group in groups.items():
        out.writerow([hz,name,len(group),*[round(st.median(c),3) for c in zip(*group)]])
