import time,sys,subprocess
from pathlib import Path
base=Path(sys.argv[1])
def fields(path):
    return {k.rstrip(':'):int(v) for k,v,*_ in (x.split() for x in Path(path).read_text().splitlines())}
def suspended():
    return time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic()
initial=suspended()
def sample():
    ram=fields('/proc/meminfo')['MemAvailable']//1024
    vm=fields('/proc/vmstat')
    on='Monitor is On' in subprocess.check_output(['xset','q'],text=True,timeout=4)
    ac=Path('/sys/class/power_supply/ACAD/online').read_text().strip()=='1'
    driver=Path('/sys/module/agnocast/srcversion').read_text().strip()
    print(int(time.time()),ram,vm['pswpin'],vm['pswpout'],on,ac,driver,flush=True)
    if not on or not ac or driver!='A4F95CFDB5923B6F25E2BA4' or suspended()-initial>0.25 or ram<4096:
        raise SystemExit('Invalid run. Check display, AC, driver, suspend and free memory.')
sample()
(base/'watch-ready').touch()
while True:
    time.sleep(3)
    sample()
