"""Compute paired deltas before aggregation. Positive deltas mean the first arm was slower."""
import csv
from statistics import median


def load(name):
    with open(name + ".csv") as file:
        return list(csv.DictReader(file))


def write(name, rows):
    with open(name + ".csv", "w") as f:
        out = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        out.writeheader()
        out.writerows({k: round(x, 5) if isinstance(x, float) else x for k,x in r.items()} for r in rows)


runs = load("runs")
retention, paired = [], []
for hz in ("10", "50"):
    arms = "native cpu view loan cpp cyclone zenoh".split()
    data = {a:sorted([r for r in runs if r["arm"]==a and r["hz"]==hz],
                     key=lambda r:int(r["round"])) for a in arms}
    for arm in arms:
        assert [int(r["round"]) for r in data[arm]] == list(range(1,7))
    for metric in "sink50_us sink95_us tap50_us tap95_us cpu_s largest_child_mib".split():
        values = {a:[float(r[metric]) for r in data[a]] for a in arms}
        for left,right in (("cpu","cpp"),("view","cpu"),("loan","view"),("loan","cpu"),
                           ("loan","native"),("cpp","native"),("loan","cpp")):
            delta = [l-r for l,r in zip(values[left],values[right])]
            paired.append(dict(hz=hz,metric=metric,left=left,right=right,
                               left_median=median(values[left]),right_median=median(values[right]),
                               delta=median(delta),minimum=min(delta),maximum=max(delta),
                               lower=sum(d<0 for d in delta)))
        if metric.endswith("_us"):
            native=median(values["native"])
            for a in ("cpp","cpu","view","loan"):
                test=median(values[a])
                for ctrl in ("cyclone","zenoh"):
                    base=median(values[ctrl])
                    assert base > native
                    margins=[t-.9*n-.1*b for t,n,b in zip(values[a],values["native"],values[ctrl])]
                    retention.append(dict(hz=hz,metric=metric,arm=a,control=ctrl,
                                          native=native,test=test,base=base,ratio=test/native,
                                          retained_pct=100*(base-test)/(base-native),
                                          extra_to_90_us=test-.9*native-.1*base,
                                          rounds_90=sum(x<=0 for x in margins),
                                          rounds_120=sum(t<=1.2*n for t,n in zip(values[a],values["native"]))))
write("retention",retention)
write("paired",paired)
