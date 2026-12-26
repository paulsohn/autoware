"""Within one CIE launch, contrast current policy and previous-frame policy."""
import csv
import math
from pathlib import Path
import sys
from statistics import median

smoke, root = map(Path, sys.argv[1:])
for folder in (smoke, root):
    assert (folder/"status").read_text().strip() == "passed"
for name in ("image", "inputs"):
    assert (smoke/name).read_bytes() == (root/name).read_bytes()

intervals = dict(delivery="publish arrived", admission="sent admitted", dispatch="admitted arrived",
                 resume="admitted returned", poll="sent polled", receive="polled admitted",
                 postpoll="last_poll returned", selection="returned take")
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["round", "layout", "ros", "cpu", "worker_cpu", "group", "off", "on",
              "workers_off", "workers_on", "deferred", *intervals, "delivery_p95", "dispatch_p95"])
for i in range(1, 9):
    folder = root/f"{i}-agno"
    assert (folder/"passed").exists()
    for arm in ("same", "same_ros", "apart", "apart_ros"):
        with (folder/f"cie-{arm}-path.csv").open() as f:
            rows = [{k: int(v) if k != "owner" else v for k, v in r.items()}
                    for r in csv.DictReader(f)]
        assert len(rows) == 60
        layout = arm.split("_")[0]
        (cpus,) = {(r["executor_cpu"], r["worker_cpu"]) for r in rows}
        assert (cpus[0] == cpus[1]) == (layout == "same")
        for j in range(8, 56):
            rows[j]["prior"] = rows[j-1]["treatment"]
        sample = rows[8:56]
        assert all(sum((r["treatment"], r["prior"]) == (a, b) for r in sample) == 12
                   for a in range(2) for b in range(2))
        for group in ("all", "prior", "eligible"):
            selector = "prior" if group == "prior" else "treatment"
            group_rows = [r for r in sample if group != "eligible" or r["eligible"]]
            arms = [[r for r in group_rows if r[selector] == bit] for bit in range(2)]
            output = [i, layout, int(arm.endswith("_ros")), *cpus, group, *map(len, arms),
                      *(sum(r["owner"] == "worker" for r in side) for side in arms),
                      sum(r["deferred"] for r in group_rows)]
            for metric, span in intervals.items():
                a, b = span.split()
                if metric == "postpoll" and group != "eligible":
                    output.append("")
                elif group == "eligible":
                    # Eligibility is observed after polling. Compare conditional
                    # medians only where both sides have enough observations.
                    if min(map(len, arms)) < 5:
                        output.append("")
                        continue
                    x, y = [median(r[b]-r[a] for r in side) for side in arms]
                    output.append(f"{(y-x)/1000:.3f}")
                else:
                    # Within each 4-frame block, hold the other bit fixed.
                    other = "prior" if group == "all" else "treatment"
                    diffs = []
                    for start in range(0, 48, 4):
                        block = {(r[selector], r[other]): r[b]-r[a] for r in sample[start:start+4]}
                        diffs.extend(block[1, k]-block[0, k] for k in range(2))
                    output.append(f"{median(diffs)/1000:.3f}")
            for metric in ("delivery", "dispatch"):
                if group == "eligible":
                    output.append("")
                    continue
                a, b = intervals[metric].split()
                x, y = [sorted(r[b]-r[a] for r in side)[math.ceil(.95*len(side))-1]
                        for side in arms]
                output.append(f"{(y-x)/1000:.3f}")
            out.writerow(output)
