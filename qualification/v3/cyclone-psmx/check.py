"""Check one hop with the frozen ROS fixture. Each child has a bounded wait."""
import csv
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import time

mode, label, *selected = sys.argv[1:]
cases = dict(scalar=8, imu=0, path=512, trajectory=512, lane=512, small=65536, image=4194304)
root = Path('/out')/label
root.mkdir()
traffic = Path('/sys/class/net/lo/statistics/tx_bytes')
with (root/'results.csv').open('x') as out:
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['case','mode','pub','sub','validated','raw','serialized','sizes','loopback_bytes'])
    for name in selected or cases:
        folder = root/name
        folder.mkdir()
        exe = '/ws/install/v3_payload/bin/ros_' + ('image' if name=='small' else name)
        children = []
        before = int(traffic.read_text())
        with (folder/'log').open('x') as log:
            try:
                for stage in [1,0]:
                    env = os.environ.copy()
                    if stage:
                        env['LD_PRELOAD']='/out/install/cyclone_trace/lib/libtrace.so'
                    children.append(sp.Popen([exe,str(stage),'1',str(cases[name]),'50',env['RMW_IMPLEMENTATION']],
                                             cwd=folder,env=env,stdout=log,stderr=log))
                start = time.monotonic()
                while any(p.poll() is None for p in children):
                    if any(p.returncode not in (0,None) for p in children) or time.monotonic()-start>6:
                        break
                    time.sleep(.02)
            finally:
                for p in children:
                    if p.poll() is None:
                        p.kill()
                    p.wait()
        text = (folder/'log').read_text(errors='replace')
        rows = re.findall(r'PSMX rt/payload_0 (\w+) (\d+)',text)
        ok = all(p.returncode==0 for p in children) and all(
            len((folder/f'bench_{i}').read_text().splitlines())==12 for i in (0,1))
        result = [name,mode,children[1].returncode,children[0].returncode,12 if ok else 0,
                  sum(state=='raw' for state,_ in rows),sum(state=='serialized' for state,_ in rows),
                  '|'.join(sorted({n for _,n in rows})),int(traffic.read_text())-before]
        print(result)
        writer.writerow(result)
        out.flush()
