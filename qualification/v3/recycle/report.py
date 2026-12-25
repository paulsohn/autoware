"""Summarize four paired rounds, retaining every launch value in microseconds."""
import csv
from pathlib import Path
from statistics import median
import sys

out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["experiment", "case", "metric", "stat", "base_us", "candidate_us", "paired_ratio",
              "wins", "base1","base2","base3","base4","candidate1","candidate2","candidate3","candidate4"])
for name in sys.argv[1:]:
    root = Path(name)
    if (root / "status").read_text().strip() != "passed":
        raise ValueError(root)
    for case in ("path-512-10", "path-512-50", "pathShort-512-10", "pathEmpty-512-10"):
        data = {}
        for i in range(1, 5):
            for arm in ("base","reuse"):
                folder = root / f"{i}-{arm}"
                assert (folder / "passed").exists()
                with (folder / (case+".csv")).open() as f:
                    rows = list(csv.DictReader(f))
                assert len(rows)==60 and all(int(r["same"]) == 0 for r in rows)
                for metric in ("prepare","publish","admission","dispatch","delivery","total"):
                    xs=sorted(int(r[metric])/1000 for r in rows[10:])
                    assert xs[0]>=0
                    for stat,v in (("median",median(xs)),("p95",xs[47])):
                        data.setdefault((metric,stat,arm),[]).append(v)
        for metric,stat,arm in sorted(data):
            if arm=="base":
                a,b=data[metric,stat,arm],data[metric,stat,"reuse"]
                ratios=[y/x for x,y in zip(a,b)]
                out.writerow([root.name.split("-")[0],case,metric,stat,
                              *(round(median(v),4) for v in (a,b,ratios)),
                              sum(x<1 for x in ratios),*(round(x,4) for x in a+b)])
