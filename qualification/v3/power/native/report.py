"""Reduce all matched runs to one row per scheduled gap in each launch."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
prefix = "matched" if sys.argv[2:] == ["matched"] else "native"
for phase in (f"{prefix}-smoke", f"{prefix}-measure"):
    assert (root/phase/"status").read_text().strip() == "passed"
for name in ("inputs", "image"):
    assert (root/f"{prefix}-smoke"/name).read_bytes() == (root/f"{prefix}-measure"/name).read_bytes()

out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow("round arm gap_ms frames jitter_max_us tx_ratio rx_ratio prepare publish_call delivery delivery_p95 total total_p95 admission dispatch".split())
for i in range(1, 17):
    folder = root/f"{prefix}-measure"/str(i)
    assert (folder/"passed").exists()
    for arm in ("coupled", "client", "cie", "events"):
        with (folder/(arm+".csv")).open() as f:
            data = [{k: int(v) for k,v in r.items()} for r in csv.DictReader(f)]
        assert len(data) == 60
        for j in range(8, 56):
            row = data[j]
            row["jitter"] = abs(row["start"]-data[j-1]["start"]-row["gap"]*1000000)
        for gap in (5, 35):
            rows = [r for r in data[8:56] if r["gap"] == gap]
            assert len(rows) == 24

            def duration(start, stop, p95=False):
                values = sorted((r[stop]-r[start])/1000 for r in rows)
                assert values[0] >= 0
                # The nearest-rank p95 of 24 observations is the 23rd value.
                return f"{values[22] if p95 else median(values):.3f}"

            ratios = [median(r[c+"_a"]/r[c+"_m"] for r in rows) for c in ("tx", "rx")]
            timing = [duration(start, "arrived", tail) for start in ("publish", "start") for tail in (False, True)]
            detail = ["", ""]
            if arm in ("cie", "events"):
                detail = [duration("sent", "admitted"), duration("admitted", "arrived")]
            out.writerow([i, arm, gap, len(rows), max(r["jitter"] for r in rows)/1000,
                          *(f"{x:.5f}" for x in ratios), duration("start", "publish"),
                          duration("publish", "done"), *timing, *detail])
