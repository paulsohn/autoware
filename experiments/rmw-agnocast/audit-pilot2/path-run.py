import csv
import itertools
import os
import statistics
import subprocess
import time
import sys
from pathlib import Path
# Direct invocation must not bypass the strict shell preflight.
fd = os.environ.get("PILOT_DEVICE_FD")
if not fd or not os.path.samestat(os.fstat(int(fd)), os.stat("/dev/agnocast")):
    sys.exit("Run through the pilot audit wrapper")
root=Path("/work")
planned = sys.argv[1:] == ["planned"]
alternative = planned or sys.argv[1:] == ["scoped"]
binary = root / ("scoped/install" if alternative else "path-install") / "payload_matrix/bin/ros_path"

def schedule():
    if alternative:
        yield 0, 50, ("worker", "replace", "private")
        # Williams design balances position and immediate carryover.
        arms = ("old", "staged", "scoped", "planned" if planned else "plain")
        orders = [tuple(arms[(i+j) % 4] for j in (0, 1, 3, 2)) for i in range(4)]
    else:
        orders = itertools.permutations(("old", "staged", "ordinary"))
    for block, order in enumerate(orders, 1):
        for hz in ([50, 10] if block % 2 else [10, 50]):
            yield block, hz, order

out=root/("path-"+str(time.time_ns()))
out.mkdir()
print(out)
with (out/"samples.csv").open("w") as f:
    table=csv.writer(f)
    table.writerow("hz,block,arm,index,fill,publish,delivery,total,same".split(","))
    for block, hz, order in schedule():
        for arm in order:
            run=out/f"{hz}-{block}-{arm}"
            run.mkdir()
            prefix = {"old": "ros", "staged": "candidate", "ordinary": "candidate"}.get(arm, "scoped")
            if planned and block == 0:
                prefix = "planned"
            if arm == "planned":
                prefix = "planned"
            lib = root / prefix / "install/rmw_agnocast/lib"
            env=dict(os.environ,RMW_IMPLEMENTATION="rmw_agnocast",ROS_DISABLE_LOANED_MESSAGES="0",
                     ROS_DOMAIN_ID="89",LD_PRELOAD="/hook/libagnocast_heaphook.so",
                     EXPECT_LIB=str(lib),LD_LIBRARY_PATH=str(lib)+":"+os.environ["LD_LIBRARY_PATH"])
            for key in ("ORDINARY", "SCOPED", "REPLACE", "WORKER"):
                env.pop(key, None)
            if arm in ("scoped", "planned", "worker", "replace"):
                env["SCOPED"] = "1"
            if block == 0:
                env["WORKER"] = "1"
            if arm == "replace":
                env["REPLACE"] = "1"
            if arm=="ordinary":
                env["ORDINARY"]="1"
            children=[]
            with (run/"log").open("w") as log:
                try:
                    for stage in ("1","0"):
                        children.append(subprocess.Popen([binary,stage,"1","64",str(hz),"rmw_agnocast"],env=env,cwd=run,stdout=log,stderr=log))
                    for c in children:
                        assert c.wait(timeout=22)==0,run
                finally:
                    for c in children:
                        if c.poll() is None:
                            c.terminate()
                            c.wait(timeout=4)
            def rows(i):
                return [list(map(int,l.split())) for l in (run/f"bench_{i}").read_text().splitlines()]
            a,b=rows(0),rows(1)
            assert len(a)==len(b)==60
            times=[]
            for i,(x,y) in enumerate(zip(a,b)):
                same=[x[4]==y[3],x[6]==y[5],x[7]==y[7]]
                assert same==[arm in ("old", "worker", "scoped", "planned")]*3,(run,i,same)
                t=[(x[2]-x[1])/1000,(x[8]-x[2])/1000,(y[0]-x[2])/1000,(y[0]-x[1])/1000]
                table.writerow([hz,block,arm,i,*t,int(all(same))])
                if i>=10: times.append(t)
            f.flush()
            print(run.name,*[round(statistics.median(col),2) for col in zip(*times)])
