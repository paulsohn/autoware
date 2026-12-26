"""Report the median of within-process contrasts by worker placement."""
from statistics import median
import csv
import sys

with open(sys.argv[1]) as f:
    data = list(csv.DictReader(f))
for layout in ("same", "apart"):
    for group in ("all", "prior", "eligible"):
        rows = [r for r in data if r["group"] == group and r["layout"] == layout]
        assert len(rows) == 16
        print(layout, group, "off/on, worker wins off/on, deferred",
              *(sum(int(r[k]) for r in rows)
                for k in ("off", "on", "workers_off", "workers_on", "deferred")))
        for key in ("delivery", "admission", "dispatch", "resume", "postpoll", "selection", "delivery_p95", "dispatch_p95"):
            values = [float(r[key]) for r in rows if r[key]]
            if values:
                print(key, f"{median(values):+.3f}", sum(v < 0 for v in values), "/", len(values))
