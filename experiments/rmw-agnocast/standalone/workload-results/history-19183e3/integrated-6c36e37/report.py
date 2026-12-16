"""Report only measurements with a complete release audit."""
import csv
from collections import defaultdict
import re
from statistics import median,quantiles
import sys
from pathlib import Path
import subprocess

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent.parent/"final-19183e3/scripts"))
from road import summarize
arms=["base","candidate","native"]
subprocess.run([sys.executable,here/"audit.py",*arms],check=True)
g=Path.home()/"workspace/autoware-buffer-clean/build/early/generic"
rows=[]
road=[]
groups=defaultdict(list)
for arm in arms:
    folder=g/("native-6c36e37" if arm=="native" else "integrated-6c36e37")
    for r in csv.DictReader((here/"verified.csv").open()):
        if r["arm"]!=arm:
            continue
        name,_,trial=r["case"].split("-")
        if name in ("life","soak","contracts","crash"):
            continue
        if name in ("fine","coarse"):
            prefix="native" if arm=="native" else "cpp"
            result=summarize(folder/f"{prefix}-{name}-{arm}{trial}")
            assert result["checked"] and result["received"]==result["tracked"]==285
            road.append(result)
            p50,p95,cpu=result["total_p50_ms"],result["total_p95_ms"],result["cpu_s"]
            unit="ms"
        else:
            if name.startswith("path") or name=="straight":
                unit="us"
                stem=(folder/f"paths/{arm}-{name[4:]}-{trial}" if name.startswith("path")
                      else folder/f"crop/view-straight-50-{arm}{trial}")
                n,usr,kern,_=list(csv.reader(Path(str(stem)+"-resources.csv").open()))[1]
                cpu=float(usr)+float(kern)
                samples=list(csv.reader(stem.with_suffix(".csv").open()))
                assert int(n)==60 and [int(v[0]) for v in samples]==list(range(60))
                times=[int(v[1])/1000 for v in samples[10:]]
            else:
                unit="ms"
                s=(folder/f"sync/{arm}{trial}-{name}.log").read_text()
                cpu=sum(map(float,re.search(r"graph_cpu ([\d.]+) ([\d.]+)",s).groups()))
                assert "verified 24 synchronized clouds and metadata, 12 complete and 12 timed out" in s
                assert "sync_input views=60 copies=0" in s
                times=[int(v)/1e6 for v in re.findall(r"\bsample,\d+,full,(\d+)",s)]
                assert len(times)==12
            p50=median(times)
            p95=quantiles(times,n=100,method="inclusive")[94]
        values=[round(x,5) for x in (p50,p95,cpu)]
        rows.append([name,arm,trial,unit,*values])
        groups[name,arm].append(values)
for name,header,data in [("runs","test arm trial unit p50 p95 cpu_s".split(),rows),
                         ("road",list(road[0]),[v.values() for v in road])]:
    with (here/(name+".csv")).open("w") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(header)
        w.writerows(data)
for name in ("path10","path50","straight","nominal","double","fine","coarse"):
    for arm in arms:
        print(name,arm,*[round(median(col),4) for col in zip(*groups[name,arm])])
