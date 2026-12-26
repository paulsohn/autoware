"""Run adjacent Path launches on the same CPU roles under one frequency policy."""
import csv
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

phase, round_id = sys.argv[1], int(sys.argv[2])
frames = 12 if phase == "smoke" else 60
limits = (3200000, 3200000) if phase == "limited" else (1492514, 5386028)
sysfs = Path("/sys/devices/system/cpu")
env = dict(os.environ, LD_PRELOAD="/libagnocast_heaphook.so",
           ROS_DISABLE_LOANED_MESSAGES="0", RMW_IMPLEMENTATION="rmw_agnocast")
if frames == 12:
    env["SHORT"] = "1"
sp.run(["install/rmw_agnocast/lib/rmw_agnocast/check_runtime", "--require-deferred-history"],
       env=env, check=True)
os.sched_setaffinity(0, {2})


def snapshot():
    info = {}
    for cpu in (4, 5, 6, 20, 21, 22):
        root = sysfs/f"cpu{cpu}"
        policy = root/"cpufreq"
        bounds = tuple(int((policy/f"scaling_{k}_freq").read_text()) for k in ("min", "max"))
        assert bounds == limits, (cpu, bounds, limits)
        if cpu > 6:
            continue
        idle = {key.name: {k: int((key/k).read_text()) for k in ("usage", "time")}
                for key in (root/"cpuidle").glob("state*")}
        assert (root/"cpuidle/state3/name").read_text().strip() == "C3"
        info[cpu] = dict(idle=idle, khz=int((policy/"cpuinfo_avg_freq").read_text()),
                         clock=time.monotonic_ns())
    return info


def launch(kind, arm):
    name = f"{kind}-{arm}"
    print(name, flush=True)
    source = env.copy()
    if kind == "gaps":
        source["VARY"] = "1"
        if round_id % 2:
            source["INVERT"] = "1"
    receiver = env.copy()
    root = "/ws/install" if arm == "base" else "/adopted"
    trace = kind == "split"
    if trace:
        receiver["WORKER_CPU"] = "6"
        root = "/trace-" + arm
    if kind == "events":
        receiver["EVENTS"] = "1"
    receiver["LD_LIBRARY_PATH"] = f"{root}/rmw_agnocast/lib:" + env["LD_LIBRARY_PATH"]
    path = Path("/logs")
    with tempfile.TemporaryDirectory() as tmp, (path/f"{name}.log").open("x") as log:
        args = ["/ws/install/v3_payload/bin/ros_path", "", "1", "512", "50", "rmw_agnocast"]
        children = []
        try:
            for stage, cpu, config in ((1, 5, receiver), (0, 4, source)):
                args[1] = str(stage)
                os.sched_setaffinity(0, {cpu})
                children.append(sp.Popen(args.copy(), env=config, cwd=tmp, stdout=log, stderr=log))
                os.sched_setaffinity(0, {2})
            end = time.monotonic()+18
            while not (Path(tmp)/"ready1").exists():
                if time.monotonic() >= end or children[0].poll() is not None:
                    raise RuntimeError(name)
                time.sleep(.005)
            for p, prefix in zip(children, (root, "/ws/install")):
                libs = Path(f"/proc/{p.pid}/maps").read_text()
                assert f"{prefix}/rmw_agnocast/lib/librmw_agnocast.so" in libs
                assert "/ws/install/rclcpp/lib/librclcpp.so" in libs
                assert "/ws/install/rcl/lib/librcl.so" in libs
                assert "/ws/install/agnocast_transport/lib/libagnocast.so" in libs
            before = snapshot()
            for p in children:
                if p.wait(timeout=max(0, end-time.monotonic())):
                    raise RuntimeError(name)
            after = snapshot()
        finally:
            for p in children:
                if p.poll() is None:
                    p.kill()
                p.wait()

        def read(filename):
            values = [list(map(int, line.split())) for line in (Path(tmp)/filename).read_text().splitlines()]
            assert len(values) == frames
            return values

        (path/f"{name}.json").write_text(json.dumps([before, after]))
        owners = read("placement.trace") if trace else [None]*frames
        with (path/f"{name}.csv").open("x") as f:
            w = csv.writer(f)
            w.writerow("gap start publish sent admitted arrived done tx_a tx_m rx_a rx_m owner poll resume".split())
            for i, (tx, rx, row) in enumerate(zip(read("bench_0"), read("bench_1"), owners)):
                assert tx[8] == 4 and rx[8] == 5
                assert tx[4] == rx[3] and tx[6] == rx[5]
                start, pub, sent, admitted, arrived = tx[1], tx[2], rx[11], rx[12], rx[0]
                assert start <= pub <= sent <= admitted <= arrived and tx[10] >= sent
                gap = (5 if ((i % 4 in (1, 2)) != bool(round_id % 2)) else 35) if kind == "gaps" else 20
                assert tx[14] == gap
                owner, poll, resume = "unknown", 0, 0
                if row:
                    worker, cpu, tid, winner, poll, entered, resume, take = row
                    assert cpu == 6 and tid in (rx[7], worker) and worker != rx[7]
                    owner = "worker" if worker == tid else "executor"
                    assert winner == (6 if worker == tid else 5)
                    assert sent <= poll <= entered <= admitted <= resume <= take <= arrived
                w.writerow([gap, start, pub, sent, admitted, arrived, tx[10],
                            *tx[15:17], *rx[15:17], owner, poll, resume])


kinds = ["cie", "split", "gaps", "events"]
offset = (round_id-1) % 4
for k in kinds[offset:] + kinds[:offset]:
    order = ("base", "wake") if (round_id + kinds.index(k)) % 2 else ("wake", "base")
    for arm in order:
        launch(k, arm)
