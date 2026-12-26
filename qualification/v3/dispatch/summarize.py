"""Aggregate paired differences across IMU and Path, with equal weight per round."""
import csv
from itertools import groupby
from statistics import median
import sys

for filename in sys.argv[1:]:
    with open(filename) as f:
        rows = list(csv.DictReader(f))
    keys = ("series", "middleware", "executor", "metric")
    print(*keys, "median_change_us", "lower", "pairs")

    def key(row):
        return tuple(row[k] for k in keys)

    for group, items in groupby(sorted(rows, key=key), key=key):
        samples = list(items)
        assert sorted(row["message"] for row in samples) == ["imu", "path"]
        changes = [float(row[f"r{i}"]) for row in samples for i in range(1, 7)]
        print(*group, f"{median(changes):.4f}", sum(x < 0 for x in changes), len(changes))
