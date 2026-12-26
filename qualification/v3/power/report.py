"""Summarize 50 Hz Path measurements under temporary frequency or idle policies."""
import csv
import json
import math
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
spans = dict(prep="start publish", pre_send="publish sent", admission="sent admitted",
             dispatch="admitted arrived", delivery="publish arrived", total="start arrived",
             worker_wake="sent poll", resume="admitted resume")
fields = ["phase", "round", "kind", "arm", "gap_ms", "frames", "workers", "max_jitter_us",
          "tx_ratio", "rx_ratio"]
for key in spans:
    fields += [key, key + "_p95"]
for role in ("publisher", "executor", "worker"):
    fields.extend(role+"_"+k for k in ("before_khz", "after_khz", "c3_entries", "c3_pct", "c2_pct"))
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(fields)


def power(path, phase):
    start, end = json.loads(path.with_suffix(".json").read_text())
    values = []
    for cpu in ("4", "5", "6"):
        a, b = start[cpu], end[cpu]
        elapsed = (b["clock"] - a["clock"])/1000
        idle = [v["idle"]["state3"] for v in (a, b)]
        entries = idle[1]["usage"] - idle[0]["usage"]
        residency = idle[1]["time"] - idle[0]["time"]
        assert elapsed > 0 and min(residency, entries) >= 0
        if phase == "shallow":
            assert entries == residency == 0, (path, cpu, entries, residency)
        c2 = b["idle"]["state2"]["time"] - a["idle"]["state2"]["time"]
        assert c2 >= 0
        values.extend([a["khz"], b["khz"], entries, f"{100*residency/elapsed:.2f}", f"{100*c2/elapsed:.2f}"])
    return values


def collect(phase, i, kind, arm):
    path = root/phase/str(i)/f"{kind}-{arm}.csv"
    with path.open() as f:
        rows = [{k: (int(v) if k != "owner" else v) for k, v in row.items()}
                for row in csv.DictReader(f)]
    assert len(rows) == 60
    for j in range(8, 56):
        row = rows[j]
        row["jitter"] = abs((row["start"] - rows[j-1]["start"])/1000 - row["gap"]*1000)
    for gap in ([5, 35] if kind == "gaps" else [20]):
        group = [r for r in rows[8:56] if r["gap"] == gap]
        assert len(group) == (48 if gap == 20 else 24)
        values = [phase, i, kind, arm, gap, len(group),
                  sum(r["owner"] == "worker" for r in group) if kind == "split" else "",
                  f"{max(r['jitter'] for r in group):.3f}"]
        for cpu in ("tx", "rx"):
            assert all(r[cpu+"_m"] > 0 for r in group)
            values.append(f"{median(r[cpu+'_a']/r[cpu+'_m'] for r in group):.5f}")
        for span in spans.values():
            a, b = span.split()
            times = sorted((r[b]-r[a])/1000 for r in group if r[b] and r[a])
            if times:
                assert len(times) == len(group) and times[0] >= 0
                values.extend([f"{median(times):.3f}", f"{times[math.ceil(.95*len(times))-1]:.3f}"])
            else:
                values.extend(["", ""])
        out.writerow(values + power(path, phase))


if sys.argv[2:] == ["--idle"]:
    control = root/"idle-smoke"
    series = (("shallow", range(1, 9)), ("recovered", range(1, 5)))
    assert (root/"idle-restored").exists()
    previous = root/"restored-auto"
    assert (previous/"status").read_text().strip() == "passed"
    assert (previous/"image").read_bytes() == (control/"image").read_bytes()
    # Runner checks changed between campaigns. Compare all other inputs.
    assert (previous/"inputs").read_bytes().splitlines()[1:] == (control/"inputs").read_bytes().splitlines()[1:]
elif len(sys.argv) == 2:
    control = root/"smoke"
    series = (("auto", range(1, 5)), ("limited", range(1, 9)), ("restored-auto", range(5, 9)))
else:
    sys.exit("usage: report.py DIRECTORY [--idle]")

assert (control/"status").read_text().strip() == "passed"
for phase, rounds in series:
    folder = root/phase
    assert (folder/"status").read_text().strip() == "passed"
    for name in ("image", "inputs"):
        assert (folder/name).read_bytes() == (control/name).read_bytes()
    for i in rounds:
        assert (folder/str(i)/"passed").exists()
        for kind in ("cie", "split", "events", "gaps"):
            for arm in ("base", "wake"):
                collect(phase, i, kind, arm)
