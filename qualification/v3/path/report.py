"""Compare matched Path launches with equal label lengths and rates."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
assert (root / "status").read_text().strip() == "passed"
cases = ("path-512-10", "path-512-50", "pathShort-512-10", "pathEmpty-512-10")
data = {}
for i in range(1, 7):
    for arm in ("native", "base", "reuse"):
        folder = root / f"{i}-{arm}"
        assert (folder / "passed").exists()
        for case in cases:
            with (folder / (case + ".csv")).open() as stream:
                rows = list(csv.DictReader(stream))
            assert len(rows) == 60
            assert all(int(row["same"]) == (arm == "native") for row in rows)
            for metric in ("prepare", "publish", "admission", "dispatch", "delivery", "total"):
                if arm == "native" and metric in ("publish", "admission", "dispatch"):
                    continue
                xs = sorted(int(row[metric])/1000 for row in rows[10:])
                assert xs[0] >= 0
                for q, x in (("median", median(xs)), ("p95", xs[47])):
                    data.setdefault((case, metric, q, arm), []).append(x)

out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["case","metric","stat","arm","us","vs_base","vs_native","wins_vs_base",
              "r1","r2","r3","r4","r5","r6"])
for (case, metric, q, arm), xs in sorted(data.items()):
    base = data[case, metric, q, "base"]
    native = data.get((case, metric, q, "native"))
    def ratio(control):
        return round(median(a/b for a,b in zip(xs,control)),4) if control else ""
    out.writerow([case,metric,q,arm,round(median(xs),4),ratio(base),ratio(native),
                  sum(x<y for x,y in zip(xs,base)),*(round(x,4) for x in xs)])
