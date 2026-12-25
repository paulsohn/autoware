"""Paired median statistics for matched native and C runs. Never use the tracer for delivery."""
import csv
from pathlib import Path
from statistics import median
import sys

writer=csv.writer(sys.stdout,lineterminator='\n')
metrics=['delivery50','delivery95','total50','total95','cpu']
writer.writerow(['run','hz','scans','pin',*[f'{a}_{k}' for a in ['native','C','ratio'] for k in metrics],
                 'C_verify50','diag_wait50','diag_wait95'])
for source in sys.argv[1:]:
    path=Path(source)
    with path.open() as f:
        rows=list(csv.DictReader(f))
    idx={(int(r['hz']),int(r['scans']),int(r['pinned']),r['arm'],int(r['trial'])):r for r in rows}
    groups=sorted({i[:3] for i in idx})
    if len(idx)!=len(rows) or len(groups)*9!=len(rows) or len(rows) not in (36,63):
        raise ValueError(f'incomplete matrix: {source}')
    for key in groups:
        def values(arm,k):
            return [float(idx[*key,arm,i][k]) for i in range(3)]
        data=[median(values(a,k)) for a in ('native','C') for k in metrics]
        data.extend(median(x/y for x,y in zip(values('C',k),values('native',k))) for k in metrics)
        data.extend([median(values('C','verify50')),median(values('diag','wait50')),median(values('diag','wait95'))])
        writer.writerow([path.stem if path.stem!='results' else path.parent.name,*key,*[round(x,4) for x in data]])
