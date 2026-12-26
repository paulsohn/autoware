"""Pair each treatment with the baseline from the same round and layout."""
import csv
import sys
from statistics import median

with open(sys.argv[1]) as f:
    rows = list(csv.DictReader(f))

for series in sorted({r["series"] for r in rows}):
    for executor in ("cie", "events"):
        selected = [r for r in rows if r["series"] == series and r["executor"] == executor]
        arms = ("base", "repeat", "ros", "wake", "both") if executor == "cie" else ("base", "ros")
        metrics = ["delivery", "delivery_p95", "pre_send", "admission", "dispatch"]
        if series not in ("fixed", "mirror"):
            metrics += ["poll", "receive", "callback"]
            if executor == "cie":
                metrics += ["resume", "selection"]
        print(series, executor, "worker/400", "wins/8", *metrics)
        def values(arm, key):
            data = {int(r["round"]): float(r[key]) for r in selected
                    if r["owner"] == "all" and r["arm"] == arm}
            assert len(data) == 8
            return [data[i] for i in range(1, 9)]

        for arm in arms:
            counts = sum(int(r["frames"]) for r in selected
                         if r["arm"] == arm and r["owner"] == "worker")
            def diff(key):
                return [x-y for x, y in zip(values(arm, key), values("base", key))]

            wins = sum(d < 0 for d in diff("delivery"))
            print(arm, counts if series not in ("fixed", "mirror") else "-", wins if arm != "base" else "-",
                  *(f"{median(values(arm, key) if arm == 'base' else diff(key)):.2f}"
                    for key in metrics))
