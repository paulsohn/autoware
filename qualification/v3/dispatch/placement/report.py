"""Validate Path placement runs and archive one row per launch and admission owner."""
import csv
import math
import sys
from pathlib import Path
from statistics import median

spans = dict(delivery="publish arrived", prep="start publish", pre_send="publish sent",
             admission="sent admitted", dispatch="admitted arrived", total="start arrived",
             poll="sent polled", receive="polled entered", queue="entered admitted",
             resume="admitted returned", selection="returned take", callback="take arrived")
header = "series round executor arm executor_cpu worker_cpu owner frames".split()
for name in spans:
    header.extend([name, name + "_p95"])


def summarize(writer, series, i, path):
    executor, arm, _ = path.stem.split("-")
    with path.open() as f:
        rows = [{k: v if k == "owner" else int(v) for k, v in row.items()}
                for row in csv.DictReader(f)]
    assert len(rows) == 60
    (layout,) = {(r["executor_cpu"], r["worker_cpu"]) for r in rows}
    local = i in (1, 4, 5, 8)
    cores = (5, 6) if local else (11, 12)
    if i in (3, 4, 5, 6):
        cores = cores[::-1]
    assert layout == (cores if series == "split" else (cores[0], cores[0]))
    assert all(row["owner"] == "unknown" for row in rows) == (series in ("fixed", "mirror"))
    if series not in ("fixed", "mirror"):
        assert all(bool(r["returned"]) == (executor == "cie") for r in rows)
        if executor == "events":
            assert all(r["owner"] == "worker" for r in rows)
    for owner in ("all", "worker", "executor"):
        group = [r for r in rows[10:] if owner in ("all", r["owner"])]
        if not group:
            continue
        values = []
        for pair in spans.values():
            start, end = pair.split()
            times = sorted(r[end]-r[start] for r in group if r[start] and r[end])
            if times:
                assert len(times) == len(group) and times[0] >= 0
                values.extend(f"{v/1000:.3f}" for v in
                              (median(times), times[math.ceil(.95*len(times))-1]))
            else:
                values.extend(["", ""])
        writer.writerow([series, i, executor, arm, *layout, owner, len(group), *values])


def collect(writer, smoke, root):
    series = root.name.split("-")[1]
    assert series in ("fixed", "mirror", "split", "together")
    for folder in (smoke, root):
        assert (folder/"status").read_text().strip() == "passed"
    for name in ("inputs", "image"):
        assert (root/name).read_bytes() == (smoke/name).read_bytes()
    assert (smoke/"1-agno/passed").exists()
    for i in range(1, 9):
        folder = root/f"{i}-agno"
        assert (folder/"passed").exists()
        assert len(list(folder.glob("*.csv"))) == 7
        for path in sorted(folder.glob("*.csv")):
            summarize(writer, series, i, path)


if __name__ == "__main__":
    dirs = list(map(Path, sys.argv[1:]))
    assert dirs and not len(dirs) % 2
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(header)
    for smoke, root in zip(dirs[::2], dirs[1::2]):
        collect(writer, smoke, root)
