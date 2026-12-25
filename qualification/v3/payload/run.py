"""Exercise one pinned payload build. The guest smoke never writes timing samples."""
import argparse
import csv
import hashlib
import os
import resource
from pathlib import Path
import subprocess
import tempfile
import time

parser = argparse.ArgumentParser()
parser.add_argument("stack", choices=["base","baseview","coupled", "native", "rmw", "view", "cyclone", "zenoh"])
parser.add_argument("output", type=Path)
parser.add_argument("--smoke", action="store_true")
args = parser.parse_args()
arm = args.stack
prefix = Path("install").resolve()
split = (prefix/"agnocast_transport").exists()
if split == (arm == "coupled"):
    raise RuntimeError("wrong workspace for selected arm")
if any(os.getenv(k) for k in ("LD_PRELOAD", "SINGLE", "SHORT", "PAYLOAD_VIEW", "RMW_AGNOCAST_GATEWAY_CONFIG")):
    raise RuntimeError("unexpected environment override")
driver = Path("/sys/module/agnocast/srcversion").read_text().strip()
if driver != os.environ["EXPECTED_DRIVER_ID"]:
    raise RuntimeError("unexpected module")
hook = Path(os.environ["AGNOCAST_HOOK"])
if hashlib.sha256(hook.read_bytes()).hexdigest() != os.environ["HOOK_SHA256"]:
    raise RuntimeError("unexpected hook")
view = arm in ("view","baseview")
if view or arm == "base":
    arm = "rmw"
native = arm in ("coupled", "native")
middleware = {"rmw": "rmw_agnocast", "zenoh": "rmw_zenoh_cpp"}.get(arm, "rmw_cyclonedds_cpp")
env = dict(os.environ, RMW_IMPLEMENTATION=middleware, AGNOCAST_BRIDGE_MODE="off",
           AGNOCAST_NO_DISCOVERY_AGENT="1", ROS_DISABLE_LOANED_MESSAGES="0" if arm == "rmw" else "1")
if native or arm == "rmw":
    env["LD_PRELOAD"] = str(hook)
if native:
    env["ENABLE_AGNOCAST"] = "1"
if arm == "rmw":
    subprocess.run([prefix/"rmw_agnocast/lib/rmw_agnocast/check_runtime", "--require-deferred-history"],
                   check=True, env=env)
if view:
    env["PAYLOAD_VIEW"] = "1"
if args.smoke:
    env["SHORT"] = "1"
args.output.mkdir(parents=True)
(args.output/"driver").write_text(driver + "\n")


if arm == "rmw":
    library = prefix/"rmw_agnocast/lib/librmw_agnocast.so"
    (args.output/"library").write_text(hashlib.sha256(library.read_bytes()).hexdigest()+"\n")


def run(kind, size, hz):
    name = f"{kind}-{size}-{hz}"
    binary = ("native_" if native else "ros_") + kind
    exe = prefix/"v3_payload/bin"/binary
    with tempfile.TemporaryDirectory() as tmp, (args.output/(name+".log")).open("w") as log:
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        children = []
        try:
            for stage in (1, 0):
                cmd = [exe, str(stage), "1", str(size), str(hz), middleware]
                children.append(subprocess.Popen(cmd, env=env, cwd=tmp, stdout=log, stderr=log))
            end = time.monotonic() + 30
            for child in children:
                if child.wait(max(0, end-time.monotonic())):
                    raise RuntimeError(f"{arm} {name} failed, see {log.name}")
        finally:
            for child in children:
                if child.poll() is None:
                    child.kill()
                child.wait()
        records = [[list(map(int, line.split())) for line in (Path(tmp)/f"bench_{i}").read_text().splitlines()]
                   for i in (0, 1)]
        if any(len(rows) != (12 if args.smoke else 60) for rows in records):
            raise RuntimeError("incomplete payload run")
        values = []
        for i, (tx, rx) in enumerate(zip(*records)):
            if not tx[1] <= tx[2] < rx[0] or ((native or (view and i > 0)) and tx[6] != rx[5]):
                raise RuntimeError(f"{arm} {name} frame {i} order or storage mismatch")
            values.append((i, tx[2]-tx[1], rx[0]-tx[2], rx[0]-tx[1], int(tx[6] == rx[5])))
        if view:
            print("image view matching addresses", sum(row[-1] for row in values), "of", len(values), flush=True)
        if not args.smoke:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            with (args.output/"cpu.csv").open("a") as cpu:
                csv.writer(cpu).writerow([name, after.ru_utime-before.ru_utime, after.ru_stime-before.ru_stime])
            with (args.output/(name+".csv")).open("x") as out:
                writer = csv.writer(out)
                writer.writerow(["frame", "prep_ns", "delivery_ns", "total_ns", "same_storage"])
                writer.writerows(values)
        print(args.stack, name, len(values), "frames verified", flush=True)


for kind, size in [("scalar", 8), ("imu", 0), ("path", 512), ("image", 4194304)]:
    if (view or os.getenv("COMPARE") == "1") and kind != "image":
        continue
    for rate in ([50] if args.smoke else [10, 50]):
        if os.getenv("SUBSET") == "1" and (kind == "scalar" or (rate == 50 and (view or kind != "image"))):
            continue
        run(kind, size, rate)
