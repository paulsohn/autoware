"""Run one isolated route in the sourced Lyrical benchmark container."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

arm, direction, size, trial = sys.argv[1:]
build = Path("/ws/build/plugin-comparison")
out = build / "results" / f"{trial}-{arm}-{direction}-{size}"
out.mkdir(parents=True, exist_ok=False)
hook = "/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so"
network = os.environ.get("BENCH_SCAN_NETWORK", "rmw_cyclonedds_cpp")
gateway = arm == "gateway"
children = []

def start(role, args, local=False):
    env = dict(os.environ, RMW_IMPLEMENTATION=network, AGNOCAST_NO_DISCOVERY_AGENT="1",
               AGNOCAST_BRIDGE_MODE="OFF", AGNOCAST_BRIDGE_PLUGINS_PATH=str(build) if arm=="plugin" else "/tmp")
    env.pop("LD_PRELOAD", None)
    if local:
        env["LD_PRELOAD"] = hook
        if gateway:
            env["RMW_IMPLEMENTATION"] = "rmw_agnocast"
    if role == "writer" and os.environ.get("BENCH_SCAN_WRITER_LIB"):
        env["LD_LIBRARY_PATH"] = os.environ["BENCH_SCAN_WRITER_LIB"] + ":" + env["LD_LIBRARY_PATH"]
    with (out / role).open("w") as log:
        process = subprocess.Popen(args, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    children.append(process)
    return process

def endpoint(role, local):
    return start(role, [build/"probe", role, direction, size, "native" if local and not gateway else "ros"], local)

try:
    if network == "rmw_zenoh_cpp":
        router = start("router", ["/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd"])
        time.sleep(1)
        assert router.poll() is None
    if gateway:
        args = [os.environ.get("BENCH_SCAN_GATEWAY", "/ws/build/gateway-index-lookup/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway"),
                direction,"sensor_msgs/msg/LaserScan","/scan_compare","/scan_compare","--network-rmw",network,
                "--heaphook",hook,"--input-reliability","reliable","--output-reliability","reliable"]
    else:
        args = [build/"probe","bridge",direction,size,"native"]
    bridge = start("bridge", args, not gateway)
    reader = endpoint("reader", direction=="import")
    time.sleep(2)
    if not gateway:
        loaded = "libagnocast_bridge_plugins.so" in Path(f"/proc/{bridge.pid}/maps").read_text()
        assert loaded == (arm=="plugin"), (arm,loaded)
    writer = endpoint("writer",direction=="export")
    if os.environ.get("BENCH_SCAN_WRITER_LIB"):
        expected = str(Path(os.environ["BENCH_SCAN_WRITER_LIB"]) / "librmw_agnocast.so")
        for _ in range(100):
            if expected in Path(f"/proc/{writer.pid}/maps").read_text():
                break
            time.sleep(.01)
        else:
            raise RuntimeError(f"Writer did not load {expected}")
    assert writer.wait(timeout=12)==0
    for _ in range(40):
        rows = [s for s in (out/"reader").read_text().splitlines() if s.startswith("sample ")]
        if len(rows)==72: break
        time.sleep(.1)
    assert [int(s.split()[1]) for s in rows] == list(range(72)), len(rows)
    assert bridge.poll() is None
    values=sorted(int(s.split()[2]) for s in rows[12:])
    print(out.name, (values[29]+values[30])/2000, values[56]/1000, flush=True)
finally:
    for p in reversed(children):
        if p.poll() is None: os.killpg(p.pid,signal.SIGINT)
    for p in children:
        try: p.wait(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGKILL)
            p.wait()
