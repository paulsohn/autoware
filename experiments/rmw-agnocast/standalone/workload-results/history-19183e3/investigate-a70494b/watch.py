"""Sample live per-thread ticks without changing the measured launch process tree."""
import time
from pathlib import Path
import os
start = time.monotonic()
print("ticks", os.sysconf("SC_CLK_TCK"), flush=True)
last = {}
while True:
    for path in Path('/proc').glob('[0-9]*/task/*/stat'):
        try:
            line = path.read_text()
            pid = path.parts[2]
            name = line.split('(',1)[1].rsplit(')',1)[0]
            fields = line.rsplit(')',1)[1].split()
            tid = path.parent.name
            ticks = int(fields[11]), int(fields[12])
            if sum(ticks) and last.get(tid) != ticks and tid != str(os.getpid()):
                print(round(time.monotonic()-start,3),pid,tid,name,*ticks,flush=True)
                last[tid] = ticks
        except OSError:
            pass
    time.sleep(.075)
