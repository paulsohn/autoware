"""One row per synchronized post-warmup burst. Pressure is host-wide over the next 100 ms."""
from bisect import bisect_left
import csv
import json
from pathlib import Path
import sys

base,label=Path(sys.argv[1]),sys.argv[2]
out=csv.writer(sys.stdout,lineterminator="\n")
out.writerow("trial arm seq lane0_us lane1_us lane2_us cpu_some_pct io_some_pct memory_some_pct".split())
for path in sorted(base.glob(label+"-*/verified.json")):
    name=path.parent.name
    trial,arm=name[len(label)+1:].split("-",1)
    lanes=json.loads(path.read_text())
    psi=list(csv.DictReader((base/(name+".psi.csv")).open()))
    times=[int(r["ns"]) for r in psi]
    def cumulative(stamp,key):
        i=bisect_left(times,stamp)
        assert 0<i<len(times)
        a,b=int(psi[i-1][key]),int(psi[i][key])
        return a+(b-a)*(stamp-times[i-1])/(times[i]-times[i-1])
    for seq in map(str,range(10,60)):
        ages=[lane["network"].get(seq) for lane in lanes]
        starts=[lane["bag"][seq] for lane in lanes if seq in lane["bag"]]
        pressure=[]
        for key in ("cpu_some_us","io_some_us","memory_some_us"):
            if starts:
                t=min(starts)
                pressure.append(round((cumulative(t+100000000,key)-cumulative(t,key))/1000,2))
            else: pressure.append("")
        out.writerow([trial,arm,seq,*[v/1000 if v is not None else "" for v in ages],*pressure])
