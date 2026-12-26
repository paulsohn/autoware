"""Compare within-launch gap effects and paired differences across clients."""
import csv
from statistics import median
import sys

with open(sys.argv[1]) as f:
    data = list(csv.DictReader(f))
arms = ("coupled", "client", "cie", "events")
assert len(data) == 128


def samples(arm, gap, key):
    rows = [r for r in data if r["arm"] == arm and int(r["gap_ms"]) == gap]
    assert [int(r["round"]) for r in rows] == list(range(1, 17))
    return [float(r[key]) for r in rows]


def subtract(a, b):
    return [x-y for x,y in zip(a,b)]


def effect(arm, key):
    return subtract(samples(arm, 35, key), samples(arm, 5, key))


def summarize(values):
    return f"{median(values):+.2f} ({sum(v > 0 for v in values)}/16 positive)"


for arm in arms:
    print(arm, "5ms 35ms paired change")
    for key in ("prepare", "publish_call", "delivery", "delivery_p95", "total", "total_p95"):
        print(key, *(round(median(samples(arm, g, key)), 2) for g in (5, 35)), summarize(effect(arm, key)))
    if arm in ("cie", "events"):
        for key in ("admission", "dispatch"):
            print(key, summarize(effect(arm, key)))
for arm in arms[1:]:
    print(arm, "minus coupled")
    for key in ("delivery", "delivery_p95", "total"):
        for gap in (5, 35):
            a = samples(arm, gap, key)
            b = samples("coupled", gap, key)
            print(key, gap, summarize(subtract(a,b)), "median ratio", round(median(x/y for x,y in zip(a,b)),3))
        print(key, "gap effect difference", summarize(subtract(effect(arm,key), effect("coupled",key))))
print("Maximum absolute spacing error (us)", max(float(r["jitter_max_us"]) for r in data))


def slowdown(arm):
    return [long/short for long, short in zip(samples(arm, 35, "delivery"), samples(arm, 5, "delivery"))]


for arm in arms:
    factors = slowdown(arm)
    relative = [x/y for x,y in zip(factors, slowdown("coupled"))]
    print(arm, "35/5", round(median(factors), 3), "relative to coupled",
          round(median(relative), 3), "above parity", sum(x > 1 for x in relative), "/16")
