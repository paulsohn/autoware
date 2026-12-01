"""Check the four gateway states and report paired callback latencies in microseconds."""

import csv
import json
import math
from pathlib import Path
from statistics import median
import sys

ARMS = ("off", "idle", "queued", "hybrid")
EXPECTED_IDS = set(range(60))


def latency(samples):
    """Return the post-warmup median and nearest-rank p95 for one lane."""
    ages = sorted(age / 1000 for seq, age in samples.items() if int(seq) >= 10)
    return median(ages), ages[math.ceil(0.95 * len(ages)) - 1]


def check_gateway(path, arm):
    active = arm in ("queued", "hybrid")
    assert path.exists() == (arm != "off"), path
    if arm == "off":
        return ""
    log = path.read_text()
    count = 60 if active else 0
    assert ("source armed" in log) == active, path
    assert f"destination demand={int(active)}" in log, path
    assert f"stats role=source samples={count} bytes=" in log, path
    assert "export overwritten=0" in log, path
    # Shutdown can end the destination before it prints its final counter.
    # Keep that field empty. Each network reader verifies delivery independently.
    for line in log.splitlines():
        if line.startswith("cpp destination samples="):
            assert line == f"cpp destination samples={count}", path
            return count
    return ""


def save(path, header, rows):
    with path.open("w", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(header.split())
        for row in rows:
            writer.writerow([round(v, 3) if isinstance(v, float) else v for v in row])


root, label, destination = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
lane_rows = []
pair_rows = []
for block in range(1, 9):
    worst = {}
    for arm in ARMS:
        folder = root / f"{label}-{block}-{arm}"
        lanes = json.loads((folder / "verified.json").read_text())
        assert len(lanes) == 3, folder
        active = arm in ("queued", "hybrid")
        assert (folder / "bag").exists() == active, folder
        local_p95s = []
        for i, row in enumerate(lanes):
            destination_count = check_gateway(folder / f"bridge{i}", arm)
            assert set(map(int, row["local"])) == EXPECTED_IDS, folder
            local_p50, local_p95 = latency(row["local"])
            local_p95s.append(local_p95)
            network = row.get("network", {})
            if active:
                assert set(map(int, network)) == EXPECTED_IDS, folder
            else:
                assert "network" not in row and not row["bag"], folder
            lane_rows.append([
                block, arm, i, len(row["local"]), len(network), len(row["bag"]), destination_count,
                local_p50, local_p95, *(latency(network) if active else ("", "")),
            ])
        worst[arm] = max(local_p95s)
    pair_rows.append([
        block, *(worst[arm] for arm in ARMS), worst["idle"] - worst["off"],
        worst["queued"] - worst["idle"], worst["hybrid"] - worst["queued"],
        worst["hybrid"] - worst["off"],
    ])

save(destination / "local-cost-lanes.csv",
     "block arm lane local_count network_count bag_count destination_reported_count local_p50_us local_p95_us "
     "network_p50_us network_p95_us", lane_rows)
save(destination / "local-cost-pairs.csv",
     "block off_us idle_us queued_us hybrid_us idle_minus_off_us queued_minus_idle_us "
     "hybrid_minus_queued_us hybrid_minus_off_us", pair_rows)
