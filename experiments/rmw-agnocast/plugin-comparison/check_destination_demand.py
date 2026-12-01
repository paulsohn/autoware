"""Check that one export remains alive through two disjoint network readers."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

arm, label = sys.argv[1:]
build = Path("/ws/build/plugin-comparison")
out = build/"results"/f"{label}-{arm}-demand"
out.mkdir(exist_ok=False)
gw = (build/"cpp-destination/topic_gateway" if arm=="cpp" else
      Path("/ws/build/gateway-index-lookup/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway"))
hook = "/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so"
env = dict(os.environ, RMW_IMPLEMENTATION="rmw_cyclonedds_cpp")
env.pop("LD_PRELOAD", None)
children = []
def spawn(name, command, environment):
    with (out/name).open("w") as log:
        p = subprocess.Popen(command, env=environment, stdout=log, stderr=subprocess.STDOUT)
    children.append(p)
    return p
def wait_log(text, count=1):
    for _ in range(160):
        if bridge.poll() is not None:
            raise RuntimeError("gateway exited")
        if (out/"bridge").read_text().count(text) >= count:
            return
        time.sleep(.05)
    raise RuntimeError(f"missing {text} occurrence {count}")
try:
    bridge = spawn("bridge", [gw, "export", "sensor_msgs/msg/LaserScan", "/scan_compare",
                   "/scan_compare", "--network-rmw",env["RMW_IMPLEMENTATION"], "--heaphook",hook,
                   "--input-reliability","reliable","--output-reliability","reliable"],env)
    wait_log("destination demand=0")
    assert "source armed" not in (out/"bridge").read_text()
    for i, size in enumerate(("1080", "65536"), start=1):
        reader = spawn(f"reader{i}", [build/"probe","reader","export",size,"ros"],env)
        wait_log("source armed",i)
        writer = spawn(f"writer{i}", [build/"probe","writer","export",size,"ros"],
                       dict(env, LD_PRELOAD=hook, RMW_IMPLEMENTATION="rmw_agnocast",
                            AGNOCAST_NO_DISCOVERY_AGENT="1", AGNOCAST_BRIDGE_MODE="OFF",
                            LD_LIBRARY_PATH=os.environ["BENCH_SCAN_WRITER_LIB"]+":"+env["LD_LIBRARY_PATH"]))
        assert writer.wait(timeout=12)==0 and reader.wait(timeout=8)==0
        rows=(out/f"reader{i}").read_text().splitlines()
        assert [int(l.split()[1]) for l in rows if l.startswith("sample ")] == list(range(72))
        wait_log(f"source idle topic=/scan_compare taken={72*i}")
finally:
    for child in reversed(children):
        if child.poll() is None:
            child.send_signal(signal.SIGINT)
        try: child.wait(timeout=6)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
log=(out/"bridge").read_text()
assert bridge.returncode == 0 and "export overwritten=0" in log
assert ("cpp destination samples=144" if arm=="cpp" else "stats role=destination samples=144") in log
print(arm,"two verified reader cycles and clean gateway exit")
