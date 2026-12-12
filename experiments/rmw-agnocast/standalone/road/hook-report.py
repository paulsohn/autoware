"""Report process CPU and wall times from completed, independently checked road cases."""
import json
from pathlib import Path
import re
import sys

import numpy as np

print("case,prepare,publish,thread_cpu,cluster_cpu_s,cluster_wall,post_cloud_total")
for directory in map(Path, sys.argv[1:]):
    assert "CPU seconds" in directory.with_suffix(".check").read_text()
    log = directory.with_suffix(".log").read_text()
    cpu = float(re.search(r"cluster CPU seconds ([0-9.]+)", log)[1])
    frames = json.loads((directory/"result.json").read_text())["frames"]
    samples = json.loads((directory/"source-times.json").read_text())
    assert len(samples) == len(frames)
    rows = []
    for stamp, elapsed, publish, thread in samples:
        cloud, _, _, cluster, _, tracked, _ = frames[str(stamp)]
        rows.append([elapsed-publish, publish, thread, cluster-cloud, tracked-cloud])
    columns = ["%.2f/%.2f" % tuple(pair) for pair in
               np.percentile(np.array(rows)/1e6, [50, 95], axis=0).T]
    columns.insert(3, f"{cpu:.2f}")
    print(directory, *columns, sep=",")
