"""Check independent runtime evidence and export compact diagnostics after report.py."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import re
from statistics import median

from matrix import plan, require, sha256, validate

out = Path("report")


def read(name):
    with (out / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def write(name, data):
    with (out / (name + ".csv")).open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


for k, layout, arm, mode in plan("smoke"):
    path = Path("smoke") / f"{k}-{layout}" / f"{arm}-{mode}"
    validate(path, layout, arm, mode, 12)

# Exclude the all-local Zenoh session from interprocess SHM estimates.
usage = read("resources")
traffic = {(r["test"], r["layout"], r["round"], r["arm"], r["mode"]):
           int(r["loopback_bytes"]) for r in usage}
for (test, layout, k, arm, mode), count in traffic.items():
    if arm == "zenoh_shm" and layout != "all":
        ordinary = traffic[test, layout, k, "zenoh", mode]
        require(0 < count < .30 * ordinary, (test, layout, k, count, ordinary))

pins = []
for mode in ("view", "loan"):
    for role, expected in (("crop", 30), ("sync", 30), ("sink", 12)):
        text = (Path("owners")/mode/(role+".log")).read_text()
        counts = re.findall(r"final_views owners=(\d+) released=(\d+)", text)
        require(counts == [(str(expected), str(expected))], (mode, role, counts))
        pins.append(dict(mode=mode, process=role, observed=counts[0][0], released=counts[0][1]))
write("owners", pins)

blocks = defaultdict(list)
for row in read("trace"):
    blocks[row["arm"], row["mode"], "startup" if int(row["group"]) < 10 else "steady"].append(row)

stats = []
for (arm, mode, period), group in blocks.items():
    summary = dict(arm=arm, mode=mode, period=period, groups=len(group))
    for key in ("top", "publish", "crop_taken", "crop_publish", "sync_taken", "sync_in",
                "out_start", "out_return", "sink_taken", "readable", "private",
                "crop_minor", "sync_minor", "sink_minor", "source_minor"):
        values = [float(r[key]) for r in group if r[key]]
        summary[key] = round(median(values), 5) if values else ""
    for a, b in (("crop_taken", "crop_publish"), ("sync_taken", "sync_in"),
                 ("sync_in", "out_start"), ("out_start", "readable"), ("readable", "private")):
        values = [float(r[b])-float(r[a]) for r in group if r[a] and r[b]]
        summary[a+"_to_"+b] = round(median(values), 5) if values else ""
    stats.append(summary)
write("stages", stats)

exits = []
text = Path("exit.log").read_text()
for version in ("frozen", "candidate"):
    for i in range(1, 4):
        for arm, layout in [("cyclone", "late"), ("p5", "late")] + [
                (a, p) for a in ("coupled", "native") for p in ("process", "all")]:
            name = f"{version}/{i}-{arm}-{layout}"
            verdict, = re.findall(r"^(PASS|FAIL) " + name + "$", text, re.M)
            folder = Path("registry") / name
            expired = ""
            if layout == "late":
                log = folder.with_suffix(".log").read_text()
                require("main finished" in log, name)
                expired, = re.findall(r"node alive, mutex expired=(\d)", log)
                payload = ""
            else:
                # A crashing process can leave buffered stdout unwritten. This
                # marker is closed after the sink's point and metadata checks.
                if verdict == "PASS":
                    library = "/ws/install/rclcpp/lib/librclcpp.so"
                    reference = (Path("registry/install/rclcpp/lib/librclcpp.so")
                                 if version == "candidate" else
                                 Path("road") / arm / "ws" / library[4:])
                    hashes = json.loads((folder / "usage.json").read_text())["hashes"]
                    require(hashes[library] == sha256(reference.resolve()), name)
                marker = folder / "verified"
                payload = int(marker.is_file() and marker.read_text() == "ok")
            exits.append(dict(version=version, run=i, arm=arm, layout=layout,
                              verified=payload, mutex_expired=expired, exit=verdict))
write("shutdown", exits)

files = {}
for stack in ("p5", "native", "coupled"):
    for filename in ("librclcpp.so", "librcl.so", "libagnocast.so", "libagnocast_client.so",
                     "libagnocast_heaphook.so", "librmw_agnocast.so", "libuniverse_crop.so",
                     "libuniverse_sync.so", "libagnocast_buffer.so"):
        for lib in (Path("road") / stack / "ws/install").glob("*/lib/" + filename):
            files[str(lib)] = sha256(lib.resolve())
    runner = Path(stack) / "install/lidar_matrix/bin/runner"
    files[str(runner)] = sha256(runner)
for filename in ("registry/install/rclcpp/lib/librclcpp.so",
                 "cluster/install/universe_detection_replay/lib/libprojection.so",
                 "reserve/road/p5/ws/install/universe_sync_benchmark/lib/libuniverse_sync.so"):
    files[filename] = sha256(Path(filename))
write("binaries", [dict(path=name, sha256=digest) for name, digest in sorted(files.items())])
require({(row["socket"], row["ipc"], row["run"], row["delay"]) for row in read("startup")} ==
        {(sock, ipc, k, delay) for sock in ("default", "8MiB") for ipc in ("on", "off")
         for k in ("0", "1") for delay in ("0.5", "2.5")}, "incomplete startup control")
require(len(read("trace")) == 540, "incomplete trace")
print("Accepted launches", len(usage), "plus 30 smoke and 18 diagnostic runs")
print("Shutdown cases", len(exits), "failed", sum(r["exit"] == "FAIL" for r in exits))
