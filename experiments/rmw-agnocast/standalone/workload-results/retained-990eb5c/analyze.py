"""Compare approved launches from the four-stack laptop replay. Python 3.10+."""
import csv
import itertools
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys

source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent / "four-stack-990eb5c"
results = defaultdict(lambda: defaultdict(list))
stacks = ("native", "cpp", "cyclone", "zenoh")


def read(name):
    with (source / (name + ".csv")).open() as f:
        yield from csv.DictReader(f)


def add(case, metric, unit, stack, value):
    assert stack in stacks and float(value) > 0
    results[case, metric, unit][stack].append(float(value))


for r in read("small"):
    stack = r["stack"]
    if stack in ("cpu", "view", "loan"):
        continue  # Separate build, no simultaneous network or native control.
    assert int(r["verified"]) == 60
    case = r["case"] + "-" + r["hz"]
    for p in ("p50", "p95"):
        add(case, p, "us", stack, r[p + "_us"])
    if r["case"] != "branched-tap":  # same processes as the sink
        add(case, "cpu", "s", stack, r["cpu_s"])
        add(case, "largest_child", "MiB", stack, r["max_child_mib"])

for r in read("sync"):
    if r["case"] == "overflow":
        continue  # Different surviving groups.
    assert r["clouds"] == r["paired"] == r["metadata"] == r["expected"]
    for p in ("p50", "p95"):
        add(r["case"], p, "ms", r["stack"], r[p + "_ms"])
    add(r["case"], "cpu", "s", r["stack"], r["graph_cpu_s"])

for r in read("road"):
    if r["checked"] != "1":
        continue
    stack, grid, trial = r["run"].split("-")
    assert r["sent"] == r["received"] == r["recorded"] == r["tracked"] == "285"
    for stage in ("view", "copy", "tracker", "total"):
        for p in ("p50", "p95"):
            add(grid + "-" + stage, p, "ms", stack, r[stage + "_" + p + "_ms"])
    add(grid, "cpu", "s", stack, r["cpu_s"])
    add(grid, "peak", "MiB", stack, r["peak_mib"])


def retained(native, rmw, control):
    return 100 * (control - rmw) / (control - native)


def compare(case, metric, unit, arms, control):
    a, b, c = (arms[s] for s in ("native", "cpp", control))
    assert min(len(a), len(b)) >= 2
    n, r = median(a), median(b)
    row = dict(case=case, metric=metric, unit=unit, control=control,
               n_native=len(a), n_rmw=len(b), n_control=len(c),
               native=n, rmw=r, rmw_over_native=r/n, rmw_minus_native=r-n)
    if not c:
        assert control == "cyclone" and case.split("-")[0] in ("coarse", "fine")
        return dict(row, status="delivery_failed")
    v = median(c)
    gain = 100 * (v-n) / v
    row.update(reference=v, rmw_minus_control=r-v, native_saving_pct=gain,
               rmw_saving_pct=100*(v-r)/v)
    if metric not in ("p50", "p95"):
        return dict(row, status="resource")
    if gain <= 0:
        return dict(row, status="no_native_lead")
    if gain < 20:
        return dict(row, status="small_lead")
    if min(c) <= max(a):
        return dict(row, status="overlapping_launches")
    # Diagnostic envelope across all possible single-launch choices, not a CI.
    values = [retained(*t) for t in itertools.product(a, b, c)]
    return dict(row, status="eligible", retained_pct=retained(n, r, v),
                low_pct=min(values), high_pct=max(values))


rows = [compare(*key, arms, control) for key, arms in sorted(results.items())
        for control in ("cyclone", "zenoh")]
fields = list(dict.fromkeys(k for row in rows for k in row))
with open("comparison.csv", "w") as f:
    writer = csv.DictWriter(f, fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()})

# Keep an independent sensitivity check for the fine-grid follow-up.
# Only round 1 passed for all three stacks within the planned rounds.
fine = {r["run"]: r for r in read("road") if r["checked"] == "1" and "-fine-" in r["run"]}
assert set(fine) == {"cpp-fine-1", "cpp-fine-2", "cpp-fine-3", "native-fine-1",
                     "native-fine-3", "zenoh-fine-1", "zenoh-fine-2"}
for stage in ("view", "copy"):
    for p in ("p50", "p95"):
        key = f"{stage}_{p}_ms"
        values = [float(fine[f"{s}-fine-1"][key]) for s in ("native", "cpp", "zenoh")]
        print("fine round 1", key, round(retained(*values), 2))

# One sink per graph and frequency. Never weight a duplicated observation.
for control in ("cyclone", "zenoh"):
    for metric in ("p50", "p95"):
        group = [r for r in rows if r["control"] == control and r["metric"] == metric
                 and r["unit"] == "us" and "tap" not in r["case"]]
        assert len(group) == 6 and all(r["status"] == "eligible" for r in group)
        weighted = 100 * sum(-r["rmw_minus_control"] for r in group) / sum(
            r["reference"] - r["native"] for r in group)
        print(control, metric, "gap weighted", round(weighted, 2),
              "at least 90%", sum(r["retained_pct"] >= 90 for r in group), "of 6")
