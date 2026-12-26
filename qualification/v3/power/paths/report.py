"""Per-launch comparisons. Preserve pairing, the two gaps and the bypass control."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
assert sys.argv[2:] in ([], ["--repeat"], ["--combined"])
combined = sys.argv[2:] == ["--combined"]
prefix = "combined-" if combined else "paths-"
smoke, run = (root/(prefix+s) for s in ("smoke","measure"))
repeat = root/"paths-repeat" if sys.argv[2:] == ["--repeat"] else run
for folder in (smoke,run,repeat):
    assert (folder/"status").read_text().strip() == "passed"
for item in ("inputs","image"):
    assert (smoke/item).read_bytes() == (run/item).read_bytes() == (repeat/item).read_bytes()
spans = dict(delivery="publish arrived", total="start arrived", prep="start publish",
             sender="publish sent", dispatch="admitted arrived", validation="checking checked",
             precheck="publish checking", bookkeeping="entry checking", postcheck="checked sent",
             resume="admitted wake", wait_take="wake take", filtered="wake filtered",
             release="filtered waited", guards="waited search", search="search execute",
             before_rcl="execute enter", rcl="enter take", take="take taken", callback="taken arrived")
out = csv.writer(sys.stdout,lineterminator="\n")
out.writerow(["round","network","executor","arm","gap","jitter","p95",*spans])
for i in range(1, 13 if combined else 9):
    folder = (repeat if i in (2,3,4) else run)/str(i)
    assert (folder/"passed").exists()
    files = sorted(folder.glob("*.csv"))
    assert len(files) == (5 if combined else 19)
    for path in files:
        net, executor, arm = path.stem.split("-",2)
        with path.open() as f:
            rows = [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
        assert len(rows) == 60
        for j in range(8,56):
            r = rows[j]
            r["jitter"] = abs((r["start"]-rows[j-1]["start"])/1000-1000*r["gap"])
        for gap in (5,35):
            group = [r for r in rows[8:56] if r["gap"] == gap]
            assert len(group) == 24
            fields = []
            for key, span in spans.items():
                a,b = span.split()
                samples = [(r[b]-r[a])/1000 for r in group if r.get(a) and r.get(b)]
                if not samples:
                    fields.append("")
                    continue
                assert len(samples) == 24 and min(samples) >= 0
                if key == "delivery":
                    p95 = sorted(samples)[22]
                fields.append(f"{median(samples):.4f}")
            out.writerow([i,net,executor,arm,gap,max(r["jitter"] for r in group),p95,*fields])
