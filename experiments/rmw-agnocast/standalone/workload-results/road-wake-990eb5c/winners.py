"""Identify the thread that obtained each loan before the successful RCL take."""
import csv
from pathlib import Path
from statistics import median

with open('winners.csv', 'w') as stream:
    out = csv.writer(stream, lineterminator='\n')
    out.writerow(['run','role','executor','worker','receive_to_take_us','inline_us','worker_us'])
    for path in sorted(Path('traces').glob('*.ok')):
        for role in ['filter','filter2','sub','tap']:
            with path.with_suffix('.'+role).open() as src:
                rows = list(csv.reader(src))
            def stamps(label):
                return [(int(t),int(tid)) for t,k,_,tid,_ in rows if k == label]
            rx, take = stamps('received'), stamps('take')
            assert len(rx) == len(take) == 60, (path,role,len(rx),len(take))
            times = [[],[]]
            for (x,a),(y,b) in list(zip(rx,take))[10:]:
                assert x <= y
                times[int(a != b)].append((y-x)/1000)
            out.writerow([path.stem,role,*map(len,times),round(median(sum(times,[])),2),
                          *[round(median(t),2) if t else '' for t in times]])
