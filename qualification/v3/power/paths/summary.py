"""Paired differences compare the same endpoints, round, executor and interval."""
import csv
import sys
from statistics import median

with open(sys.argv[1]) as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 304
networks = ("agno", "cyclone", "zenoh")


def get(net, executor, name, gap, key):
    block = [r for r in rows if r["network"]==net and r["executor"]==executor and
             r["arm"]==name and int(r["gap"])==gap]
    assert [int(r["round"]) for r in block] == list(range(1,9))
    return [float(r[key]) for r in block]


def pair(net, executor, before, after, metrics):
    for gap in (5,35):
        print(net, executor, before, after, gap, "ms")
        for key in metrics:
            a,b = (get(net,executor,arm,gap,key) for arm in (before,after))
            ds = [y-x for x,y in zip(a,b)]
            print(key, *(f"{median(v):.2f}" for v in (a,b,ds)), sum(d<0 for d in ds), "/8 lower")


pair("agno","cie","cost","cost-layout",("precheck","bookkeeping","validation","postcheck","sender","delivery"))
for arm in ("cost","cost-layout"):
    for gap in (5,35):
        fractions = [v/s for v,s in zip(get("agno","cie",arm,gap,"validation"),
                                         get("agno","cie",arm,gap,"sender"))]
        print(arm, gap, "validation share of sender median", round(median(fractions),3))
pair("agno","cie","base","layout",("prep","sender","dispatch","delivery","p95","total"))
pair("agno","cie","clean","wait-clean",("sender","dispatch","delivery","p95","total"))
for gap in (5,35):
    print("native",gap,*(round(median(get("agno","cie","native",gap,k)),2) for k in ("delivery","p95")))
for net in networks:
    pair(net,"cie","timing","wait",("filtered","release","guards","search","before_rcl","rcl","wait_take","delivery","p95"))
    pair(net,"events","timing","wait",("before_rcl","delivery","p95"))
print("Maximum spacing error in us",max(float(r["jitter"]) for r in rows))
