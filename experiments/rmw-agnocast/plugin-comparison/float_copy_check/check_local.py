"""Run in the sourced Lyrical fixture overlay. Select and verify each endpoint's RMW."""
import os
from pathlib import Path
import subprocess
import sys
import time

root = Path("/ws/build/float-copy-adoption")
program = root / "experiment/install/float_copy_check/lib/float_copy_check/check_float_copy"
prefixes = {
    "original": Path("/ws/build/gateway-index-lookup/install"),
    "experiment": root / "experiment/install",
    "standalone": root / "standalone/install",
}
env = dict(os.environ, RMW_IMPLEMENTATION="rmw_agnocast", AGNOCAST_NO_DISCOVERY_AGENT="1",
           LD_PRELOAD="/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so")
reader_variant, writer_variant = sys.argv[1:]
children = []

def start(role, variant):
    libs = prefixes[variant] / "rmw_agnocast/lib"
    child = subprocess.Popen([program, role],
                             env=dict(env, LD_LIBRARY_PATH=f"{libs}:{env['LD_LIBRARY_PATH']}"))
    children.append(child)
    limit = time.monotonic() + 3
    while time.monotonic() < limit and child.poll() is None:
        if str(libs / "librmw_agnocast.so") in Path(f"/proc/{child.pid}/maps").read_text():
            return child
        time.sleep(.002)
    raise RuntimeError(f"{role} failed to load {libs}")

try:
    reader = start("read", reader_variant)
    writer = start("write", writer_variant)
    for child in (reader, writer):
        if child.wait(timeout=15) != 0:
            raise RuntimeError(f"{child.args} exited {child.returncode}")
    print(f"verified {writer_variant} writer -> {reader_variant} reader")
finally:
    for child in children:
        if child.poll() is None:
            child.kill()
        child.wait()
