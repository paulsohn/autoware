"""Use matched round ratios, with the same native reference for both ownership modes."""
import csv
from statistics import median
import sys

rows = list(csv.DictReader(open(sys.argv[1])))
index = {(int(r['hz']), r['arm'], int(r['round'])): r for r in rows}
if len(index) != 84 or len(rows) != len(index):
    raise ValueError('expected six complete rounds')
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow('hz arm metric median native_ratio p5_ratio wins_vs_p5 within_120'.split())
for hz in (10,50):
    for arm in ('native-image','p5-image','B-image','C-image','p5-view','B-view','C-view'):
        for key in ('prep50','prep95','delivery50','delivery95','total50','total95','cpu'):
            def values(label):
                return [float(index[hz,label,i][key]) for i in range(6)]
            data = values(arm)
            native = values('native-image')
            base = values('p5-'+arm.split('-')[1])
            def ratios(ref):
                return [x/y for x,y in zip(data,ref)]
            out.writerow([hz,arm,key,round(median(data),4),round(median(ratios(native)),4),
                          round(median(ratios(base)),4),sum(x<1 for x in ratios(base)),
                          sum(x<=1.2 for x in ratios(native))])
