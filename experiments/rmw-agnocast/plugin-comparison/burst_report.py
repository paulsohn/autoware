"""Report the worst lane in each trial and retain loss counts and observed publish skew."""
import csv
import json
import math
from pathlib import Path
import re
from statistics import median
import sys

base, label=Path(sys.argv[1]),sys.argv[2]
allow_missing_counter = sys.argv[3:] == ["--allow-missing-destination-counter"]
out=csv.writer(sys.stdout,lineterminator="\n")
out.writerow("backend lanes points trial arm local_count network_count bag_count local_worst_p50_us local_worst_p95_us network_worst_p50_us network_worst_p95_us burst_skew_p95_us source_overwrites source_full source_partial source_eagain source_max_attempt_us network_over_100ms".split())

def p95(values):
    return sorted(values)[math.ceil(len(values)*.95)-1]

for path in sorted(base.glob(label+"-*/verified.json")):
    backend,lanes,points,trial,arm=path.parent.name[len(label)+1:].split("-")
    streams=json.loads(path.read_text())
    assert len(streams)==int(lanes)
    counts=[sum(len(row[key]) for row in streams) for key in ("local","network","bag")]
    timing=[]
    for role in ("local","network"):
        series=[[v/1000 for n,v in row[role].items() if int(n)>=10] for row in streams]
        timing.extend([round(max(f(values) for values in series if values),2)
                       if any(series) else "" for f in (median,p95)])
    common=set.intersection(*(set(row["bag"]) for row in streams))
    spread=[(max(v)-min(v))/1000 for key in common if int(key)>=10
            for v in [[row["bag"][key] for row in streams]]]
    drops=0
    attempts=[0,0,0]
    max_attempt=0
    for i,row in enumerate(streams):
        log=(path.parent/f"bridge{i}").read_text()
        if arm=="native_cpu": continue
        drops+=int(re.search(r"export overwritten=(\d+)",log)[1])
        if arm in ("hybrid","cap"):
            fast=re.search(r"fast_send (\d+) (\d+) (\d+) max_attempt_ns (\d+)",log)
            assert fast
            for j in range(3): attempts[j]+=int(fast[j+1])
            max_attempt=max(max_attempt,int(fast[4]))
        counter=re.search(r"(?:cpp destination|stats role=destination) samples=(\d+)",log)
        if counter is None:
            if not allow_missing_counter:
                raise ValueError(f"missing destination shutdown counter in {path.parent}/bridge{i}")
            print(f"missing destination shutdown counter in {path.parent}/bridge{i}", file=sys.stderr)
        else:
            assert int(counter[1])>=max(len(row["network"]),len(row["bag"]))
    out.writerow([backend,lanes,points,trial,arm,*counts,*timing,round(p95(spread),2) if spread else "",drops if arm!="native_cpu" else "",
                  *(attempts if arm in ("hybrid","cap") else [""]*3),round(max_attempt/1000,2) if arm in ("hybrid","cap") else "",
                  sum(v>100_000_000 for row in streams for n,v in row["network"].items() if int(n)>=10)])
