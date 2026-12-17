from pathlib import Path
import time,sys
p=Path(sys.argv[1])
while not (p/'stop').exists():
    print(time.time(),time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),Path('/proc/meminfo').read_text().splitlines()[2].split()[1],*Path('/proc/stat').read_text().splitlines()[0].split()[1:9],flush=True)
    time.sleep(2)
