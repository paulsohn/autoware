"""Collect the five road builds after the graph's own replay and MCAP validation."""
from pathlib import Path
import csv
import json
import os
import re
from statistics import median

base = Path(os.environ["OUT"]) / "build"
arms = ["explicit", "private", "cpu", "span", "first"]
rows = []
for arm in arms:
    folder = base / (arm + "-ownership")
    for grid in ("fine", "coarse"):
        for k in range(5):
            path = folder / "pairs" / f"{k}-road-{grid}" / "p5"
            d = json.loads((path / "result.json").read_text())
            log = (path / "road/graph.log").read_text()
            row = dict(arm=arm, grid=grid, round=k, cpu_s=d["cpu_s"], peak_kib=d["peak_child_kib"])
            for stage in ("crop", "sync"):
                counts = re.findall(stage + r"_input views=(\d+) copies=(\d+)", log)
                totals = [sum(int(x[i]) for x in counts) for i in (0,1)]
                assert totals == ([0,360] if arm=="private" else [360,0]), (path,counts)
                row[stage+"_views"] = totals[0]
            for field,(n,p50,p95) in d["metrics"].items():
                assert n == 120
                row[field+"50"] = p50
                row[field+"95"] = p95
            rows.append(row)
with open("road.csv","w") as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
for grid in ("fine","coarse"):
    for arm in arms:
        series=[r for r in rows if r["arm"]==arm and r["grid"]==grid]
        def value(key):
            return median(r[key] for r in series)
        def pair(key):
            return "/".join(f"{value(key+p)/1000:.3f}" for p in ("50","95"))
        print("|",grid,"|",arm,"|", " | ".join(pair(x) for x in ("readable","private","cloud","tracker")),f"| {value('cpu_s'):.3f} |")
