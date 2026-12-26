"""Compare adjacent launches or balanced blocks within one receiver."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys

order = (0, 1, 3, 2, 2, 3, 1, 0)
results = defaultdict(list)


def intervals(row, executor, net):
    spans = dict(delivery="publish arrived", total="start arrived")
    if net == "agno":
        spans.update(dispatch="admitted arrived", admission="sent admitted")
    if "take" in row:
        spans.update(pre_rcl="execute enter",
                     rcl_take="enter take", execution="execute take", take="take taken",
                     callback="taken arrived")
    if "take" in row and executor == "cie":
        spans.update(wait_take="wake take", rcl_filter="wake filtered", release="filtered waited",
                     guards="waited search", selection="search execute")
    if "take" in row and net == "agno":
        spans.update(claim="admitted execute")
        if executor == "cie":
            spans.update(resume="admitted wake")
    for name, pair in spans.items():
        a, b = pair.split()
        assert 0 < row[a] <= row[b]
        yield name, (row[b]-row[a])/1000


def load(path, executor, net):
    with path.open() as f:
        rows = [dict(intervals({k: int(v) for k, v in r.items()}, executor, net))
                for r in csv.DictReader(f)]
    assert len(rows) == 60
    return rows


def pair(key, base, candidate):
    for metric in base[0]:
        a, b = (sorted(row[metric] for row in arm[10:]) for arm in (base, candidate))
        results[key+(metric,)].append((median(a), median(b), median(b)-median(a)))
        if metric in ('delivery','total','resume','wait_take','dispatch','claim','execution'):
            results[key+(metric+'_p95',)].append((a[47], b[47], b[47]-a[47]))


def within(key, rows):
    # Six complete cycles. Hold the other factor fixed in each comparison.
    for bit, factor in ((1, "guard"), (2, "name")):
        if bit == 1 and key[1] == "events":
            continue
        for metric in rows[0]:
            a, b, diffs = [], [], []
            for start in range(8, 56, 8):
                by_policy = defaultdict(list)
                for policy, row in zip(order, rows[start:start+8]):
                    by_policy[policy].append(row[metric])
                for policy in (0, 3 ^ bit):
                    a.extend(by_policy[policy])
                    b.extend(by_policy[policy | bit])
                    diffs.extend(y-x for x, y in zip(by_policy[policy], by_policy[policy | bit]))
            results[(factor,)+key+(metric,)].append((median(a), median(b), median(diffs)))


def collect(smoke, root):
    series = root.name.split("-")[1]
    arm = "clean" if series == "confirm" else series
    for folder in (smoke, root):
        assert (folder/"status").read_text().strip() == "passed"
    for name in ("image", "inputs"):
        assert (smoke/name).read_bytes() == (root/name).read_bytes()
    networks = ("agno", "cyclone", "zenoh") if series in ("ros", "alternate", "clean") else ("agno",)
    for i in range(1, 7):
        for net in networks:
            folder = root/f"{i}-{net}"
            assert (smoke/f"1-{net}"/"passed").exists() and (folder/"passed").exists()
            for executor in ("cie", "events"):
                for kind in ("imu", "path"):
                    def read(arm):
                        return load(folder/f"{executor}-{arm}-{kind}.csv", executor, net)
                    key = (net, executor, kind)
                    if series == "alternate":
                        within(key, read(series))
                    else:
                        pair((series,)+key, read("base"), read(arm))


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    assert args and not len(args) % 2
    for smoke, root in zip(args[::2], args[1::2]):
        collect(smoke, root)
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow("series middleware executor message metric base_us test_us paired_us lower r1 r2 r3 r4 r5 r6".split())
    for key, values in sorted(results.items()):
        assert len(values) == 6
        base, test, delta = zip(*values)
        w.writerow([*key, *(f"{median(a):.3f}" for a in (base, test, delta)),
                    sum(d < 0 for d in delta), *(f"{d:.3f}" for d in delta)])
