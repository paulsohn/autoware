"""Independently check crop cardinality, stage stamps and default storage readback."""
import csv
import itertools
import json
from pathlib import Path
import sys
import zlib

import numpy as np
import rosbag2_py
from autoware_planning_msgs.msg import Trajectory
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import PointCloud2

out = Path(sys.argv[1])
result = json.loads((out/"result.json").read_text())
frames = {int(k): v for k, v in result["frames"].items()}
groups = json.loads(Path("build/road/index.json").read_text())["groups"][:int(sys.argv[2])]
shift = int((out/"shift").read_text())
expected = {g[2][3]+shift: g for g in groups}
with (out/"sent.csv").open() as src:
    sent = {int(t): int(start) for kind, t, start, _ in csv.reader(src) if kind == "lidar"}
assert len(expected) == int(sys.argv[2]) and sent.keys() == expected.keys() == frames.keys()
with open("build/road/clouds.bin", "rb") as f:
    for t, group in expected.items():
        parts = []
        for _, offset, size, _ in group:
            f.seek(offset)
            buf = f.read(size)
            x, y, z = np.ndarray((size//16, 3), "<f4", buf, strides=(16, 4)).T
            keep = (x > -40) & (x < 65) & (abs(y) < 30) & (z > -2) & (z < 5)
            parts.append(np.frombuffer(buf, "V16")[keep].tobytes())
        width = sum(map(len, parts))//16
        # Equal timestamps allow the synchronizer to concatenate sensors in arrival-dependent order.
        assert any(zlib.crc32(b"".join(order)) == frames[t][2]
                   for order in itertools.permutations(reversed(parts))), (t, "unexpected point payload")
        assert frames[t][1] == width, (t, width, frames[t])

reader = rosbag2_py.SequentialReader()
reader.open(rosbag2_py.StorageOptions(uri=str(out/"bag"), storage_id="mcap"),
            rosbag2_py.ConverterOptions("", ""))
seen = set()
paths = 0
while reader.has_next():
    topic, payload, *_ = reader.read_next_ext()
    if topic == "/reference":
        trajectory = deserialize_message(payload, Trajectory)
        assert trajectory.points and trajectory.header.frame_id == "map"
        paths += 1
    else:
        assert topic == "/output"
        cloud = deserialize_message(payload, PointCloud2)
        key = cloud.header.stamp.sec*10**9+cloud.header.stamp.nanosec
        assert key not in seen and frames[key][1:3] == [cloud.width, zlib.crc32(cloud.data)]
        seen.add(key)
stats = result["stats"]
print("MCAP", len(seen), paths, "graph", stats)
assert seen == set(expected) and stats["objects"] > 0
assert paths == stats["stop"] == stats["gyro"] > 0
assert all(len(row) == 7 for row in frames.values()), "incomplete cluster/tracker coverage"
for stage, column in [("cloud", 0), ("cluster", 3), ("tracker", 5)]:
    assert stats[stage] == len(groups)
    dt = [(row[column] - sent[t])/1e6 for t, row in frames.items()]
    print(stage, "ms median/p95/max", np.percentile(dt, [50, 95, 100]))
print("CPU seconds", result["cpu_us"]/1e6)
