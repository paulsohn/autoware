"""Check both replay orders and print per-launch median/p95 pairs in milliseconds."""
import csv
import json
from pathlib import Path
import sys

import numpy as np


def trace(path):
    with path.open() as stream:
        return {int(t): tuple(map(int, row)) for t, *row in csv.reader(stream)}


def read(path, family, grid, arm):
    data = json.loads((path/"result.json").read_text())
    assert data["grid"] == grid and bool(data["edge"]) == (family == "cpp")
    if "--ros" in sys.argv:
        assert data["prefix"] == "/ws/build/ipc-stage/ros/install"
    elif "--ipc" in sys.argv:
        profile = "B" if arm == "candidate" else "baseline"
        assert data["prefix"] == f"/ws/build/ipc-stage/{profile}/install"
    else:
        assert data["candidate"] == (arm == "candidate")
    assert data["mode"] == (("paired" if family == "cpp" else "standalone")
                            if arm in ("candidate", "baseline") else arm)
    stats = data["stats"]
    assert stats["gyro"] == stats["stop"] == 825
    assert stats["cluster"] == stats["tracker"] == stats["cloud"] == 285
    frames = {int(k): v for k, v in data["frames"].items()}
    shift = int((path/"shift").read_text())
    signature = {t-shift: (v[1], v[4], v[6]) for t, v in frames.items()}
    assert len(signature) == 285
    stages = {}
    if family == "cpp":
        graph = (path/"graph.log").read_text()
        if arm in ("native", "baseline", "candidate"):
            assert "sync_input views=855 copies=0" in graph
        if arm == "native":
            assert "native_input owners=855 released=855" in graph
        sent = trace(path/"edge-sent.csv")
        received = trace(path/"edge-received.csv")
        start = {t: row[0] for t, row in sent.items()}
        stages["publish"] = [end-pub for _, pub, end in sent.values()]
        for i, key in enumerate(("readable", "copied")):
            stages[key] = [received[t][i]-sent[t][1] for t in frames]
    else:
        with (path/"sent.csv").open() as stream:
            start = {int(t): int(s) for kind, t, s, _ in csv.reader(stream) if kind == "lidar"}
        rows = json.loads((path/"source-times.json").read_text())
        assert len(rows) == 285 and {r[0] for r in rows} == frames.keys()
        stages["publish"] = [r[2] for r in rows]
    assert start.keys() == frames.keys()
    for key, i in (("cloud", 0), ("tracking", 5)):
        stages[key] = [frames[t][i]-start[t] for t in frames]
    assert all(len(values) == 285 and min(values) >= 0 for values in stages.values())
    metrics = {k: np.percentile(v, [50, 95])/1e6 for k, v in stages.items()}
    metrics["CPU_s"] = np.array([data["cpu_us"]/1e6])
    metrics["peak_MiB"] = np.array([data["peak_bytes"]/2**20])
    return signature, metrics


root = Path(sys.argv[1])
references = {}
runs = {}
for grid in ("coarse", "fine"):
    for family in ("cpp", "python"):
        for order in ("forward", "reverse"):
            for arm in ("native", "baseline", "candidate", "cyclone", "zenoh"):
                if "--ros" in sys.argv and (grid, order, arm) != ("coarse", "forward", "candidate"):
                    continue
                if "--ipc" in sys.argv and (grid == "fine" or arm not in ("baseline", "candidate")):
                    continue
                if family == "python" and arm == "native":
                    continue
                name = f"{order}-{family}-{grid}-{arm}"
                for prefix in ("", "retry-"):
                    path = root/(prefix+name)
                    check = path.with_suffix(".check")
                    if check.exists() and "CPU seconds" in check.read_text() and (
                            (path/"bag/checksums").exists() or list((path/"bag").glob("*.mcap"))):
                        break
                else:
                    if "--partial" in sys.argv:
                        continue
                    raise RuntimeError(f"Missing checked run {name}")
                sig, metrics = read(path, family, grid, arm)
                assert references.setdefault(grid, sig) == sig, path
                runs[grid, family, order, arm] = metrics
                print(path.name, *(k+"="+"/".join(f"{x:.3f}" for x in v) for k, v in metrics.items()))
print(len(runs), "checked launches")
