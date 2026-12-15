from time import perf_counter_ns,sleep
from pathlib import Path
from statistics import median
import os,subprocess
os.sched_setaffinity(0,{4})
path=Path('/sys/devices/system/cpu/cpu4/cpufreq/scaling_cur_freq')
for u in (0,1024,0,1024):
    subprocess.run(['uclampset','-m',str(u),'-p',str(os.getpid())],check=True,stdout=subprocess.DEVNULL)
    samples=[]
    times=[]
    for _ in range(32):
        sleep(.085)
        start=perf_counter_ns()
        sum(range(1000000))
        times.append((perf_counter_ns()-start)/1e6)
        samples.append(int(path.read_text()))
    print(u,min(samples),median(samples),max(samples),sum(v>4000000 for v in samples),round(median(times),3),flush=True)
