"""Inspect the last CPU seen by each mark and the elapsed time to the first scan."""
import csv
from pathlib import Path
from statistics import median

with open('placement.csv', 'w') as out:
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow('run role timed same_cpu worker_cpu_changes waiter_cpu_changes signal_to_resume_us'.split())
    for p in sorted(Path('traces').glob('*.ok')):
        for role in ['filter','filter2','sub']:
            with p.with_suffix('.' + role).open() as stream:
                rows = sorted((int(t), k, int(tid), int(cpu))
                              for t,k,_,tid,cpu in csv.reader(stream))
            rx = [r for r in rows if r[1] == 'received']
            take = [r for r in rows if r[1] == 'take']
            assert len(rx) == len(take) == 60
            workers, waiters, times = [], [], []
            for start, end in list(zip(rx,take))[10:]:
                signal = next(r for r in rows if r[1]=='signal' and r[2]==start[2] and r[0]>=start[0])
                resume = next(r for r in reversed(rows) if r[1]=='resume' and r[2]==end[2] and r[0]<=end[0])
                assert signal[2] != resume[2] and signal[0] <= resume[0]
                workers.append(signal[3])
                waiters.append(resume[3])
                times.append((resume[0]-signal[0])/1000)
            def changes(values):
                return sum(a != b for a,b in zip(values,values[1:]))
            writer.writerow([p.stem, role, len(times), sum(a==b for a,b in zip(workers,waiters)),
                             changes(workers), changes(waiters), round(median(times),3)])
