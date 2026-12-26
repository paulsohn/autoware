"""Alternate receiver libraries on adjacent launches of the same probe."""
import csv
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

net, mode, series, run = sys.argv[1:]
placement = None
if series in ("fixed", "mirror", "together", "split", "cross"):
    from placement.placement_probe import Placement
    placement = Placement(series, run)
if series == "confirm":
    series = "clean"
rmw = dict(agno="rmw_agnocast", cyclone="rmw_cyclonedds_cpp", zenoh="rmw_zenoh_cpp")[net]
env = dict(os.environ, RMW_IMPLEMENTATION=rmw, ROS_DISABLE_LOANED_MESSAGES="1")
if net == "agno":
    env.update(LD_PRELOAD="/libagnocast_heaphook.so", ROS_DISABLE_LOANED_MESSAGES="0")
    sp.run(["install/rmw_agnocast/lib/rmw_agnocast/check_runtime", "--require-deferred-history"],
           env=env, check=True)
frames = 12 if mode == "smoke" else 60
if frames == 12:
    env["SHORT"] = "1"


def launch(executor, arm, kind):
    tag = f"{executor}-{arm}-{kind}"
    print(tag, flush=True)
    exe = "/ws/install/v3_payload/bin/ros_" + kind
    size = "9" if kind == "imu" else "512"
    receiver = env.copy()
    if executor == "events":
        receiver["EVENTS"] = "1"
    candidates = {}
    if placement:
        candidates = placement.libraries(receiver, arm)
    elif arm == "clean":
        candidates["rclcpp"] = "/candidate"
        if net == "agno":
            candidates["rmw_agnocast"] = "/wake"
    elif arm != "base":
        package = "rclcpp" if series in ("ros","alternate") else "rmw_agnocast"
        candidates[package] = "/candidate"
    for package, root in candidates.items():
        receiver["LD_LIBRARY_PATH"] = f"{root}/{package}/lib:" + receiver["LD_LIBRARY_PATH"]
    with tempfile.TemporaryDirectory() as tmp, open(f"/logs/{tag}.log", "x") as log:
        children = []
        try:
            for stage in (1, 0):
                args = [exe, str(stage), "1", size, "50", rmw]
                options = dict(env=receiver if stage else env, cwd=tmp, stdout=log, stderr=log)
                if placement:
                    children.append(placement.spawn(sp.Popen, stage, args, **options))
                else:
                    children.append(sp.Popen(args, **options))
            end = time.monotonic()+30
            # Check the actual subscriber mappings before accepting any measurements.
            proc = Path(f"/proc/{children[0].pid}/maps")
            while not (Path(tmp)/"ready1").exists():
                if time.monotonic() > end or children[0].poll() is not None:
                    raise RuntimeError(tag)
                time.sleep(0.005)
            libs = {line.split()[-1] for line in proc.read_text().splitlines()
                    if line.endswith(("/librcl.so", "/librclcpp.so", "/librmw_agnocast.so"))}
            print(sorted(libs), flush=True)
            for pkg in ["rcl", "rclcpp"] + (["rmw_agnocast"] if net == "agno" else []):
                folder = candidates.get(pkg, "/ws/install")
                assert f"{folder}/{pkg}/lib/lib{pkg}.so" in libs
            for p in children:
                if p.wait(max(0, end-time.monotonic())):
                    raise RuntimeError(tag)
        finally:
            for p in children:
                if p.poll() is None:
                    p.kill()
                p.wait()

        def read(file):
            rows = [list(map(int, line.split())) for line in (Path(tmp)/file).read_text().splitlines()]
            assert len(rows) == frames, (file, len(rows), tag)
            return rows

        with open(f"/logs/{tag}.csv", "x") as f:
            if placement:
                return placement.record(f, tmp, read)
            w = csv.writer(f)
            if series == "clean":
                assert not any(Path(tmp).glob("*.trace"))
                w.writerow(["start", "publish", "sent", "admitted", "arrived"])
                for tx, rx in zip(read("bench_0"), read("bench_1")):
                    start, pub = tx[1:3]
                    arrived = rx[0]
                    sent, admitted = rx[11:13] if net == "agno" else (0, 0)
                    if net == "agno":
                        assert tx[4] == rx[3] and tx[6] == rx[5]
                        assert pub <= sent <= admitted <= arrived
                    assert start <= pub <= arrived
                    w.writerow([start, pub, sent, admitted, arrived])
                return
            polls = read("poll.trace") if series == "signal" else [[] for _ in range(frames)]
            fields = "start publish sent admitted wake filtered waited search execute enter take taken arrived".split()
            if series == "signal":
                fields.extend(["mode", "signal_only", "polled"])
            w.writerow(fields)
            for poll, tx, rx, cpp, c in zip(polls, *map(read, ("bench_0", "bench_1", "execute.trace", "take.trace"))):
                entered, take, taken = c[2:]
                wake, filtered = c[:2]
                waited, search, execute = cpp
                start, pub = tx[1:3]
                sent, admitted = rx[11:13] if net == "agno" else (0, 0)
                arrived = rx[0]
                if net == "agno":
                    assert tx[4] == rx[3] and tx[6] == rx[5]
                    assert pub <= sent <= admitted <= execute
                if executor == "cie":
                    assert pub <= wake <= filtered <= waited <= search <= execute, (tx, rx, cpp, c)
                    assert admitted <= wake
                else:
                    assert not (wake or waited or search)
                assert start <= pub <= execute <= entered <= take <= taken <= arrived
                w.writerow([start, pub, sent, admitted, wake, filtered, waited, search,
                            execute, entered, take, taken, arrived, *poll])


if placement:
    placement.schedule(launch)
    sys.exit(0)

for executor in (("cie", "events") if int(run) % 2 else ("events", "cie")):
    if series == "signal" and executor == "events":
        continue
    for kind in ("imu", "path"):
        arms = ("base", series)
        if (int(run) + (kind == "imu") + (executor == "events")) % 2:
            arms = arms[::-1]
        for arm in ((series,) if series in ("alternate", "signal") else arms):
            launch(executor, arm, kind)
