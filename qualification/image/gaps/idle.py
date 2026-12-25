"""Record CPU 4 cumulative idle counters separately from the timed callback."""
import bisect, csv, os, sys, threading, time
from pathlib import Path
from gaps import execute, read

def sample():
    os.sched_setaffinity(0,{10})
    files=[open(f'/sys/devices/system/cpu/cpu4/cpuidle/state{n}/{name}') for n in (2,3) for name in ('usage','time')]
    def value(f):
        f.seek(0)
        return int(f.read())
    while not stop.is_set():
        values=[value(f) for f in files]
        counters.append((time.monotonic_ns(),*values))
        stop.wait(.004)
    for f in files:f.close()

def extract(root):
    stamps=[r[0] for r in counters]
    with (root/'idle.csv').open('w') as out:
        writer=csv.writer(out,lineterminator='\n')
        writer.writerow(['trial','pulse','label','frame','window_ms','C2_exits','C2_us','C3_exits','C3_us'])
        for path in sorted(root.glob('*-*-*/raw1')):
            rx=read(path)
            for i in range(10,len(rx)):
                # Take the first snapshot after each callback entry. Idle time
                # may be credited at state exit and can straddle the window.
                a,b=[counters[bisect.bisect_left(stamps,r[0])] for r in rx[i-1:i+1]]
                writer.writerow([*path.parent.name.split('-'),i,(b[0]-a[0])/1e6,*[y-x for x,y in zip(a[1:],b[1:])]])

root=Path(sys.argv[1])
stop=threading.Event()
counters=[]
t=threading.Thread(target=sample)
t.start()
try:
    execute(root,True)
finally:
    stop.set()
    t.join()
    if root.exists() and counters: extract(root)
