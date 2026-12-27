"""Run endpoints under one isolated container. Only TF and the router are auxiliary."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

layout, arm, mode, count, phase = sys.argv[1:]
logs = Path("/logs")
native = arm in ("native", "coupled")
zenoh = arm.startswith("zenoh")
roles = {"separate": ["crop", "sync", "sink", "source"],
         "process": ["process", "sink", "source"], "all": ["all"]}[layout]
base = dict(os.environ, ENABLE_AGNOCAST=str(int(native)), ROS_DISABLE_LOANED_MESSAGES="1",
            OMP_NUM_THREADS="1", PIPELINE_DIR=str(logs), SYNC_LARGE="1", SYNC_BYTE_INPUT="1",
            SYNC_SHORT_WAIT="1", GROUPS_COUNT=count, BENCH_BUFFER="cpu", BENCH_TYPED_INPUT="1")
if native or arm == "p5":
    base.update(LD_PRELOAD="/ws/install/agnocastlib/lib/libagnocast_heaphook.so",
                AGNOCAST_NO_DISCOVERY_AGENT="1", AGNOCAST_BRIDGE_MODE="OFF")
if arm == "p5":
    base.update(RMW_IMPLEMENTATION="rmw_agnocast")
    if mode in ("both", "view", "loan", "fill", "single") or (mode == "ipc" and layout == "process"):
        base["CROP_VIEW"] = "1"
    if mode in ("sync", "both", "view", "loan", "fill", "single"):
        base["SYNC_VIEW_INPUT"] = "1"
    if mode in ("view", "loan", "fill", "single") or (mode == "ipc" and layout == "process"):
        base["SINK_VIEW"] = "1"
    if mode == "fill":
        base.update(SYNC_LOAN_OUTPUT="1", SYNC_FILL_LOAN="1", ROS_DISABLE_LOANED_MESSAGES="0")
    if mode == "loan":
        base.update(SYNC_LOAN_OUTPUT="1", SYNC_SHARED_OUTPUT="1", ROS_DISABLE_LOANED_MESSAGES="0")
if mode == "single":
    base["SINGLE_SYNC"] = "1"
if phase in ("smoke", "trace"):
    base.update(SYNC_AUDIT="1", SYNC_STAGE_TRACE="1", SYNC_OUTPUT_PROFILE="1")
if zenoh:
    base["RMW_IMPLEMENTATION"] = "rmw_zenoh_cpp"
if arm == "zenoh_shm":
    base["ZENOH_CONFIG_OVERRIDE"] = (
        "transport/shared_memory/enabled=true;transport/shared_memory/transport_optimization/pool_size=16777216")

processes = {}
loop = Path("/sys/class/net/lo/statistics/tx_bytes")
before = int(loop.read_text())


def start(role, *args):
    env = base.copy()
    if phase == "hook" and role == "all":
        env.update(LD_PRELOAD="/ws/install/agnocastlib/lib/libagnocast_heaphook.so",
                   AGNOCAST_NO_DISCOVERY_AGENT="1", AGNOCAST_BRIDGE_MODE="OFF")
    if mode == "ipc" and role in ("process", "all"):
        env["USE_IPC"] = "1"
    with (logs/(role+".log")).open("w") as out:
        processes[role] = subprocess.Popen(args, stdout=out, stderr=subprocess.STDOUT, env=env)


def libraries():
    result = {}
    for role in roles:
        p = processes[role]
        lines = Path(f"/proc/{p.pid}/maps").read_text().splitlines()
        result[role] = sorted({line.split()[-1] for line in lines if "/" in line and
            any(x in line for x in ("/librmw_", "/libagnocast", "/librcl.", "/librclcpp.",
                                    "/libuniverse_", "/libcallback_isolated", "/bin/runner"))})
    return result


def sample():
    out = {}
    for role in roles:
        root = Path(f"/proc/{processes[role].pid}")
        values = (root/"stat").read_text().rsplit(")", 1)[1].split()
        out[role] = [int(values[i]) for i in (7, 9, 11, 12, 21)]
    return out


samples = []
libs = None
try:
    if zenoh:
        start("router", "/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd")
        time.sleep(1)
    start("tf", "/opt/ros/lyrical/lib/tf2_ros/static_transform_publisher",
          "--x", "4", "--frame-id", "base_link", "--child-frame-id", "sync_lidar")
    for role in roles:
        start(role, "/trial/lidar_matrix/bin/runner", role)
    deadline = time.monotonic()+int(count)*.1+25
    while True:
        for role, p in processes.items():
            if p.poll() not in (None, 0):
                raise RuntimeError((role, p.returncode))
        if all(processes[r].poll() == 0 for r in roles):
            break
        if time.monotonic() > deadline:
            raise TimeoutError(roles)
        if (logs/"sink-ready").exists() and not (logs/"stamps").exists():
            if libs is None:
                libs = libraries()
            # Only the separate diagnostic pass polls for per-group resource deltas.
            if phase == "trace":
                samples.append((time.time_ns(), sample()))
        time.sleep(.02 if phase == "trace" else .10)
    assert (logs/"verified").exists() and libs
finally:
    for p in processes.values():
        if p.poll() is None:
            p.send_signal(signal.SIGINT)
    for p in processes.values():
        try:
            p.wait(timeout=4)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            raise

ru = resource.getrusage(resource.RUSAGE_CHILDREN)
usage = dict(cpu_s=ru.ru_utime+ru.ru_stime, peak_child_kib=ru.ru_maxrss,
             loopback_bytes=int(loop.read_text())-before, processes=libs, samples=samples,
             hashes={p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
                     for p in set().union(*libs.values())})
(logs/"usage.json").write_text(json.dumps(usage, indent=2))
