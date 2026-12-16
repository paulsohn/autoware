"""Compare matched group timestamps and separate intervals before computing percentiles."""
import csv
import json
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
root = Path.home() / "workspace/autoware-buffer-clean/build/early/generic"
labels = "wake prep publish view copy cloud cluster tracker post total".split()


def trace(p):
    def read(f):
        with (p / f).open() as stream:
            rows = list(csv.reader(stream))
        assert len(rows) == 285
        return {int(t): list(map(int, r)) for t, *r in rows}

    sent = read("edge-sent.csv")
    received = read("edge-received.csv")
    frames = json.loads((p / "result.json").read_text())["frames"]
    shift = int((p / "shift").read_text())
    assert len(sent) == 285 and sent.keys() == received.keys() == set(map(int, frames))
    assert [t-shift for t in sent] == [int(line.split()[0]) for line in plan]
    assert (p / "plan").read_text().splitlines() == plan
    check = p.with_suffix(".check").read_text()
    assert "MCAP 285 " in check and "CPU seconds" in check and "Traceback" not in check
    assert "Utilize advanced matching strategy" in (p / "graph.log").read_text()
    rows = []
    for t, (start, pub, end) in sent.items():
        view, copy, _ = received[t]
        cloud, _, _, cluster, _, track, _ = frames[str(t)]
        # Publish duration overlaps delivery. Start the view interval at publish entry.
        rows.append([start-t, pub-start, end-pub, view-pub, copy-view, cloud-copy,
                     cluster-cloud, track-cluster, track-pub, track-start])
    x = np.array(rows) / 1e6
    assert np.allclose(x[:, [1, 3, 4, 5, 6, 7]].sum(axis=1), x[:, -1])
    return x, sent


def save(name, header, rows):
    with (here / (name + ".csv")).open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(rows)


def p95(data):
    return np.percentile(data, 95, axis=0).round(4)


original = root / "integrated-6c36e37"
plan = (original / "cpp-coarse-base1/plan").read_text().splitlines()
runs = {name: trace(original / ("cpp-coarse-" + name))[0]
        for name in ("base1", "base2", "candidate1", "candidate2")}
base = (runs["base1"] + runs["base2"]) / 2
summary = []
tail = []
for name, x in runs.items():
    for label, part in [("all", x), ("first190", x[:190]), ("last95", x[190:])]:
        summary.append([name, label, *p95(part), int(sum(part[:, 1] > 5))])
    if name.startswith("candidate"):
        ids = x[:, -1].argsort()[-15:]
        delta = (x[ids] - base[ids]).mean(axis=0)
        tail.append([name, int(sum(x[ids, 1] > 5)), *delta.round(4),
                     p95(x[:, -1] - x[:, 1] + base[:, 1]),
                     p95(x[:, -1] - x[:, 3] + base[:, 3])])
save("original", "run part " + " ".join(labels) + " prep_over5", summary)
save("tail", "run prep_over5 " + " ".join(labels) + " replace_prep replace_view", tail)

if not sys.argv[1:]:
    sys.exit()
folder = root / here.name
controls = []
for arm in sys.argv[1:]:
    for trial in ("cold1", "warm1", "warm2", "cold2"):
        key = f"coarse-{arm}-{trial}"
        p = folder / ("cpp-coarse-" + arm + trial)
        x, sent = trace(p)
        mapped = (folder / (key + ".mapped")).read_text().split()
        src = {"base": "34573590EB9B33A337CB03B", "candidate": "497E2D4063FA0B7A9BA6D36"}[arm]
        assert mapped[:3] == [key, arm, src] and int(mapped[3]) >= 5
        log = p.with_suffix(".log").read_text()
        marks = [s for s in log.splitlines() if s.startswith("DRIVER ")]
        assert len(marks) == 2 and marks[0] == marks[1]
        assert marks[0].startswith(f"DRIVER {arm} {src} ")
        assert marks[0].endswith("deferred " + str(int(arm == "candidate")))
        assert arm == "base" or "Driver lacks deferred" not in log
        with (p / "source-observed.csv").open() as stream:
            samples = list(csv.DictReader(stream))
        assert [int(r["stamp"]) for r in samples[1:]] == list(sent)
        def change(field):
            return int(samples[-1][field]) - int(samples[0][field])
        io = np.diff([int(r["io_us"]) for r in samples])
        prep = x[:, 1]
        corr = np.corrcoef(io, prep)[0, 1] if io.std() else np.nan
        controls.append([arm, trial, src, mapped[3], round(change("read_bytes")/2**20, 2),
                         round(change("cpu")/1e6, 2), round(change("queued")/1e6, 2),
                         change("io_us"), change("memory_us"), change("scan"),
                         round(np.median(x[:, -1]), 3), *p95(x), p95(x[190:, 1]), int(sum(prep > 5)), round(corr, 3)])
save("controls", "arm trial srcversion processes read_mib source_cpu_ms queued_ms io_us memory_us scan total50 "
     + " ".join(labels) + " late_prep prep_over5 io_corr", controls)

# Sensitivity check only. Read accounting includes readahead and other files.
warm = {}
for arm in sys.argv[1:]:
    for trial in ("warm1", "warm2"):
        p = folder / ("cpp-coarse-" + arm + trial)
        x, sent = trace(p)
        with (p / "source-observed.csv").open() as stream:
            reads = np.diff([int(r["read_bytes"]) for r in csv.DictReader(stream)])
        warm[arm, trial] = (x, reads)
common = np.logical_and.reduce([reads == 0 for x, reads in warm.values()])
if common.any():
    save("shared-groups", "arm trial groups_with_reads common_groups prep95 view95 cluster95 post95 total95",
         [[arm, trial, int(sum(reads > 0)), int(sum(common)), *p95(x[common][:, [1, 3, 6, 8, 9]])]
          for (arm, trial), (x, reads) in warm.items()])
