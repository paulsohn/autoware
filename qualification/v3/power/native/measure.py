"""One pinned Path pair. Both processes use the same stack."""
import csv
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

phase, number, name = sys.argv[1:]
arm = name.removesuffix("-trace")
traced = arm != name
if traced:
    from timeline import fields, read_traces, timeline
native = arm in ("coupled", "client")
env = dict(os.environ, LD_PRELOAD="/libagnocast_heaphook.so", VARY="1",
           AGNOCAST_NO_DISCOVERY_AGENT="1", AGNOCAST_BRIDGE_MODE="off",
           ROS_DISABLE_LOANED_MESSAGES="1" if native else "0")
invert = ((int(number)-1)//(6 if os.getenv("TRANSPORT_SERIES") else 4)) % 2
if invert:
    env["INVERT"] = "1"
frames = 12 if phase == "smoke" else 60
if frames == 12:
    env["SHORT"] = "1"
if native:
    env["ENABLE_AGNOCAST"] = "1"
else:
    env["RMW_IMPLEMENTATION"] = "rmw_agnocast"
    env["LD_LIBRARY_PATH"] = "/adopted/rmw_agnocast/lib:" + env["LD_LIBRARY_PATH"]
    if arm == "events":
        env["EVENTS"] = "1"
    sp.run(["install/rmw_agnocast/lib/rmw_agnocast/check_runtime", "--require-deferred-history"],
           env=env, check=True)

os.sched_setaffinity(0, {2})
exe = "/ws/install/v3_payload/bin/" + ("native_path" if native else "ros_path")
with tempfile.TemporaryDirectory() as tmp:
    children = []
    try:
        for stage, cpu in ((1, 5), (0, 4)):
            os.sched_setaffinity(0, {cpu})
            args = [exe, str(stage), "1", "512", "50", env["RMW_IMPLEMENTATION"]]
            children.append(sp.Popen(args, env=env, cwd=tmp))
            os.sched_setaffinity(0, {2})
        end = time.monotonic()+18
        while not (Path(tmp)/"ready1").exists():
            if time.monotonic() >= end or children[0].poll() is not None:
                raise RuntimeError(arm)
            time.sleep(.005)
        for p in children:
            libs = Path(f"/proc/{p.pid}/maps").read_text()
            expected = ["/libagnocast_heaphook.so"]
            if arm == "coupled":
                expected.append("/ws/install/agnocastlib/lib/libagnocast.so")
            else:
                expected.append("/ws/install/agnocast_transport/lib/libagnocast.so")
            if arm == "client":
                expected.append("/ws/install/agnocastlib/lib/libagnocast_client.so")
            if native:
                assert "librmw_agnocast.so" not in libs
                if arm == "client" or Path("/ws/install/rclcpp").is_dir():
                    expected.extend(["/ws/install/rclcpp/lib/librclcpp.so", "/ws/install/rcl/lib/librcl.so"])
            else:
                expected.extend(["/adopted/rmw_agnocast/lib/librmw_agnocast.so",
                                 "/ws/install/rclcpp/lib/librclcpp.so", "/ws/install/rcl/lib/librcl.so"])
            for lib in expected:
                assert lib in libs, lib
        for p in children:
            if p.wait(timeout=max(0, end-time.monotonic())):
                raise RuntimeError(arm)
    finally:
        for p in children:
            if p.poll() is None:
                p.kill()
            p.wait()

    def read(stage):
        lines = (Path(tmp)/f"bench_{stage}").read_text().splitlines()
        assert len(lines) == frames
        return [list(map(int, line.split())) for line in lines]

    traces = read_traces(tmp, frames, arm, os.getenv("TRANSPORT_SERIES")) if traced else None
    with open(f"/logs/{name}.csv", "x") as f:
        writer = csv.writer(f)
        writer.writerow("gap start publish done arrived sent admitted tx_a tx_m rx_a rx_m".split() + (fields if traced else []))
        for i, (tx, rx) in enumerate(zip(read(0), read(1))):
            assert tx[8] == 4 and rx[8] == 5
            assert tx[4] == rx[3] != 0 and tx[6] == rx[5] != 0
            assert tx[1] <= tx[9] <= tx[2] <= tx[10] and tx[2] <= rx[0]
            if not native:
                assert tx[2] <= rx[11] <= rx[12] <= rx[0]
            gap = 5 if ((i % 4 in (1, 2)) != bool(invert)) else 35
            assert tx[14] == gap
            extra = timeline(traces[i], tx, rx, arm) if traced else []
            writer.writerow([gap, tx[1], tx[2], tx[10], rx[0], *rx[11:13], *tx[15:17], *rx[15:17], *extra])
