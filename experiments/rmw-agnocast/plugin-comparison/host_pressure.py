"""Sample host-wide Linux stall counters on the same monotonic clock as cloud stamps."""
import csv
from pathlib import Path
import subprocess
import sys
import time

with Path(sys.argv[1]).open("x") as f:
    table=csv.writer(f)
    table.writerow(["ns","cpu_some_us","io_some_us","memory_some_us","available_kib"])
    with subprocess.Popen(sys.argv[2:]) as child:
        while child.poll() is None:
            totals=[]
            for resource in ("cpu","io","memory"):
                line=Path("/proc/pressure",resource).read_text().splitlines()[0]
                totals.append(int(line.split("total=")[1]))
            mem=next(l for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:"))
            table.writerow([time.monotonic_ns(),*totals,mem.split()[1]])
            time.sleep(.05)
        sys.exit(child.returncode)
