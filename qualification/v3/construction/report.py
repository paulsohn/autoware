"""Recheck retained rows, compare paired launch quantiles in microseconds."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
assert (root / "status").read_text().strip() == "passed"
first = root.name.startswith("scope-measure-")
arms = ("base", "native", "direct", "checked", "copy", "move") if first else (
    "base", "native", "span", "move", "batch", "single", "events")
control = "direct" if first else "span"
rounds = 6 if first else 4
cases = ["path-512-50", "path-512-10"]
if root.name.startswith("planning-measure-"):
    arms = ("base", "native", "direct")
    control = "direct"
    rounds = 6
    cases = [f"{kind}-{n}-50" for kind in ("trajectory","lane") for n in (128,512)]
elif first:
    cases.append("pathShort-512-50")
data = {}
for i in range(1, rounds+1):
    for arm in arms:
        folder = root / f"{i}-{arm}"
        assert (folder / "passed").is_file()
        for case in cases:
            with (folder / (case+".csv")).open() as stream:
                rows = list(csv.DictReader(stream))
            assert len(rows) == 60
            assert all(int(r["same"]) == (arm != "base") for r in rows)
            for metric in ("prepare","publish","admission","dispatch","delivery","total"):
                if arm == "native" and metric in ("publish","admission","dispatch"):
                    continue
                xs = sorted(int(row[metric])/1000 for row in rows[10:])
                assert xs[0] >= 0
                for q, x in (("median",median(xs)),("p95",xs[47])):
                    data.setdefault((case,metric,q,arm),[]).append(x)

out = csv.writer(sys.stdout,lineterminator="\n")
out.writerow(["case","metric","stat","arm","us","vs_base","vs_native","vs_"+control,
              "wins_vs_base",*(f"r{i+1}" for i in range(rounds))])
for (case,metric,q,arm),xs in sorted(data.items()):
    def ratio(ref):
        ys=data.get((case,metric,q,ref))
        return round(median(x/y for x,y in zip(xs,ys)),4) if ys else ""
    base=data[case,metric,q,"base"]
    out.writerow([case,metric,q,arm,round(median(xs),4),ratio("base"),ratio("native"),
                  ratio(control),sum(x<y for x,y in zip(xs,base)),*(round(x,4) for x in xs)])
