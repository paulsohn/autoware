"""Summarize verified payload IDs, elapsed local/network callback times, and socket writes."""
import ast
import csv
import json
import math
from pathlib import Path
import statistics
import sys

root, prefix = Path(sys.argv[1]), sys.argv[2] if len(sys.argv)>2 else ""
table = csv.writer(sys.stdout, lineterminator="\n")
table.writerow("trial arm fault phase bag_expected bag_received bag_missing local_received local_p50_us local_p95_us network_received network_p50_us network_p95_us network_over_100ms replayed_before_reconnect socket_max_ms_trial overwritten_trial".split())
for p in sorted(root.glob(prefix+"*-*/verified.json")):
    trial,arm,fault = p.parent.name.rsplit("-",2)
    data=json.loads(p.read_text())
    log=(p.parent/"bridge").read_text().splitlines()
    writes=next((ast.literal_eval(l.partition(" ")[2]) for l in log if l.startswith("socket_writes_ns ")),[])
    drops=next((int(l.split("=")[1]) for l in log if l.startswith("export overwritten=")),"")
    mapping={k:{int(i):v for i,v in vals.items()} for k,vals in data["samples"].items()}
    for name,start,end,bag in (("healthy",0,60,"first"),("stall_and_recovery",60,140,"first"),
                               ("disconnected",140,160,None),("reconnected",160,200,"second")):
        target=set(range(start,end))
        actual=target.intersection(data["bags"][bag]) if bag else set()
        row=[trial,arm,fault,name,len(target) if bag else 0,len(actual),
             " ".join(map(str,sorted(target-actual))) if bag else ""]
        for role in ("local","network"):
            seen=mapping[role]
            # Keep coverage over the full phase. Discard 10 initialization samples only for timing.
            values=sorted(seen[i]/1000 for i in target.intersection(seen) if i>=10)
            row.extend((len(target.intersection(seen)),round(statistics.median(values),2) if values else "",
                        round(values[math.ceil(.95*len(values))-1],2) if values else ""))
        row.append(sum(mapping["network"][i] >= 100_000_000 for i in target.intersection(mapping["network"])))
        row.append(" ".join(str(i) for i in data["bags"]["second"] if i<160) if name=="reconnected" else "")
        # Counters track source takes, which need not match publisher IDs following loss.
        row.extend([round(max((v for _,v in writes),default=0)/1e6,3) if writes else "",drops])
        table.writerow(row)
