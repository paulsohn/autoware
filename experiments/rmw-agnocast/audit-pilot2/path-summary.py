"""Summarize warmed samples and paired differences across order-balanced launches."""
import csv
import statistics as st
import sys

with open(sys.argv[1]) as stream:
    rows = [row for row in csv.DictReader(stream) if int(row["index"]) >= 10]

def estimate(group, field, p):
    values = [float(row[field]) for row in group]
    return st.quantiles(values, n=100, method="inclusive")[p - 1]

planned = any(row["arm"] == "planned" for row in rows)
alternative = any(row["arm"] == "scoped" for row in rows)
arms = ("old", "staged", "scoped", "planned" if planned else "plain") if alternative else ("old", "staged", "ordinary")
portable = any(row["arm"] == "portable" for row in rows)
if portable:
    arms = ("old", "staged", "direct", "portable")
blocks = 4 if alternative or portable else 6
for hz in ("10", "50"):
    by_arm = {arm: [row for row in rows if row["arm"] == arm and row["hz"] == hz]
              for arm in arms}
    for arm, group in by_arm.items():
        assert len(group) == blocks * 50
        print(hz, arm, *(round(estimate(group, field, p), 2)
                         for field in ("fill", "publish", "delivery", "total") for p in (50, 95)))
    for field in ("fill", "publish", "delivery", "total"):
        for p in (50, 95):
            def launches(arm):
                return [estimate([r for r in by_arm[arm] if int(r["block"]) == b], field, p)
                        for b in range(1, blocks + 1)]
            comparisons = [("staged", "old")]
            if portable:
                comparisons = [("portable", before) for before in ("old", "direct", "staged")]
            elif planned:
                comparisons = [("planned", before) for before in ("old", "scoped", "staged")]
            elif alternative:
                comparisons = [("scoped", "old"), ("scoped", "staged"), ("plain", "staged")]
            for after, before in comparisons:
                deltas = [a - b for a, b in zip(launches(after), launches(before))]
                if alternative or portable:
                    print(after, "minus", before, end=" ")
                print(field, p, round(st.median(deltas), 2), [round(v, 2) for v in deltas])
