"""Within-launch comparisons of the admission winner on the traced CIE path."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])/"transport-measure"
assert (root/"status").read_text().strip() == "passed"
keys = dict(wake="sending wake", after_map="mapped arrived", to_queue="mapped admitted",
            resume="admitted returned", select="returned take", take="take taken",
            handler="taken arrived", delivery="publish arrived")
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["round", "gap", "owner", "frames", *keys])
for i in range(1, 13):
    with (root/str(i)/"cie-trace.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 60
    for gap in ("5", "35"):
        for owner in ("worker", "executor"):
            block = [r for r in rows[8:56] if r["gap"] == gap and r["owner"] == owner]
            values = []
            for span in keys.values():
                a, b = span.split()
                values.append(f"{median(int(r[b])-int(r[a]) for r in block)/1000:.3f}" if block else "")
            out.writerow([i, gap, owner, len(block), *values])
