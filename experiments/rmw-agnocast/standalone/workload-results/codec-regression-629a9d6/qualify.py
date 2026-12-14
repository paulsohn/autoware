"""Pair process-level observations within each rotation of the codec experiment."""
import csv
from math import ceil
from pathlib import Path
import re
import statistics as st
import sys

base = Path(sys.argv[1])
writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(["case", "round", "mode", "median_us", "p95_us"])


def rows(name, count):
    with (base / name).open() as stream:
        result = list(csv.DictReader(stream))
    if len(result) != count:
        raise ValueError(name)
    return result


def emit(name, values):
    xs = sorted(float(x) / 1000 for x in values)
    tail = xs[ceil(.95 * len(xs)) - 1] if len(xs) > 1 else ""
    writer.writerow([name, i, mode, round(st.median(xs), 4), tail])


if "--relay" in sys.argv:
    for i in range(1, 17):
        for mode in ["off", "cpp"]:
            mixed = rows(f"mixed-{i}-{mode}.csv", 510)
            if [int(r["index"]) for r in mixed] != list(range(510)):
                raise ValueError((i, mode))
            emit("mixed-524288", [r["both_ns"] for r in mixed[10:]])
    sys.exit()

if "--extended" in sys.argv:
    for i in range(1, 13):
        for mode, arm in [("a", "a"), ("cpp", "b")]:
            mixed = rows(f"mixed-{i}-{arm}.csv", 510)
            if [int(r["index"]) for r in mixed] != list(range(510)):
                raise ValueError((i, mode))
            emit("mixed-524288", [r["both_ns"] for r in mixed[10:]])
            frames = rows(f"image-{i}-{arm}.csv", 60)
            for key in ["total", "delivery", "publish_call"]:
                emit("fixed-" + key, [r[key + "_ns"] for r in frames[10:]])
    sys.exit()

candidate = "--candidate" in sys.argv
for i in range(1, 7 if candidate else 9):
    for mode in (["a", "cpp"] if candidate else ["off", "on", "app", "cpp"]):
        key_mode = "b" if mode == "cpp" and candidate else mode
        churn = rows(f"churn-{i}-{key_mode}.csv", 51)
        for key in ["create", "delivery", "total"]:
            emit("first-" + key, [churn[0][key + "_ns"]])
            emit("steady-" + key, [r[key + "_ns"] for r in churn[1:]])
        mixed = rows(f"mixed-{i}-{key_mode}.csv", 330)
        for size in (256, 65536, 524288):
            samples = [r for r in mixed if int(r["size"]) == size]
            if [int(r["index"]) for r in samples] != list(range(110)):
                raise ValueError((i, mode, size))
            emit(f"mixed-{size}", [r["both_ns"] for r in samples[10:]])
        if candidate:
            frames = rows(f"image-{i}-{key_mode}.csv", 60)
            for key in ["total", "delivery"]:
                emit("fixed-" + key, [r[key + "_ns"] for r in frames[10:]])
if candidate:
    sys.exit()
for i in range(1, 13):
    for mode in ["off", "on"]:
        for size in [8, 65536]:
            log = (base / f"rpc-{size}-{i}-{mode}.txt").read_text()
            m = re.search(rf"bytes={size} median_us=([\d.]+) p95_us=([\d.]+)", log)
            if not m:
                raise ValueError((i, mode, size))
            writer.writerow([f"rpc-{size}", i, mode, *m.groups()])
        frames = rows(f"image-{i}-{mode}.csv", 60)
        for key in ["total", "delivery"]:
            emit("fixed-" + key, [r[key + "_ns"] for r in frames[10:]])
