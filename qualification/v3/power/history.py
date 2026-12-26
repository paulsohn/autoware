"""Check the influence of the previous interval on the adopted receiver."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
pairs = [(prev, current) for prev in (5, 35) for current in (5, 35)]
print("phase,previous_ms,current_ms,launches,prep_us,admission_us,delivery_us")
for phase, count in (("auto", 4), ("limited", 8), ("restored-auto", 4), ("shallow", 8), ("recovered", 4)):
    assert (root/phase/"status").read_text().strip() == "passed"
    samples = {pair: [] for pair in pairs}
    for path in (root/phase).glob("*/gaps-wake.csv"):
        with path.open() as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 60
        groups = {pair: [] for pair in pairs}
        for i in range(8, 56):
            pair = int(rows[i-1]["gap"]), int(rows[i]["gap"])
            groups[pair].append(rows[i])
        for pair, group in groups.items():
            assert len(group) == 12
            spans = (("start", "publish"), ("sent", "admitted"), ("publish", "arrived"))
            samples[pair].append([median(int(r[b])-int(r[a]) for r in group)/1000 for a,b in spans])
    for (prev, current), launches in samples.items():
        assert len(launches) == count
        print(phase, prev, current, count, *(f"{median(v):.2f}" for v in zip(*launches)), sep=",")
