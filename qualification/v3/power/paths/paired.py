"""Compare matching positions in adjacent four-frame blocks within one writer."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
assert (root / "status").read_text().strip() == "passed"
spans = dict(sender=("publish", "sent"), delivery=("publish", "arrived"),
             dispatch=("admitted", "arrived"), total=("start", "arrived"))
writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(["executor", "gap", "metric", "round", "original", "layout", "paired_delta"])
for executor in ("cie", "events"):
    for gap in (5, 35):
        pairs = {metric: [] for metric in spans}
        for number in range(1, 13):
            with (root / str(number) / f"agno-{executor}-layout.csv").open() as stream:
                frames = [{k: int(v) for k, v in r.items()} for r in csv.DictReader(stream)]
            assert len(frames) == 60
            flip = bool(((number - 1) // 2) % 2)
            ordered = []
            for start in range(8, 56, 8):
                for i in range(start, start + 4):
                    a, b = frames[i], frames[i + 4]
                    assert a["gap"] == b["gap"]
                    if a["gap"] == gap:
                        first_optimized = bool(((i // 4 + 1) // 2) % 2) != flip
                        ordered.append((b, a) if first_optimized else (a, b))
            assert len(ordered) == 12
            for metric, (begin, end) in spans.items():
                samples = [(a[end] - a[begin], b[end] - b[begin]) for a, b in ordered]
                values = [median(x for x, y in samples), median(y for x, y in samples),
                          median(y - x for x, y in samples)]
                row = [v / 1000 for v in values]
                pairs[metric].append(row)
                writer.writerow([executor, gap, metric, number, *row])
        for metric, rows in pairs.items():
            print(executor, gap, metric, *(f"{median(c):.2f}" for c in zip(*rows)),
                  sum(r[2] < 0 for r in rows), "/12 lower", file=sys.stderr)
