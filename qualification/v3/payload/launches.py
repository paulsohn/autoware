"""Audit and preserve launch statistics for a completed host campaign."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
if (root / "status").read_text().strip() != "passed":
    raise ValueError("incomplete campaign")
writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(["round", "stack", "case", "user_s", "system_s", "same_storage",
                 "delivery_median_us", "delivery_p95_us", "total_median_us", "total_p95_us"])
for block in (root / "plan").read_text().splitlines():
    run, arm = block.split()
    folder = root / f"{run}-{arm}"
    if not (folder / "passed").exists():
        raise ValueError(folder)
    data = folder / "data"
    with (data / "cpu.csv").open() as stream:
        times = list(csv.reader(stream))
    files = {p.stem for p in data.glob("*.csv") if p.name != "cpu.csv"}
    if len(times) != len(files) or {r[0] for r in times} != files:
        raise ValueError(f"CPU records do not match payloads in {folder}")
    for case, user, system in times:
        with (data / f"{case}.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        if [int(r["frame"]) for r in rows] != list(range(60)):
            raise ValueError((folder, case))
        values = []
        for metric in ("delivery_ns", "total_ns"):
            samples = sorted(int(r[metric]) / 1000 for r in rows[10:])
            values.extend((round(median(samples), 4), samples[47]))
        same = sum(int(r["same_storage"]) for r in rows)
        writer.writerow([run, arm, case, round(float(user), 6), round(float(system), 6),
                         same, *values])
