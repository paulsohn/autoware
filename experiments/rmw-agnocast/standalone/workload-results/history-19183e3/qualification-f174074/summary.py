"""Median of per-run summaries, retaining individual measurements alongside them."""
from collections import defaultdict
import csv
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parent
groups = defaultdict(list)
for path in sorted((root/"driver-data").glob("*.txt")):
    _, arm = path.stem.removeprefix("life-").split("-", 1)
    lines = path.read_text().splitlines()
    assert "END 0" in lines
    source = {}
    for line in lines:
        if line.startswith("DATA "):
            _, mode, count, *rest = line.split()
            fields = dict(x.split("=") for x in rest)
            source[mode] = fields
        elif line.startswith(("LIFE ", "STREAM ")):
            kind, *rest = line.split()
            fields = dict(x.split("=") for x in rest)
            metrics = ["create", "close"] if kind == "LIFE" else ["delivery"]
            row = [int(v) for key in metrics for v in fields[key].split(",")]
            row.append(int(fields["cpu"]))
            row.append(int(fields.get("used",fields.get("mean"))))
            groups[kind + fields["bytes"],arm].append(row)
    for mode, fields in source.items():
        if mode.startswith("source"):
            continue
        cpu = int(fields["cpu"])
        if mode.startswith("sink"):
            cpu += int(source["source"+mode[-1]]["cpu"])
        groups[mode,arm].append([*map(int,fields["delivery"].split(",")),cpu])

for name in ["host","sync","road"]:
    if not (root/(name+".csv")).exists():
        continue
    for row in csv.DictReader((root/(name+".csv")).open()):
        if name == "road":
            _,case,tag = row["run"].split("-")
            arm = tag[:-1]
            fields = ["total_p50_ms","total_p95_ms","cpu_s","peak_mib","view_p50_ms","copy_p50_ms"]
        else:
            case,arm = row["case"],row["arm"]
            if case == "paths":
                case += row["hz"]
            unit = "us" if name=="host" else "ms"
            fields = ["p50_"+unit,"p95_"+unit,"cpu_s"]
        groups[case,arm].append([float(row[k]) for k in fields])

for (case,arm), rows in sorted(groups.items()):
    print(case, arm, len(rows), *(round(median(column),4) for column in zip(*rows)))
