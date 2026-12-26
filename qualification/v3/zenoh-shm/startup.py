"""Repeat the first twelve Image deliveries with extra context on failure."""
import csv
from pathlib import Path
import subprocess
import tempfile
import time

exe='/out/startup/install/v3_payload/bin/ros_image'
with open('/logs/status.csv','w') as report:
    writer = csv.writer(report)
    for i in range(40):
        with tempfile.TemporaryDirectory() as tmp, open(f'/logs/{i}.log','w') as log:
            procs = []
            try:
                for stage in ('1','0'):
                    procs.append(subprocess.Popen([exe,stage,'1','4194304','50','rmw_zenoh_cpp'],
                                                  cwd=tmp,stdout=log,stderr=log))
                start=time.monotonic()
                while any(p.poll() is None for p in procs):
                    if any(p.returncode not in (None,0) for p in procs) or time.monotonic()-start>15:
                        break
                    time.sleep(.02)
                status=[p.poll() for p in procs]
                writer.writerow([i,*status])
                report.flush()
                if status != [0,0]:
                    print(i,status,flush=True)
            finally:
                for p in procs:
                    if p.poll() is None:
                        p.terminate()
                    p.wait(timeout=5)
