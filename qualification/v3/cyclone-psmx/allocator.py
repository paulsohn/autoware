"""Check only the publisher's image preparation and page faults. No timing gate."""
import csv
import os
from pathlib import Path
import statistics
import subprocess as sp
import sys
import time

mode,label = sys.argv[1:]
root=Path('/out')/label
root.mkdir()
with (root/'allocator.csv').open('x') as f:
    w=csv.writer(f, lineterminator='\n')
    w.writerow(['mode','order','pool','minor_faults','prepare_us','delivery_us','total_us'])
    for k,setting in enumerate(['default','retain','retain','default']):
        folder = root/str(k)
        folder.mkdir()
        children=[]
        with (folder/'log').open('x') as log:
            try:
                for stage in (1,0):
                    env=dict(os.environ,ROS_DISABLE_LOANED_MESSAGES='1')
                    if not stage and setting=='retain':
                        env.update(MALLOC_MMAP_THRESHOLD_='16777216',MALLOC_TRIM_THRESHOLD_='33554432')
                    p=sp.Popen(['/ws/install/v3_payload/bin/ros_image',str(stage),'1','4194304','50',
                                env['RMW_IMPLEMENTATION']],cwd=folder,env=env,stdout=log,stderr=log)
                    children.append(p)
                end=time.monotonic()+12
                while p.poll() is None:
                    if time.monotonic()>end:
                        raise RuntimeError('timeout')
                    try:
                        stat=Path(f'/proc/{p.pid}/stat').read_text()
                        faults=int(stat.rsplit(')',1)[1].split()[7])
                    except FileNotFoundError:
                        pass
                    time.sleep(.01)
                assert p.returncode==children[0].wait(4)==0
            finally:
                for child in children:
                    if child.poll() is None:
                        child.kill()
                    child.wait()
        tx,rx=([[int(v) for v in r.split()] for r in (folder/f'bench_{j}').read_text().splitlines()] for j in (0,1))
        assert len(tx)==len(rx)==60
        data=[(a[2]-a[1], b[0]-a[2], b[0]-a[1]) for a,b in zip(tx[10:],rx[10:])]
        values=[mode,k,setting,faults,*[statistics.median(col)/1000 for col in zip(*data)]]
        print(values)
        w.writerow(values)
