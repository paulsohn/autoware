"""Verify matched runs, then summarize per-launch percentiles and paired ratios."""
from collections import defaultdict
import csv
from pathlib import Path
from statistics import median
import sys

arms = ("base", "route", "native", "previous", "cyclone", "zenoh")
planning = ("path-512-10", "path-512-50", "pathShort-512-50",
            "lane-128-50", "lane-512-50", "trajectory-128-50", "trajectory-512-50")
controls = ("scalar-8-50", "imu-0-50", "image-4194304-50")
smoke, root = map(Path, sys.argv[1:])
repeat = root.name.startswith("routing-controls-")
rounds = 12 if repeat else 6
if repeat:
    arms = ("base", "route")
    planning = ("pathShort-512-50",)
    controls = ("scalar-8-50", "imu-0-50")
for folder in (smoke, root):
    assert (folder / "status").read_text().strip() == "passed"
for name in ("image", "inputs"):
    assert (smoke / name).read_bytes() == (root / name).read_bytes()

samples = defaultdict(dict)
for arm in arms:
    route = arm in ("route", "native", "previous")
    local = arm in ("route", "base")
    folder = smoke / f"0-{arm}"
    assert (folder / "passed").exists()
    if local:
        assert f"unrelated_shared={int(route)}" in (folder / "pathFault-64-50.log").read_text()
    for case in planning + (("pathFault-64-50",) if local else ()):
        fault = "Fault" in case
        lines = (folder / f"{case}.identity").read_text().splitlines()
        assert len(lines) == 12
        for i, line in enumerate(lines):
            frame, shared, equal, total, expected = map(int, line.split())
            direct = route and (not fault or i % 8 in (0, 5, 7))
            assert frame == i and shared == expected == direct
            n = int(case.split("-")[1])
            if fault:
                n = {3: 0, 6: 0, 7: 1}.get(i % 8, n)
            fields = 3 if case.startswith("trajectory") else (5 + n if case.startswith("lane") else 3 + n)
            assert total == fields
            if direct:
                assert equal == total
            elif n:
                assert equal == 0

    cases = planning + controls + (("imageView-4194304-50",) if local and not repeat else ())
    for run in range(1, rounds + 1):
        folder = root / f"{run}-{arm}"
        assert (folder / "passed").exists()
        with (folder / "cpu.csv").open() as stream:
            cpu = list(csv.reader(stream))
        assert sorted(row[0] for row in cpu) == sorted(cases)
        for case, user, system in cpu:
            with (folder / f"{case}.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            assert len(rows) == 60
            same = sum(int(row["same"]) for row in rows)
            if case in planning:
                assert same == 60 * route
            if case.startswith("imageView"):
                assert all(int(row["same"]) for row in rows[1:])
            samples[case, "shared_frames", "count", arm][run] = same
            samples[case, "child_cpu_ms", "sum", arm][run] = (float(user) + float(system)) * 1000
            metrics = ["prepare", "delivery", "total"]
            if local and case in planning:
                metrics += ["publish", "admission", "dispatch"]
            for metric in metrics:
                values = sorted(int(row[metric]) / 1000 for row in rows[10:])
                assert values[0] >= 0
                samples[case, metric, "median", arm][run] = median(values)
                samples[case, metric, "p95", arm][run] = values[47]

out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["case", "metric", "stat", "arm", "median_of_runs", "vs_base",
              "vs_native", "vs_previous", "wins_vs_base", *(f"r{i}" for i in range(1, rounds + 1))])
for (case, metric, stat, arm), values in sorted(samples.items()):
    def ratio(ref):
        other = samples.get((case, metric, stat, ref))
        if not other or not all(other.values()) or stat == "count":
            return ""
        return round(median(x / other[i] for i, x in values.items()), 4)

    ref = samples[case, metric, stat, "base"]
    wins = sum(x < ref[i] for i, x in values.items()) if stat != "count" else ""
    out.writerow([case, metric, stat, arm, round(median(values.values()), 4),
                  ratio("base"), ratio("native"), ratio("previous"), wins,
                  *(round(x, 4) for x in values.values())])
