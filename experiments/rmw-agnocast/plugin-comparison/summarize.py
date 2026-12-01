"""Summarize verified scan timings from run.py without pooling trials."""
import csv
from pathlib import Path
import statistics
import sys

root = Path(sys.argv[1])
prefix = sys.argv[2] if len(sys.argv) > 2 else ""
writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(["floats", "direction", "arm", "trial", "received", "median_us", "p95_us"])
for size in (1080, 65536):
    for direction in ("export", "import"):
        for arm in ("generic", "plugin", "gateway"):
            for trial in range(1, 4):
                directory = root / f"{prefix}{trial}-{arm}-{direction}-{size}"
                samples = [line.split() for line in (directory / "reader").read_text().splitlines()
                           if line.startswith("sample ")]
                if [int(row[1]) for row in samples] != list(range(72)):
                    raise ValueError(f"Incomplete delivery in {directory}")
                values = sorted(int(row[2]) / 1000 for row in samples[12:])
                writer.writerow([size, direction, arm, trial, len(samples),
                                 round(statistics.median(values), 3), values[56]])
