"""Check one client executable across three RMWs, then compare against the direct helper."""
import csv
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

# Direct invocation must not bypass the strict shell preflight.
fd = os.environ.get("PILOT_DEVICE_FD")
if not fd or not os.path.samestat(os.fstat(int(fd)), os.stat("/dev/agnocast")):
    sys.exit("Run through the pilot audit wrapper")
root = Path("/work")
out = root / f"fill-{time.time_ns()}"
out.mkdir()
print(out)
hook = "/hook/libagnocast_heaphook.so"
agnocast = "rmw_agnocast"

def run(arm, block=0, hz=50, rmw=agnocast):
    path = out / f"{hz}-{block}-{arm}"
    path.mkdir()
    binary = root / ("scoped" if arm == "direct" else "portable") / "install/payload_matrix/bin/ros_path"
    env = dict(os.environ, RMW_IMPLEMENTATION=rmw, ROS_DOMAIN_ID="89",
               ROS_DISABLE_LOANED_MESSAGES="1" if arm == "disabled" else "0")
    if rmw == agnocast:
        prefix = {"old": "ros", "staged": "candidate", "missing": "planned", "direct": "planned"}.get(arm, "portable")
        lib = root / prefix / "install/rmw_agnocast/lib"
        env.update(EXPECT_LIB=str(lib), LD_PRELOAD=hook, LD_LIBRARY_PATH=str(lib)+":"+env["LD_LIBRARY_PATH"])
    if arm == "direct":
        env["SCOPED"] = "1"
    if not block:
        env["WORKER"] = "1"
    if arm == "replace":
        env["REPLACE"] = "1"
    if arm == "plain":
        env["PLAIN"] = "1"
    children = []
    with (path/"log").open("w") as log:
        try:
            if rmw == "rmw_zenoh_cpp":
                children.append(subprocess.Popen(["/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd"],
                                cwd=path, env=env, stdout=log, stderr=log))
                time.sleep(1)
                assert children[0].poll() is None
            for stage in ("1", "0"):
                children.append(subprocess.Popen([binary, stage, "1", "64", str(hz), rmw],
                                cwd=path, env=env, stdout=log, stderr=log))
            for proc in reversed(children[-2:]):
                if proc.wait(timeout=23):
                    raise RuntimeError(path)
        finally:
            for proc in children:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
    def rows(stage):
        return [list(map(int, line.split())) for line in (path / f"bench_{stage}").read_text().splitlines()]
    writer, reader = rows(0), rows(1)
    assert len(writer) == len(reader) == 60
    times = []
    for i, (x, y) in enumerate(zip(writer, reader)):
        same = [x[4] == y[3], x[6] == y[5], x[7] == y[7]]
        if rmw == agnocast:
            assert same == [arm in ("portable", "direct", "old", "worker")] * 3, (path, i, same)
        t = [(x[2]-x[1])/1000, (x[8]-x[2])/1000, (y[0]-x[2])/1000, (y[0]-x[1])/1000]
        table.writerow([hz, block, arm, i, *t, int(all(same))])
        if i >= 10:
            times.append(t)
    stream.flush()
    print(path.name, *[round(statistics.median(col), 2) for col in zip(*times)])

with (out/"samples.csv").open("w") as stream:
    table = csv.writer(stream)
    table.writerow("hz,block,arm,index,fill,publish,delivery,total,same".split(","))
    for arm in ("worker", "replace", "plain", "missing", "disabled"):
        run(arm)
    run("cyclone", rmw="rmw_cyclonedds_cpp")
    run("zenoh", rmw="rmw_zenoh_cpp")
    if "--time" in sys.argv:
        arms = ("old", "staged", "direct", "portable")
        for i in range(4):
            for hz in ([50, 10] if i % 2 == 0 else [10, 50]):
                for j in (0, 1, 3, 2):
                    run(arms[(i + j) % 4], i+1, hz)
