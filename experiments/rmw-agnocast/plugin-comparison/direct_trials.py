"""Summarize complete replays and UDP/cgroup counter deltas for the active publishing interval."""
import csv
import json
import math
from pathlib import Path
import sys

base,label=Path(sys.argv[1]),sys.argv[2]
out=csv.writer(sys.stdout,lineterminator="\n")
out.writerow("trial arm bag network late_over_100ms worst_lane_p95_us max_us udp_receive_buffer_errors throttled_us udp4_reader_drops udp4_recorder_drops".split())
for p in sorted(base.glob(label+"-*/verified.json")):
    trial,arm=p.parent.name[len(label)+1:].split("-",1)
    lanes=json.loads(p.read_text())
    times=[[v/1000 for n,v in lane["network"].items() if int(n)>=10] for lane in lanes]
    def counters(which):
        lines=(p.parent/("counters-"+which)).read_text().splitlines()
        names,values=[l.split()[1:] for l in lines if l.startswith("Udp:")]
        throttle=next(int(l.split()[1]) for l in lines if l.startswith("throttled_usec "))
        roles={l.split()[1]:int(l.split()[3]) for l in lines if l.startswith("udp4_role ") and int(l.split()[2])}
        return int(dict(zip(names,values))["RcvbufErrors"]),throttle,roles
    ua,ta,ra=counters("start")
    ub,tb,rb=counters("end")
    keys=[f"network{i}" for i in range(len(lanes))]
    out.writerow([trial,arm,sum(len(r["bag"]) for r in lanes),sum(len(r["network"]) for r in lanes),
                  sum(v>100000 for lane in times for v in lane),
                  max(sorted(t)[math.ceil(.95*len(t))-1] for t in times),max(map(max,times)),ub-ua,tb-ta,
                  sum(rb[k]-ra[k] for k in keys) if all(k in ra and k in rb for k in keys) else "",
                  rb["recorder"]-ra["recorder"] if "recorder" in ra and "recorder" in rb else ""])
