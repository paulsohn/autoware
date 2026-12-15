"""Match the worker that received each cloud to the executor that took it."""
import csv
from pathlib import Path
from statistics import median

def split(path, role):
    with path.with_suffix('.' + role).open() as f:
        rows = sorted((int(t), event, int(thread), int(cpu))
                      for t, event, _, thread, cpu in csv.reader(f))
    def matches(name):
        return [e for e in rows if e[1] == name]
    def after(start, name):
        return next(e for e in rows if e[0] >= start[0] and e[2] == start[2] and e[1] == name)
    def before(end, name):
        return next(e for e in reversed(rows) if e[0] <= end[0] and e[2] == end[2] and e[1] == name)
    assert len(matches('received')) == len(matches('take')) == 60
    for rx, take in zip(matches('received'), matches('take')):
        worker = [after(rx, k) for k in ('notify','locked','signal','signaled')]
        executor = [before(take, k) for k in ('resume','scanned','filtered','ready')]
        times = [e[0] for e in (rx, *worker, *executor, take)]
        ordered = times[:4] + times[5:]
        assert ordered == sorted(ordered) and times[3] <= times[4], (path, role, times)
        yield [(y-x)/1000 for x,y in zip(times, times[1:])] + [
            (times[5]-times[3])/1000, (times[7]-times[1])/1000]

with open('split.csv','w') as f:
    writer = csv.writer(f,lineterminator='\n')
    writer.writerow('run admission registry_lock selection signal_call signal_end_to_scan predicate deregister_filter rcl_return dispatch signal_start_to_scan notify_to_filtered'.split())
    for path in sorted(Path('traces').glob('*.ok')):
        hops = [split(path, role) for role in ('filter','filter2','sub')]
        totals = [[sum(stage) for stage in zip(*frame)] for frame in zip(*hops)]
        writer.writerow([path.stem, *[round(median(times),3) for times in zip(*totals[10:])]])
