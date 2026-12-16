"""Observe source I/O and CPU time once per completed publication group."""
from pathlib import Path
import csv
import sys
import time

out = Path(sys.argv[1])
proc = Path('/proc') / sys.argv[2]
cg = Path('/sys/fs/cgroup')

def counters(name):
    return dict(line.split()[:2] for line in name.read_text().replace(':','').splitlines())

def pressure(name):
    return (cg / (name + '.pressure')).read_text().splitlines()[0].split('total=')[1]

def sample():
    cpu, queued, _ = (proc / 'schedstat').read_text().split()
    io = counters(proc / 'io')
    mem = counters(cg / 'memory.stat')
    return [time.time_ns(), cpu, queued, io['read_bytes'], io['rchar'],
            mem['pgscan'], mem['pgmajfault'], pressure('memory'), pressure('io'),
            (cg / 'memory.current').read_text().strip()]

while not (out / 'edge-sent.csv').exists():
    time.sleep(.05)
with (out / 'edge-sent.csv').open() as src, (out / 'source-observed.csv').open('w') as dest:
    writer = csv.writer(dest)
    writer.writerow('stamp now cpu queued read_bytes rchar scan major memory_us io_us current'.split())
    writer.writerow([0, *sample()])
    for i in range(285):
        while not (line := src.readline()):
            time.sleep(.003)
        writer.writerow([line.split(',')[0], *sample()])
# The harness expects its background observers to stay alive through teardown.
time.sleep(15)
