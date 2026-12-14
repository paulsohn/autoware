"""Compare complete and incomplete road runs without dropping missing stages."""
import csv
import json
from pathlib import Path
import re
import sys

import numpy as np


def read_edges(path):
    with path.open() as f:
        rows = [list(map(int, row)) for row in csv.reader(f)]
    result = {stamp: times for stamp, *times in rows}
    if len(result) != len(rows):
        raise ValueError(f"duplicate stamp in {path}")
    return result


def summarize(path):
    sent = read_edges(path / "edge-sent.csv")
    received = read_edges(path / "edge-received.csv")
    data = json.loads((path / "result.json").read_text())
    check = path.with_suffix(".check").read_text()
    recorded = re.search(r"MCAP (\d+) (\d+)", check)
    frames = {int(k): v for k, v in data["frames"].items()}
    if len(sent) != 285 or not received.keys() <= sent.keys() or not frames.keys() <= received.keys():
        raise ValueError(path)
    tracked = {k: v[5] for k, v in frames.items() if len(v) == 7}
    ok = "CPU seconds" in check and "Traceback" not in check
    result = dict(run=path.name, checked=int(ok), sent=len(sent), received=len(received),
                  recorded=int(recorded[1]) if recorded else "", tracked=len(tracked),
                  cpu_s=round(data["cpu_us"]/1e6, 3), peak_mib=round(data["peak_bytes"]/2**20))
    stages = {
        "prep": [publish-start for start, publish, _ in sent.values()],
        "view": [r[0]-sent[k][1] for k, r in received.items()],
        "copy": [r[1]-sent[k][1] for k, r in received.items()],
        "tracker": [t-sent[k][1] for k, t in tracked.items()],
        "total": [t-sent[k][0] for k, t in tracked.items()],
    }
    for stage, values in stages.items():
        if not values or min(values) <= 0:
            raise ValueError((path, stage))
        for p in (50, 95):
            result[f"{stage}_p{p}_ms"] = round(np.percentile(values, p)/1e6, 3)
    return result


if __name__ == "__main__":
    rows = [summarize(Path(arg)) for arg in sys.argv[1:]]
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
