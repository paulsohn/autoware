"""Median of twelve launch medians, paired changes and paired native ratios."""
import csv
import sys
from pathlib import Path
from statistics import mean, median

with open(sys.argv[1]) as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 120


def series(executor, arm, gap, key):
    group = [r for r in rows if r["executor"] == executor and r["arm"] == arm
             and int(r["gap"]) == gap]
    assert [int(r["round"]) for r in group] == list(range(1, 13))
    return [float(r[key]) for r in group]


for gap in (5, 35):
    for executor in ("cie", "events"):
        for key in ("delivery", "p95", "total", "sender", "dispatch"):
            base, both = (series(executor, arm, gap, key) for arm in ("base", "combined"))
            diff = [y - x for x, y in zip(base, both)]
            print(gap, executor, key, *(f"{median(a):.2f}" for a in (base, both, diff)),
                  sum(v < 0 for v in diff), "/12 lower", end=" ")
            if key in ("delivery", "p95", "total"):
                native = series("cie", "native", gap, key)
                ratios = [median(y / x for x, y in zip(native, arm)) for arm in (base, both)]
                print(f"native {median(native):.2f}", *(f"{v:.3f}x" for v in ratios))
            else:
                print()
print("Maximum spacing error in us", max(float(r["jitter"]) for r in rows))

# Partition delivery with means over exactly the same frames. Component medians
# can move in opposite directions even if their paired changes are consistent.
if len(sys.argv) == 3:
    root = Path(sys.argv[2]) / "combined-measure"
    assert (root / "status").read_text().strip() == "passed"
    for executor in ("cie", "events"):
        for gap in (5, 35):
            deltas = []
            for number in range(1, 13):
                trials = []
                for arm in ("base", "combined"):
                    with (root / str(number) / f"agno-{executor}-{arm}.csv").open() as stream:
                        frames = list(csv.DictReader(stream))[8:56]
                    stamps = [[int(frame[k]) for k in ("publish", "sent", "admitted", "arrived")]
                              for frame in frames if int(frame["gap"]) == gap]
                    assert len(stamps) == 24
                    trials.append([mean(row[b] - row[a] for row in stamps) / 1000
                                   for a, b in ((0, 1), (1, 2), (2, 3), (0, 3))])
                deltas.append([y - x for x, y in zip(*trials)])
            print(gap, executor, "mean paired change in sender, transfer, dispatch, delivery",
                  *(f"{mean(col):.2f}" for col in zip(*deltas)))
