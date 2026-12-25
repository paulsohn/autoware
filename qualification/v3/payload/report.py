"""Check the full matrix and summarize paired launch percentiles in microseconds."""
import csv
import math
import os
from pathlib import Path
from statistics import median
import sys

# Even-numbered Williams design. Each arm occupies each position once.
arms = ("coupled", "native", "rmw", "cyclone", "zenoh", "view")
cases = ("scalar-8", "imu-0", "path-512", "image-4194304")


if os.getenv("COMPARE") == "1":
    arms = ("coupled", "native", "rmw", "base", "baseview", "view")
    cases = ("image-4194304",)

subset = os.getenv("SUBSET") == "1"


def schedule():
    if subset:
        # Pair each order with its reverse to balance position and drift.
        for i, order in enumerate(((0,1,5,2,4,3), (2,3,1,4,0,5)), 0):
            for j in order:
                yield 2*i+1, arms[j]
            for j in reversed(order):
                yield 2*i+2, arms[j]
        return
    for i in range(len(arms)):
        for j in (0, 1, 5, 2, 4, 3):
            yield i + 1, arms[(i+j) % len(arms)]


def report(root):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    refs = ["coupled","native"]
    if "base" in arms:
        refs.extend(["base","baseview"])
    writer.writerow(["case", "stack", "metric", "quantile", "us", *(f"paired_vs_{ref}" for ref in refs)])
    for case in cases:
        for rate in (10, 50):
            if subset and (case.startswith("scalar") or (rate == 50 and not case.startswith("image"))):
                continue
            name = f"{case}-{rate}"
            values = {}
            for run, arm in schedule():
                if arm == "view" and (not case.startswith("image") or (subset and rate == 50)):
                    continue
                folder = root/f"{run}-{arm}"
                if not (folder/"passed").is_file():
                    raise ValueError(folder)
                with (folder/"data"/(name+".csv")).open() as f:
                    rows = list(csv.DictReader(f))
                if [int(r["frame"]) for r in rows] != list(range(60)):
                    raise ValueError(name)
                for metric in ("prep_ns", "delivery_ns", "total_ns"):
                    samples = sorted(int(r[metric])/1000 for r in rows[10:])
                    if samples[0] <= 0:
                        raise ValueError(name)
                    for q, result in (("median", median(samples)), ("p95", samples[math.ceil(.95*len(samples))-1])):
                        values.setdefault((arm, metric, q), []).append(result)
            for (arm, metric, q), data in values.items():
                ratios = [median(x/y for x, y in zip(data, values[ref, metric, q]))
                          for ref in refs]
                writer.writerow([name, arm, metric[:-3], q, round(median(data), 3),
                                 *(round(x, 4) for x in ratios)])


if __name__ == "__main__":
    if sys.argv[1] == "--plan":
        for run, arm in schedule():
            print(run, arm)
    else:
        report(Path(sys.argv[1]))
