"""Aggregate the three sequential calls per replay tick before computing percentiles."""
import json
from pathlib import Path
import sys

import numpy as np

reference = None
for path in map(Path, sys.argv[1:]):
    assert "CPU seconds" in path.with_suffix(".check").read_text()
    result = json.loads((path/"result.json").read_text())
    shift = int((path/"shift").read_text())
    rows = np.array(json.loads((path/"publish.json").read_text()), dtype=np.int64)
    ticks = rows[:, 0].reshape(-1, 3)
    assert np.all(ticks == ticks[:, :1])
    assert len(set(ticks[:, 0])) == len(ticks) == len(result["frames"])
    signatures = {}
    for stamp in ticks[:, 0]:
        row = result["frames"][str(stamp)]
        signatures[int(stamp)-shift] = row[1], row[4], row[6]
    if reference is None:
        reference = signatures
    assert reference == signatures, "width or object count changed"
    _, _, start, stop, ser, des, decoded, new, copied, sent, py, converted, rcl, rmw, done, returned = rows.T
    assert np.all(np.diff(np.stack([start, py, converted, rcl, rmw, done, returned, stop]), axis=0) >= 0)
    print(path.name, len(ticks), "triples; median / p95 ms")
    def report(stage, values):
        assert np.all(values >= 0)
        pair = np.percentile(values.reshape(-1, 3).sum(axis=1)/1e6, [50, 95])
        print(f"{stage:20} {pair[0]:7.3f} / {pair[1]:7.3f}")

    report("publish()", stop-start)
    report("Python conversion", converted-py)
    report("RCL incl RMW", returned-rcl)
    report("RMW", done-rmw)
    if np.any(new):
        assert np.all((rmw <= new) & (sent <= done))
        if np.any(ser):
            assert np.all((rmw <= ser) & (decoded <= new))
            report("serialize", des-ser)
            report("deserialize", decoded-des)
            report("CDR round trip", decoded-ser)
        else:
            assert np.all(rows[:, 4:7] == 0)
        report("host construction", copied-new)
        report("send", sent-copied)
    else:
        assert np.all(rows[:, 4:10] == 0)
