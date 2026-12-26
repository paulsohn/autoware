"""Write one CSV of per-launch medians, p95s and matched preparation contrasts."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
from statistics import median
import sys

arms = ("base", "route", "native", "trace", "stage", "skip", "worker", "direct", "single")
controls = ("imu-9", "scalar-8", "path-512")
lengths = tuple(f"imu-{n}" for n in (9, 0, 15, 16, 80, 4096))
measurements = defaultdict(dict)
counts = Counter()


def intervals(row):
    spans = dict(borrow="start borrowed", fill="borrowed publish", prep="start publish",
                 delivery="publish arrival", total="start arrival", pub_call="publish done")
    if row["sent"]:
        spans.update(to_stamp="start sent", pre_send="publish sent", admission="sent admitted", dispatch="admitted arrival")
    if "poll" in row:
        spans.update(enter="start entry", construct="entry initialized", book="initialized inserted",
                     exit="inserted borrowed", notify="signal notified", resume="admitted waited",
                     select="waited take", take="take taken", callback="taken arrival",
                     queue="admit admitted")
        if row["sent"] <= row["poll"] <= row["admit"]:
            spans.update(wake="sent poll", acquire="poll admit")
    if "sending" in row:
        spans.update(to_ipc="publish sending", ipc_call="sending published", wake_ipc="sending epoll",
                     receive_setup="epoll receiving", receive_map="receiving mapped",
                     after_map="mapped arrival")
    if "owned" in row:
        spans.update(allocate="allocating storage", control="storage control", wrap="mapped admit",
                     wait_set="waited wait_set", guards="wait_set search", search="search selected",
                     execute="selected execute", loan_check="execute before", rcl_take="before take",
                     return_rcl="taken after", owner="after owned", handler="owned arrival")
    for label, pair in spans.items():
        a, b = pair.split()
        assert row[b] >= row[a], (label, row)
        yield label, (row[b]-row[a])/1000


def record(case, arm, run, rows, tails=False):
    values = defaultdict(list)
    for row in rows:
        for label, value in intervals(row):
            values[label].append(value)
    for label, data in values.items():
        measurements[case, arm, label][run] = median(data)
        if tails and label in ("prep", "delivery", "total", "dispatch", "wake_ipc", "after_map"):
            assert len(data) == 50
            measurements[case, arm, label+"_p95"][run] = sorted(data)[47]


def alternate(case, run, rows):
    # Drop two warm-up triplets. Each remaining policy occupies each position six times.
    groups = [{row["policy"]: row for row in rows[i:i+3]} for i in range(6, 60, 3)]
    for p, name in enumerate(("local", "shared", "unscoped")):
        record(case, name, run, [g[p] for g in groups])
    for p, name in ((0, "shared-local"), (2, "shared-unscoped")):
        values = defaultdict(list)
        for group in groups:
            ref = dict(intervals(group[p]))
            for metric, value in intervals(group[1]):
                if metric in ref:
                    values[metric].append(value-ref[metric])
        for metric in ("borrow", "construct", "book", "fill", "prep", "pre_send", "to_stamp", "total", "delivery"):
            measurements[case, name, metric][run] = median(values[metric])


def analyze(smoke, root, variants):
    for folder in (smoke, root):
        assert (folder/"status").read_text().strip() == "passed"
    for name in ("image", "inputs"):
        assert (smoke/name).read_bytes() == (root/name).read_bytes()
    for arm in variants:
        cases = controls
        if arm in ("base", "route", "native", "trace"):
            cases = lengths + controls[1:]
        elif arm in ("stage", "skip", "alternate"):
            cases = lengths
        for run in range(1, 7):
            folder = root/f"{run}-{arm}"
            assert (smoke/f"0-{arm}"/"passed").exists() and (folder/"passed").exists()
            assert {p.stem for p in folder.glob("*-*.csv")} == set(cases)
            for case in cases:
                with (folder/f"{case}.csv").open() as f:
                    rows = [{k: int(v) for k,v in row.items()} for row in csv.DictReader(f)]
                assert len(rows) == 60
                if case in lengths:
                    assert all(r["inline"] == (int(case[4:]) <= 15) for r in rows)
                if arm == "alternate":
                    alternate(case, run, rows)
                    continue
                valid = rows[10:]
                record(case, arm, run, valid, True)
                if "owner" in valid[0]:
                    for r in valid:
                        route = r["route"]
                        same = r["owner"] == r["executor"]
                        if arm == "direct":
                            assert same and route == 3
                        if arm == "worker":
                            assert not same and route == 1
                        counts[case, arm, route, same] += 1
                    if arm in ("trace", "cpp", "single") and case in controls:
                        for same, label in ((True, "-self"), (False, "-handoff")):
                            selected = [r for r in valid if (r["owner"] == r["executor"]) == same]
                            measurements[case, arm+label, "frames"][run] = len(selected)
                            if len(selected) >= 5:
                                record(case, arm+label, run, selected)


if __name__ == "__main__":
    compact = "--compact" in sys.argv
    if compact:
        sys.argv.remove("--compact")
    analyze(*map(Path, sys.argv[1:3]), arms)
    if len(sys.argv) > 3:
        analyze(*map(Path, sys.argv[3:5]), ("client", "cpp", "alternate"))
    for key, count in sorted(counts.items()):
        print(*key, count, file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if compact:
        metrics = list(dict.fromkeys(k[2] for k in measurements))
        writer.writerow(["case", "arm", *metrics])
        for case, arm in sorted({key[:2] for key in measurements}):
            def estimate(metric):
                samples = measurements.get((case, arm, metric))
                return f"{median(samples.values()):.3f}" if samples else ""
            writer.writerow([case, arm, *(estimate(m) for m in metrics)])
        sys.exit(0)
    writer.writerow(["case", "arm", "metric", "median", *(f"r{i}" for i in range(1, 7))])
    for key, values in sorted(measurements.items()):
        writer.writerow([*key, f"{median(values.values()):.3f}",
                         *(f"{values[i]:.3f}" if i in values else "" for i in range(1, 7))])
