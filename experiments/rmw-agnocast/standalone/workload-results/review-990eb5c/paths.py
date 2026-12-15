from pathlib import Path
from statistics import quantiles,median
import csv

def stats(xs):
    return [round(median(xs),2),round(quantiles(xs,n=100,method='inclusive')[94],2)]
for directory in ('paths','repeats'):
  with open(directory+'.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow('tag frames hz cpu_s p50_us p95_us'.split())
    for ok in sorted(Path(directory).glob('*.ok')):
        with ok.with_suffix('.csv').open() as src:
            data=list(csv.reader(src))
        assert [int(x[0]) for x in data]==list(range(60))
        with ok.with_name(ok.stem+'-resources.csv').open() as src:
            res,=csv.DictReader(src)
        assert int(res['verified_frames'])==60
        cpu=float(res['child_user_s'])+float(res['child_system_s'])
        w.writerow([ok.stem,60,round(float(ok.with_suffix('.rate').read_text()),2),
                    round(cpu,4),*stats([int(row[1])/1000 for row in data[10:]])])
