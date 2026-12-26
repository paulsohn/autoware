"""Pair per-launch medians within a poll outcome, holding the other bit fixed."""
import csv
from statistics import median
import sys

for filename in sys.argv[1:]:
    with open(filename) as f:
        rows = list(csv.DictReader(f))
    print(filename)
    assert len(rows) == 96 and sum(int(row["count"]) for row in rows) == 576
    for signal in ("1", "0"):
        subset = [row for row in rows if row["signal_only"] == signal]
        print("signal_only", signal, "frames", sum(int(row["count"]) for row in subset))
        for bit, other in (("defer", "reuse"), ("reuse", "defer")):
            groups = {(r["message"], r["round"], r[other], r[bit]): r
                      for r in subset if int(r["count"]) >= 2}
            pairs = [(r, groups[key[:3]+("1",)]) for key, r in groups.items()
                     if key[3] == "0" and key[:3]+("1",) in groups]
            for metric in ("poll_to_return", "resume", "dispatch", "delivery"):
                diffs = [float(b[metric])-float(a[metric]) for a, b in pairs]
                if diffs:
                    print(bit, metric, len(diffs), round(median(diffs), 3),
                          sum(d < 0 for d in diffs))
