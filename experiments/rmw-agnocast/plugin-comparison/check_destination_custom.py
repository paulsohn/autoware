"""Bridge the previously built float_copy_check interface to a stock network reader."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

network, arm, label = sys.argv[1:]
build = Path("/ws/build/plugin-comparison")
out = build/"results"/f"{label}-{network}-{arm}"
out.mkdir(exist_ok=False)
hook = "/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so"
gateway = (build/"cpp-destination/topic_gateway" if arm=="cpp" else
           Path("/ws/build/gateway-index-lookup/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway"))
probe = "/ws/build/float-copy-adoption/experiment/install/float_copy_check/lib/float_copy_check/check_float_copy"
if arm == "installed":
    gateway = Path(os.environ["BENCH_INSTALLED_GATEWAY"])
env = dict(os.environ, RMW_IMPLEMENTATION=network)
env.pop("LD_PRELOAD",None)
children = []
def start(role, args, env):
    with (out/role).open("w") as log:
        child = subprocess.Popen(args, env=env, stdout=log, stderr=subprocess.STDOUT)
    children.append(child)
    return child

try:
    if network == "rmw_zenoh_cpp":
        start("router", ["/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd"], env)
        time.sleep(1)
    bridge = start("bridge", [gateway, "export", "float_copy_check/msg/FloatArrays", "/float_copy",
                   "/float_copy", "--network-rmw",network, "--heaphook",hook,"--input-reliability",
                   "reliable","--output-reliability","reliable"],env)
    reader = start("reader", [probe,"read"],env)
    for _ in range(160):
        if "source armed" in (out/"bridge").read_text(): break
        if bridge.poll() is not None: raise RuntimeError("gateway exited")
        time.sleep(.05)
    else: raise RuntimeError("source did not arm")
    if arm == "installed":
        children_file = Path(f"/proc/{bridge.pid}/task/{bridge.pid}/children")
        workers = [Path(f"/proc/{pid}/exe").resolve().name for pid in children_file.read_text().split()]
        assert "export_destination" in workers, workers
    writer = start("writer", [probe,"write"],dict(env,RMW_IMPLEMENTATION="rmw_agnocast",
                   LD_PRELOAD=hook, AGNOCAST_NO_DISCOVERY_AGENT="1", AGNOCAST_BRIDGE_MODE="OFF"))
    assert writer.wait(timeout=15)==0 and reader.wait(timeout=12)==0
finally:
    for child in reversed(children):
        if child.poll() is None:
            child.send_signal(signal.SIGINT)
        try: child.wait(timeout=6)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
log = (out/"bridge").read_text()
assert "Verified all six local takes" in (out/"reader").read_text()
assert ("cpp destination samples=6" if arm=="cpp" else "stats role=destination samples=6") in log
assert "export overwritten=0" in log and bridge.returncode == 0
print(network,arm,"six custom messages verified")
