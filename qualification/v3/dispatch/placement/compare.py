"""Assess the scale of variation and the effect of reversing publisher placement."""
import csv
from statistics import correlation, median
import sys

with open(sys.argv[1]) as f:
    rows = [r for r in csv.DictReader(f) if r["owner"] == "all" and r["executor"] == "cie"]

for series in ("fixed", "mirror", "split", "together"):
    block = [r for r in rows if r["series"] == series]
    base = {r["round"]: r for r in block if r["arm"] == "base"}
    print(series, "launch median differences", "min", "median", "max", "median absolute")
    for arm in ("repeat", "ros", "wake", "both"):
        changes = [float(r["delivery"]) - float(base[r["round"]]["delivery"])
                   for r in block if r["arm"] == arm]
        assert len(changes) == 8
        print(arm, *(f"{x:.2f}" for x in (min(changes), median(changes), max(changes),
                                        median(map(abs, changes)))))
    print("baseline and repeat", "delivery", "admission", "dispatch")
    for same in (True, False):
        subset = [r for r in block if r["arm"] in ("base", "repeat")
                  and ((int(r["executor_cpu"]) < 8) != (series == "mirror")) == same]
        assert len(subset) == 8
        print("same L3" if same else "other L3",
              *(f"{median(float(r[key]) for r in subset):.2f}"
                for key in ("delivery", "admission", "dispatch")))

# Compare adjacent intervals on opposite sides of the publisher timestamp.
for arm in ("repeat", "both"):
    pairs = {(r["series"], r["round"], r["arm"]): r for r in rows}
    def differences(name):
        return [float(r[name]) - float(pairs[series, i, "base"][name])
                for (series, i, a), r in pairs.items() if a == arm]
    print(arm, "correlation of pre_send and admission deltas",
          round(correlation(differences("pre_send"), differences("admission")), 3))
