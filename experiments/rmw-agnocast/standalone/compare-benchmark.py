"""Compare steady-state timings and require the planned launch identities."""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("mode", choices=("full", "smoke"))
parser.add_argument("results", type=Path)
args = parser.parse_args()
baseline = Path(__file__).parent / "workload-results/final-524ad8a37"


def read(directory, name):
    with (directory / name).open() as stream:
        return list(csv.DictReader(stream))


def launches(directory):
    return Counter((r["case"], r["arm"], r["run"]) for r in read(directory, "launches.csv"))


def summary(directory):
    return {(r["case"], r["stage"], r["arm"]): r for r in read(directory, "summary.csv")}


expected = launches(baseline) if args.mode == "full" else Counter(
    ("path10hz", arm, "1") for arm in ("native-cie", "standalone-cie", "cyclone", "zenoh")
)
observed = launches(args.results)
current = summary(args.results)
reference = summary(baseline)
with (args.results / "comparison.csv").open("w") as stream:
    writer = csv.writer(stream)
    writer.writerow(("case", "stage", "arm", "timed_count", "median_ms", "p95_ms",
                     "median_over_native", "p95_over_native", "median_over_baseline", "p95_over_baseline"))
    for (case, stage, arm), row in sorted(current.items()):
        native_arm = "native-cie" if case.startswith("path") else (
            "agnocast" if case.startswith(("crop", "branched")) else "native")
        ratios = []
        for ref in (current.get((case, stage, native_arm)), reference.get((case, stage, arm))):
            for metric in ("median_ms", "p95_ms"):
                denominator = float(ref[metric]) if ref else 0
                ratios.append(round(float(row[metric]) / denominator, 4) if denominator else "")
        writer.writerow((case, stage, arm, row["timed_count"], row["median_ms"], row["p95_ms"], *ratios))
failures = read(args.results, "failures.csv")
print(f"{sum(observed.values())} timed graph launches, {len(failures)} reported failures")
for title, counts in (("Missing", expected - observed), ("Unexpected", observed - expected)):
    for key, count in sorted(counts.items()):
        print(title, *key, count, file=sys.stderr)
sys.exit(int(observed != expected or bool(failures)))
