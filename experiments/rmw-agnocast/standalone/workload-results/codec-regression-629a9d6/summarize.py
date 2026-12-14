"""Summarize paired trial distributions in microseconds without pooling trials."""
from collections import defaultdict
import csv
from math import ceil
from pathlib import Path
import re
from statistics import median
import sys

raw = Path(sys.argv[1])
pairs = defaultdict(lambda: defaultdict(dict))


def add(case, index, arm, p50, p95):
    pair = pairs[case][index]
    if arm in pair:
        raise ValueError((case, index, arm))
    pair[arm] = float(p50), float(p95)


def samples(case, index, arm, values, count):
    xs = sorted(int(v) / 1000 for v in values)
    if len(xs) != count or min(xs) <= 0:
        raise ValueError((case, index, arm, len(xs)))
    add(case, index, arm, median(xs), xs[ceil(.95 * count) - 1])


def rows(file):
    with file.open() as stream:
        return list(csv.DictReader(stream))


rpc = re.findall(r"server=([ab]) client=\1 size=(\d+) mode=client\nbytes=\2 median_us=([\d.]+) p95_us=([\d.]+)",
                 (raw / "rpc.log").read_text())
if len(rpc) != 16:
    raise ValueError("incomplete RPC benchmark")
for i, (arm, size, p50, p95) in enumerate(rpc):
    add("service-" + size, i % 8 // 2 + 1, arm, p50, p95)

for arm in "ab":
    for n in range(1, 5):
        suffix = f"-{n}-{arm}"
        log = raw / f"wait{suffix}.log"
        wait = re.search(r"median_us=([\d.]+) p95_us=([\d.]+)", log.read_text())
        add("wait", n, arm, *wait.groups())
        for kind in ["path10", "path50"]:
            with (raw / f"{kind}{suffix}.csv").open() as stream:
                frames = list(csv.reader(stream))
            if [int(row[0]) for row in frames] != list(range(60)):
                raise ValueError(kind)
            samples(kind, n, arm, [v for _, v in frames[10:]], 50)
        mixed = rows(raw / f"mixed{suffix}.csv")
        for size in (256, 65536, 524288):
            selected = [r for r in mixed if int(r["size"]) == size]
            if [int(r["index"]) for r in selected] != list(range(110)):
                raise ValueError(size)
            samples(f"mixed-{size}", n, arm, [r["both_ns"] for r in selected[10:]], 100)
        if n <= 2:
            images = rows(raw / f"image{suffix}.csv")
            for stream in ["fixed", "variable"]:
                for mode in ["copy", "loan"]:
                    for trial in range(1, 5):
                        selected = [r for r in images if r["stream"] == stream
                                    and r["mode"] == mode and int(r["round"]) == trial]
                        if [int(r["frame"]) for r in selected] != list(range(60)):
                            raise ValueError((stream, mode, trial))
                        for col in ["total_ns", "delivery_ns"]:
                            samples(f"{stream}-{mode}-{col[:-3]}", 4*(n-1)+trial, arm,
                                    [r[col] for r in selected[10:]], 50)
    for n in range(1, 9):
        runs = rows(raw / f"churn-{n}-{arm}.csv")
        if [int(r["iteration"]) for r in runs] != list(range(51)):
            raise ValueError(n)
        for col in ["create", "delivery", "destroy", "total"]:
            samples("churn-" + col, n, arm, [r[col+"_ns"] for r in runs[1:]], 50)

out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["case", "pair", "baseline_p50_us", "candidate_p50_us", "baseline_p95_us", "candidate_p95_us"])
for case, trials in pairs.items():
    for n, ab in sorted(trials.items()):
        out.writerow([case, n, *[round(ab[arm][i], 4) for i in (0, 1) for arm in "ab"]])
