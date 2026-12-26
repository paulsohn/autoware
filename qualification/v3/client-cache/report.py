"""Reduce paired Path launches using the same central 48 frames as the Path study."""
import csv
from pathlib import Path
from statistics import median
import sys

directory = Path(sys.argv[1])
writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(["round", "network", "executor", "arm", "gap_ms", "delivery_us",
                 "delivery_p95_us", "total_us", "total_p95_us", "max_jitter_us"])
for run in sorted(directory.iterdir(), key=lambda item: int(item.name)):
    files = sorted(run.glob("*.csv"))
    assert len(files) == (2 if directory.name == "repeat" else 12)
    for path in files:
        net, executor, arm = path.stem.split("-")
        with path.open() as stream:
            samples = [{k: int(v) for k, v in row.items()} for row in csv.DictReader(stream)]
        assert len(samples) == 60
        for gap in (5, 35):
            indices = [i for i in range(8, 56) if samples[i]["gap"] == gap]
            assert len(indices) == 24
            jitter = max(abs((samples[i]["start"] - samples[i - 1]["start"]) / 1000
                             - 1000 * gap) for i in indices)
            metrics = []
            for start in ("publish", "start"):
                us = sorted((samples[i]["arrived"] - samples[i][start]) / 1000 for i in indices)
                assert min(us) >= 0
                metrics.extend((round(median(us), 4), us[22]))
            writer.writerow([run.name, net, executor, arm, gap, *metrics, round(jitter, 3)])
