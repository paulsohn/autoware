"""Separate application preparation, publish, transport and callback dispatch."""
import csv
import os
import resource
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

arm, mode = sys.argv[1:]
native = arm in ("native", "previous")
external = arm in ("cyclone", "zenoh")
env = dict(os.environ, LD_PRELOAD="/libagnocast_heaphook.so",
           RMW_IMPLEMENTATION="rmw_cyclonedds_cpp" if native else "rmw_agnocast",
           AGNOCAST_NO_DISCOVERY_AGENT="1", AGNOCAST_BRIDGE_MODE="off",
           ROS_DISABLE_LOANED_MESSAGES="1" if native else "0")
if native:
    env["ENABLE_AGNOCAST"] = "1"
elif external:
    del env["LD_PRELOAD"]
    env["RMW_IMPLEMENTATION"] = "rmw_zenoh_cpp" if arm == "zenoh" else "rmw_cyclonedds_cpp"
    env["ROS_DISABLE_LOANED_MESSAGES"] = "1"
else:
    sp.run(["install/rmw_agnocast/lib/rmw_agnocast/check_runtime", "--require-deferred-history"],
           env=env, check=True)
if mode=="smoke":
    env["AUDIT"]="1"
frames = 12 if mode == "smoke" else 60
if frames == 12:
    env["SHORT"] = "1"


def run(kind, size, hz, extra=""):
    name = f"{kind}{extra}-{size}-{hz}"
    planning = kind in ("path", "lane", "trajectory")
    child_env = env.copy()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    if extra == "Fault":
        child_env["ADVERSARIAL"]="1"
    if extra == "View":
        child_env["PAYLOAD_VIEW"] = "1"
    if extra == "Short":
        child_env["SHORT_LABELS"] = "1"
    exe = "/ws/install/v3_payload/bin/" + ("native_" if native else "ros_") + kind
    with tempfile.TemporaryDirectory() as tmp, open("/logs/"+name+".log", "x") as log:
        children = []
        try:
            for stage in (1, 0):
                args = [exe, str(stage), "1", str(size), str(hz), env["RMW_IMPLEMENTATION"]]
                children.append(sp.Popen(args, env=child_env, cwd=tmp, stdout=log, stderr=log))
            deadline = time.monotonic()+30
            for p in children:
                if p.wait(max(0, deadline-time.monotonic())):
                    raise RuntimeError(name)
        finally:
            for p in children:
                if p.poll() is None:
                    p.kill()
                p.wait()
        data = [[list(map(int, line.split())) for line in (Path(tmp)/f"bench_{j}").read_text().splitlines()]
                for j in (0, 1)]
        if any(len(rows) != frames for rows in data):
            raise ValueError(name)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        with open("/logs/cpu.csv", "a") as f:
            csv.writer(f).writerow([name, after.ru_utime-before.ru_utime, after.ru_stime-before.ru_stime])
        if mode=="smoke" and planning:
            addresses = [[list(map(int,line.split())) for line in (Path(tmp)/f"bench_{j}.ids").read_text().splitlines()] for j in (0,1)]
            assert all(len(rows)==frames for rows in addresses)
            with open(f"/logs/{name}.identity","x") as evidence:
                for i,(src,dst) in enumerate(zip(*addresses)):
                    assert len(src)==len(dst) and len(src)>=3
                    expected = native or arm=="route"
                    if extra=="Fault": expected = arm=="route" and i%8 in (0,5,7)
                    shared = sum(a==b for a,b in zip(src,dst))
                    print(i,int(src[0]==dst[0]),shared,len(src),int(expected),file=evidence,flush=True)
                    assert (src[0]==dst[0])==expected, (arm,name,i,src[:4],dst[:4])
                    if expected: assert src==dst
                    elif extra!="Fault" or i%8 not in (3,6): assert shared==0,(arm,name,i,shared)
        with open(f"/logs/{name}.csv", "x") as f:
            writer = csv.writer(f)
            writer.writerow(["prepare","publish","admission","dispatch","delivery","total","same"])
            for i,(tx,rx) in enumerate(zip(*data)):
                start, pub = tx[1:3]
                sent, admitted = (pub,pub) if native or external or not planning else rx[9:11]
                end = rx[0]
                same = int(tx[6] == rx[5])
                if not start <= pub <= sent <= admitted <= end or ((native or (extra=="View" and i)) and not same):
                    raise ValueError((name,i,tx,rx))
                if planning and extra != "Fault" and not external and same != (native or arm == "route"):
                    raise ValueError((arm, name, i, "storage mismatch"))
                writer.writerow([pub-start,sent-pub,admitted-sent,end-admitted,end-pub,end-start,same])
        print(name, frames, "verified", flush=True)



if mode=="smoke" and arm in ("base", "route"):
    run("path",64,50,"Fault")
run("path",512,50)
run("path",512,10)
run("path",512,50,"Short")
for kind in ("trajectory","lane"):
    for size in (128,512):
        run(kind,size,50)
run("scalar", 8, 50)
run("imu", 0, 50)
run("image", 4194304, 50)
if arm in ("base", "route"):
    run("image", 4194304, 50, "View")
