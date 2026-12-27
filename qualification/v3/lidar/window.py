"""Reapply the earlier nominal measurement window to the new fixture."""
import csv
import json
from pathlib import Path
from statistics import median, quantiles

from matrix import ARMS, rows, require

original = Path("road/p5").resolve().parent / "measure"
out = []
for k in range(6):
    baseline = original / f"{k}-sync-nominal"
    log = (baseline / "p5.log").read_text()
    for label in ("crop", "sync"):
        require(label + "_input views=0 copies=60" in log, baseline)
    for arm in ARMS:
        metrics = json.loads((baseline / arm / "result.json").read_text())["metrics"]
        n, p50, p95 = metrics["full"]
        require(n == 11, arm)
        out.append(("previous", k, arm, "nominal", "cpu_ready", n, p50/1000, p95/1000))
    for folder in sorted(Path(f"measure/{k}-separate").glob("*")):
        if not (folder / "result.json").is_file():
            continue
        arm, mode = folder.name.split("-")
        samples = rows(folder, "sink")[2:24:2]
        require(len(samples) == 11, folder)
        for column, kind in enumerate(("readable", "cpu_ready"), start=1):
            times = [r[column]/1e6 for r in samples]
            out.append(("current", k, arm, mode, kind, len(times), median(times),
                        quantiles(times, n=100, method="inclusive")[94]))
require(len(out) == 156, len(out))
with Path("report/short.csv").open("w") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(("fixture", "round", "arm", "mode", "stage", "n", "p50", "p95"))
    for *key, p50, p95 in out:
        writer.writerow([*key, round(p50, 6), round(p95, 6)])
