from pathlib import Path
from statistics import median
from collections import defaultdict
import csv,sys
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(['mode','stage','median_us','frames'])
for case in ('image-10-4194304','view-10-4194304','image-50-65536','view-50-65536'):
    times=defaultdict(list)
    for folder in Path('A').glob('?-'+case):
        marks=defaultdict(list)
        for f in folder.glob('intervals-*'):
            for row in f.read_text().splitlines():
                key, t=row.split()
                marks[key].append(int(t))
        for path in ('begin_write create walk serialize publish allocate store payload send',
                     'begin_read deserialize collect retain install read_done'):
            keys=path.split()
            for start,end in zip(keys,keys[1:]):
                assert len(marks[start])==len(marks[end])==60
                times[start].extend((b-a)/1000 for a,b in zip(marks[start][10:],marks[end][10:]))
    for name, values in times.items():
        assert min(values)>=0
        writer.writerow([case,name,round(median(values),3),len(values)])
