"""Examine wait returns with and without a single readable notification."""
import csv
from pathlib import Path
from statistics import median
import sys

smoke, root = map(Path, sys.argv[1:])
for folder in (smoke, root):
    assert (folder/"status").read_text().strip() == "passed"
for name in ("image", "inputs"):
    assert (smoke/name).read_bytes() == (root/name).read_bytes()
w = csv.writer(sys.stdout, lineterminator="\n")
w.writerow(["message", "round", "signal_only", "defer", "reuse", "count",
            "poll_to_return", "resume", "dispatch", "delivery"])
for kind in ("imu", "path"):
    for i in range(1, 7):
        folder = root/f"{i}-agno"
        assert (folder/"passed").exists()
        with (folder/f"cie-signal-{kind}.csv").open() as f:
            rows = [{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
        assert len(rows)==60
        for index, row in enumerate(rows):
            assert row["mode"] == (0,1,3,2,2,3,1,0)[index % 8]
        for signal in (0, 1):
            for mode in range(4):
                group = [r for r in rows[8:56] if r["mode"] == mode and r["signal_only"] == signal]
                assert all(r["sent"] <= r["polled"] <= r["wake"] for r in group)
                spans = (("polled","wake"),("admitted","wake"),("admitted","arrived"),("publish","arrived"))
                w.writerow([kind,i,signal,mode & 1,mode >> 1,len(group),
                            *(f"{median(r[b]-r[a] for r in group)/1000:.3f}" if group else ""
                              for a,b in spans)])
