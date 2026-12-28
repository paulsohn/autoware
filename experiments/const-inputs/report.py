import csv
import statistics as stats
import sys
from pathlib import Path

root = Path(sys.argv[1])
data = {}
for f in sorted(root.iterdir()):
    rmw, arm, r = f.name.split("-")
    for line in f.read_text().splitlines():
        if not line.startswith(("sample,", "cloud,")):
            continue
        kind, rnd, *parts = line.split(",")
        assert rnd == r
        if kind == "cloud":
            retained, *times = parts
            assert int(retained) == (120 if arm == "const" else 0)
            mode, size, n = "cloud", "top", "120"
        else:
            mode, size, n, *times = parts
        key = (rmw, mode, size, int(r), arm)
        assert key not in data and len(times) == 4
        data[key] = [int(n), *map(float, times)]
small = sys.argv[2:] == ["small"]
assert len(data) == (
    24 if kind == "cloud" or small else 72 if len(sys.argv) > 2 else 216
)
with open(str(root) + ".csv", "w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow("rmw mode count round arm samples pub50 pub95 total50 total95".split())
    for key, v in sorted(data.items()):
        w.writerow([*key, *v])
for label in sorted(set(k[:3] for k in data)):
    arms = [
        [data[(*label, i, a)] for i in range(12 if small else 6)]
        for a in ["old", "const"]
    ]
    print(
        *label,
        *[
            "%.2f/%.2f" % tuple(stats.median(x[j] for x in arm) for arm in arms)
            for j in range(1, 5)
        ],
    )
