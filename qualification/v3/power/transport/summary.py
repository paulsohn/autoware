"""Print all times in microseconds. Pair by round and retain all scheduled frames."""
import csv
import sys
from statistics import mean, median

with open(sys.argv[1]) as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 144
arms = ("client", "cie", "events")
segments = ("before_ipc", "wake", "setup", "receive", "after_map")
if "to_receive" in rows[0]:
    segments = ("before_ipc", "to_receive", "receive", "after_map")
detail = ("to_queue", "queue_take", "resume", "select", "take", "handler")


def values(arm, gap, key):
    selected = [r for r in rows if r["arm"] == arm and int(r["gap"]) == gap]
    assert [int(r["round"]) for r in selected] == list(range(1, 13))
    return [float(r[key]) for r in selected if r[key]]


def diff(xs, ys):
    assert len(xs) == len(ys) == 12
    return [x-y for x,y in zip(xs,ys)]


def contrast(arm, base, gap, key):
    return diff(values(arm, gap, key), values(base, gap, key))


def show(xs):
    return f"{median(xs):.2f}" if xs else "-"


keys = ("prep", "delivery", "delivery_p95", *segments, "ipc", *detail)
for gap in (5, 35):
    print("gap", gap, "ms")
    print("stack, untraced median/p95, probe median change (+ count), probe p95 change")
    for arm in arms:
        delta = contrast(arm+"-trace", arm, gap, "delivery")
        print(arm, *(show(values(arm, gap, k)) for k in ("delivery", "delivery_p95")),
              show(delta), sum(x > 0 for x in delta), show(contrast(arm+"-trace", arm, gap, "delivery_p95")))
    print("traced median", *keys)
    for arm in arms:
        print(arm, *(show(values(arm+"-trace", gap, k)) for k in keys))
    print("additive mean differences from native", *segments, "delivery")
    for arm in arms[1:]:
        deltas = [mean(contrast(arm+"-trace", "client-trace", gap, k+"_mean"))
                  for k in (*segments, "delivery")]
        assert abs(sum(deltas[:-1])-deltas[-1]) < .001
        print(arm, *(round(v, 2) for v in deltas))
    winners = values("cie-trace", gap, "workers")
    if winners:
        print("worker wins", int(sum(winners)), "/288")
    for arm in arms[1:]:
        print(arm, "minus native paired untraced medians", show(contrast(arm, "client", gap, "delivery")),
              show(contrast(arm, "client", gap, "delivery_p95")))
print("paired 35 minus 5 ms medians", *keys)
for arm in arms:
    for name in (arm, arm+"-trace"):
        print(name, *(show(diff(values(name,35,k), values(name,5,k))) if values(name,35,k) else "-" for k in keys))
print("maximum spacing error", max(float(r["jitter_max"]) for r in rows))

if len(sys.argv) > 2:
    with open(sys.argv[2]) as f:
        owners = list(csv.DictReader(f))
    print("worker minus executor within the same launch, using >=4 frames each")
    for gap in (5, 35):
        groups = {(r["round"], r["owner"]): r for r in owners if int(r["gap"]) == gap}
        pairs = [(groups[str(i),"worker"], groups[str(i),"executor"]) for i in range(1,13)]
        pairs = [(a,b) for a,b in pairs if min(int(a["frames"]),int(b["frames"])) >= 4]
        print(gap, len(pairs), "pairs")
        for key in ("wake","after_map","resume","select","take","handler","delivery"):
            d = [float(a[key])-float(b[key]) for a,b in pairs]
            print(key, show(d), sum(x>0 for x in d), "positive")

print("paired differences from native per stage, with counts above zero")
for arm in ("cie-trace", "events-trace"):
    for gap in (5, 35):
        print(arm, gap)
        for key in (*segments, "ipc", "delivery"):
            ds = contrast(arm, "client-trace", gap, key)
            print(key, show(ds), sum(x > 0 for x in ds), "/12")
    print("extra interval penalty above native using arithmetic means")
    for key in (*segments, "delivery"):
        ds = diff(contrast(arm, "client-trace", 35, key+"_mean"),
                  contrast(arm, "client-trace", 5, key+"_mean"))
        print(key, round(mean(ds), 2), sum(x > 0 for x in ds), "/12")

print("ROS application timestamps available with and without probes")
for arm in arms[1:]:
    for gap in (5, 35):
        for key in ("to_source", "to_admission", "dispatch"):
            control = values(arm, gap, key)
            probe = values(arm+"-trace", gap, key)
            print(arm, gap, key, "plain", show(control), "traced", show(probe),
                  "paired shift", show(diff(probe,control)))
