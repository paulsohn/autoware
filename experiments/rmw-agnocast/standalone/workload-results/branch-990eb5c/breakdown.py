"""Summarize per-frame sums across the input, inter-crop and sink edges, in microseconds."""
import csv
from statistics import median
from pathlib import Path

with Path("stages.csv").open() as f:
    rows = list(csv.DictReader(f))
timed=[r for r in rows if int(r["seq"])>=10]
phases="to_tx signal_to_rx wake wake_to_rx receive dispatch to_ready ready_to_take take after_take".split()
edges=["in","mid","out"]
result=[]
for hz in ("10","50"):
    for a in ("native","cpu","view","loan"):
        group=[r for r in timed if r["arm"]==a and r["hz"]==hz]
        if not group: continue
        values={}
        for k in phases:
            x=[sum(float(r[e+"_"+k]) for e in edges) for r in group if all(r.get(e+"_"+k) for e in edges)]
            if x: values[k]=(len(x),median(x))
        for k in ("source_prep","prep_to_sink","sink","tap","sum_work","sum_resize","sum_loop","sum_access"):
            values[k]=(len(group),median(float(r[k]) for r in group))
        for e in edges:
            for k in ("dispatch","take","to_ready","ready_to_take","after_take","to_tx"):
                x=[float(r[e+"_"+k]) for r in group if r.get(e+"_"+k)]
                if x: values[e+"_"+k]=(len(x),median(x))
        for r in sorted(set(row["trial"] for row in group)):
            trial=[row for row in group if row["trial"]==r]
            for k in ("source_prep","prep_to_sink","sink","sum_to_tx","sum_signal_to_rx","sum_receive","sum_dispatch","sum_work","sum_loop","sum_resize"):
                values[f"round{r}_{k}"]=(len(trial),median(float(row[k]) for row in trial))
        for k,(n,x) in values.items():
            result.append([hz,a,k,n,round(x,3)])
        print(hz,a," ".join(f"{k}={x:.1f}"+(f"({n})" if n!=len(group) else "") for k,(n,x) in values.items()
                          if k in phases+["source_prep","prep_to_sink","sum_work","sum_resize","sum_loop","sink"]))
with open("breakdown.csv","w") as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow(["hz","arm","metric","frames","median_us"])
    w.writerows(result)
