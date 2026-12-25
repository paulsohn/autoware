"""Compare E and F separately to C, holding the payload contract fixed."""
import csv
import sys
from statistics import median
from pathlib import Path

root=Path(sys.argv[1])
with (root/'results.csv').open() as stream:
    rows=list(csv.DictReader(stream))
idx={(int(r['round']),int(r['hz']),r['arm']):r for r in rows}
if len(idx)!=72 or len(rows)!=72:
    raise ValueError('incomplete handoff matrix')
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow('hz arm metric median native_ratio C_ratio wins_vs_C delta_from_C within_120'.split())
for hz in (10,50):
    for name in ('native-image','C-view','E-view','F-view','C-image','F-image'):
        for metric in ('delivery50','delivery95','total50','total95','cpu'):
            def values(arm):
                return [float(idx[i,hz,arm][metric]) for i in range(6)]
            def ratios(ref):
                return [x/y for x,y in zip(data,ref)]
            data=values(name)
            native=values('native-image')
            common=[hz,name,metric,round(median(data),4),round(median(ratios(native)),4)]
            if name=='native-image':
                out.writerow(common+['','','',''])
                continue
            base=values('C-'+name.split('-')[1])
            differences=[x-y for x,y in zip(data,base)]
            out.writerow(common+[round(median(ratios(base)),4),sum(x<0 for x in differences),
                                 round(median(differences),4),sum(x<=1.2 for x in ratios(native))])
