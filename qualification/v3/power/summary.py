"""Summarize launch medians without mixing placements or treating frames as runs."""
import csv
from statistics import correlation, median
import sys

with open(sys.argv[1]) as f:
    data = list(csv.DictReader(f))


def changes(series, metrics):
    print("comparison", *metrics)
    for a, b, label in series:
        assert len(a) == len(b) and len(a)
        print(label, *(f"{median(float(y[k])-float(x[k]) for x,y in zip(a,b)):+.2f}" for k in metrics),
              "faster", sum(float(y['delivery']) < float(x['delivery']) for x,y in zip(a,b)), "/", len(a))


def rows(limited, kind, arm, gap=20):
    matches = [r for r in data if (r["phase"] == "limited") == limited
               and r["kind"] == kind and r["arm"] == arm and int(r["gap_ms"]) == gap]
    assert [int(r["round"]) for r in matches] == list(range(1, 9))
    return matches


keys = ("pre_send", "admission", "dispatch", "delivery", "delivery_p95")
for limited in (False, True):
    print("limited" if limited else "automatic")
    all_rows = [r for r in data if (r["phase"] == "limited") == limited and r["kind"] != "gaps"]
    for role in ("publisher", "executor", "worker"):
        series = [r for r in all_rows if role != "worker" or r["kind"] == "split"]
        print(role, "median before/after kHz, C3 count, C3 %",
              *(round(median(float(r[role+"_"+suffix]) for r in series), 2) for suffix in
                ("before_khz", "after_khz", "c3_entries", "c3_pct")))
    for key in ("tx_ratio", "rx_ratio", "pre_send", "admission", "delivery"):
        samples = [float(r[key]) for r in all_rows]
        print(key, "median", round(median(samples), 4), "median absolute deviation",
              round(median(abs(x-median(samples)) for x in samples), 4))
    for kind in ("cie","split","events"):
        a, b = (rows(limited,kind,arm) for arm in ("base","wake"))
        for arm, block in (("base",a),("wake",b)):
            print(kind, arm, *(round(median(float(r[k]) for r in block), 2) for k in keys))
        changes([(a,b,"wake-base")], keys + (("resume",) if kind == "split" else ()))
    changes([(rows(limited, "gaps", arm, 5), rows(limited, "gaps", arm, 35), arm+" 35-5")
             for arm in ("base","wake")], ("tx_ratio","rx_ratio",*keys))
    print("correlation to admission")
    for metric in ("tx_ratio", "pre_send", "publisher_c3_pct", "executor_c3_pct"):
        print(metric, round(correlation([float(r[metric]) for r in all_rows],
                                        [float(r["admission"]) for r in all_rows]), 3))

changes([(rows(False, k, a), rows(True, k, a), k+" "+a+" limited-auto")
         for k in ("cie", "split", "events") for a in ("base","wake")], keys)
print("max jitter (us)", max(float(r["max_jitter_us"]) for r in data))
