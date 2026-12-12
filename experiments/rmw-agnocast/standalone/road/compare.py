"""Compare two complete, MCAP-checked runs from the paired road fixture."""
import csv
import json
from pathlib import Path
import sys

import numpy as np


def read(directory):
    result = json.loads((directory/"result.json").read_text())
    frames = {int(key): row for key, row in result["frames"].items()}
    shift = int((directory/"shift").read_text())
    graph = (directory/"graph.log").read_text()
    if directory.name.endswith("-native"):
        assert f"native_input owners={3*len(frames)} released={3*len(frames)}" in graph
    assert f"sync_input views={3*len(frames)} copies=0" in graph
    assert "CPU seconds" in directory.with_suffix(".check").read_text(), "run check.py first"

    def trace(name):
        with (directory/name).open() as source:
            return {int(t): tuple(map(int, row)) for t, *row in csv.reader(source)}

    sent = trace("edge-sent.csv")
    received = trace("edge-received.csv")
    signatures = {}
    times = []
    for t, (start, publish, submitted) in sent.items():
        view, copy, forwarded = received[t]
        cloud, width, _, _, clusters, tracked, objects = frames[t]
        signatures[t-shift] = width, clusters, objects
        times.append([publish-start, submitted-publish, view-publish, copy-publish, copy-view,
                      forwarded-copy, cloud-start, tracked-start])
    return signatures, np.percentile(np.array(times)/1e6, [50, 95], axis=0).T, result["cpu_us"]/1e6


native, paired = map(Path, sys.argv[1:])
a, base, cpu = read(native)
b, test, other = read(paired)
assert a == b, "cloud widths or detection/tracking counts differ"
print("Matching frames", len(a))
print("stage: native ms, paired ms, paired/native (median and p95)")
labels = ("prepare", "publish three", "view", "copy complete", "copy only", "republish",
          "Python cloud", "tracking")
for stage, left, right in zip(labels, base, test):
    print(stage, left.round(3), right.round(3), (right/left).round(3))
print("CPU seconds", cpu, other, round(other/cpu, 3))
