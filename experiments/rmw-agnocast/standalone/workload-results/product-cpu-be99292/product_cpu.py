"""Attribute the modular replay's time-weighted product CPU to individual processes."""

import json
import statistics
import sys
from collections import Counter
from pathlib import Path


def process_cpu(directory):
    report = json.loads((directory / "load.json").read_text())
    if not report["functional_passed"] or report["violations"]:
        raise ValueError(f"Unqualified replay in {directory}")
    start, end = report["window_ns"]
    samples = json.loads((directory / "resources.json").read_text())["samples"]
    rows = [row for row in samples if start <= (row["clock_ns"] or 0) <= end]
    elapsed = rows[-1]["wall"] - rows[0]["wall"]
    result = Counter()
    for previous, current in zip(rows, rows[1:]):
        weight = (current["wall"] - previous["wall"]) / elapsed
        for process in current["product"]["processes"]:
            name = " ".join(process["node"]).replace("__node:=", "").replace("__ns:=", "")
            if not name or name.startswith("/"):
                name = (process["name"] + " " + name).strip()
            result[name] += weight * process["cpu_cores"]
    result["total"] = sum(result.values())
    if abs(result["total"] - report["resources"]["mean_cpu_cores"]) > 1e-6:
        raise ValueError(f"Process totals disagree with {directory}/load.json")
    return result


def compare(prefixes):
    pairs = [(process_cpu(Path(p + "-agnocast")), process_cpu(Path(p + "-cyclone")))
             for p in prefixes]
    names = set().union(*(group.keys() for pair in pairs for group in pair))
    rows = []
    for name in names:
        a, c = zip(*[(left[name], right[name]) for left, right in pairs])
        deltas = [left - right for left, right in zip(a, c)]
        rows.append((statistics.mean(deltas), statistics.mean(a), statistics.mean(c), name, deltas))
    print("delta agnocast cyclone process | paired deltas in cores")
    for delta, left, right, name, deltas in sorted(rows, reverse=True):
        print(f"{delta:+.3f} {left:.3f} {right:.3f} {name} |", *[round(d, 3) for d in deltas])


if __name__ == "__main__":
    compare(sys.argv[1:])
