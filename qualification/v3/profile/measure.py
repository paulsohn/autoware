"""Separate application preparation, publish, transport and callback dispatch."""
import csv
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

arm, mode = sys.argv[1:]
native = arm == "native"
env = dict(os.environ, LD_PRELOAD="/libagnocast_heaphook.so",
           RMW_IMPLEMENTATION="rmw_cyclonedds_cpp" if native else "rmw_agnocast",
           AGNOCAST_NO_DISCOVERY_AGENT="1", AGNOCAST_BRIDGE_MODE="off",
           ROS_DISABLE_LOANED_MESSAGES="1" if native else "0")
if native:
    env["ENABLE_AGNOCAST"] = "1"
else:
    sp.run(["install/rmw_agnocast/lib/rmw_agnocast/check_runtime", "--require-deferred-history"],
           env=env, check=True)
if arm == "direct":
    env["AGNOCAST_RMW_POLL_TOPIC"] = "/payload_0"
frames = 12 if mode == "smoke" else 60
if frames == 12:
    env["SHORT"] = "1"


def run(kind, size, hz, extra=""):
    name = f"{kind}{extra}-{size}-{hz}"
    child_env = env.copy()
    if extra == "View":
        child_env["PAYLOAD_VIEW"] = "1"
    if extra == "Empty":
        child_env["EMPTY_LABELS"] = "1"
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
        with open(f"/logs/{name}.csv", "x") as f:
            writer = csv.writer(f)
            writer.writerow(["prepare","publish","admission","dispatch","delivery","total","same"])
            for i,(tx,rx) in enumerate(zip(*data)):
                start, pub = tx[1:3]
                sent, admitted = (pub,pub) if native else rx[9:11]
                end = rx[0]
                same = int(tx[6] == rx[5])
                if not start <= pub <= sent <= admitted <= end or ((native or (extra=="View" and i)) and not same):
                    raise ValueError((name,i,tx,rx))
                writer.writerow([pub-start,sent-pub,admitted-sent,end-admitted,end-pub,end-start,same])
        print(name, frames, "verified", flush=True)


if arm in ("native","base","direct","early"):
    run("imu",0,10)
    run("path",512,10)
    run("path",512,10,"Empty")
if arm in ("native","base","packed","cached-layout"):
    for hz in (10,50):
        run("image",4194304,hz)
if not native:
    for hz in (10,50):
        run("image",4194304,hz,"View")
