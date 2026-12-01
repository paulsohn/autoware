"""Validate both workers and summarize the balanced, uninstrumented export trials."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
label = sys.argv[2]
table = csv.writer(sys.stdout, lineterminator="\n")
table.writerow(["ranges","trial","destination","received","median_us","p95_us"])
for size in (1080, 65536):
    for trial in range(1, 5):
        for arm in ("python", "cpp"):
            path = root / f"{label}-{arm}-{trial}-gateway-export-{size}"
            rows = [line.split() for line in (path/"reader").read_text().splitlines()
                    if line.startswith("sample ")]
            assert [int(row[1]) for row in rows] == list(range(72)), path
            log = (path/"bridge").read_text()
            for marker in ("destination demand=1", "export overwritten=0", "stats role=source samples=72",
                           "cpp destination samples=72" if arm=="cpp" else "stats role=destination samples=72"):
                assert marker in log, (path,marker)
            timings = sorted(int(row[2])/1000 for row in rows[12:])
            table.writerow([size,trial,arm,len(rows),round(median(timings), 3),timings[56]])
