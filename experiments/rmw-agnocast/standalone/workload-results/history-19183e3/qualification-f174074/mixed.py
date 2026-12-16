"""Compare the recorded bytes against all possible two-group crop combinations."""
import csv
import itertools
from pathlib import Path
import sys
import zlib

import numpy as np
import rosbag2_py
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import PointCloud2

out = Path(sys.argv[1])
sent = list(csv.reader((out/"edge-sent.csv").open()))
seen = list(csv.reader((out/"edge-received.csv").open()))
stamp = int(sent[160][0])
assert seen[160][0] == seen[161][0] == str(stamp)
assert int(sent[161][0]) != stamp
print("stamp,start,before_publish,end")
for row in sent[158:162]:
    print(*row, sep=",")
parts = {}
with open("build/road/clouds.bin", "rb") as f:
    for group, line in enumerate((out/"plan").read_text().splitlines()[160:162], 160):
        plan = list(map(int, line.split()))
        for i, name in enumerate(("left", "right", "top")):
            offset, size = plan[1+2*i:3+2*i]
            f.seek(offset)
            points = np.frombuffer(f.read(size), dtype="<f4").reshape(-1,4)
            xyz = points[:,:3]
            parts[group,name] = points[((xyz > [-40,-30,-2]) & (xyz < [65,30,5])).all(axis=1)].tobytes()

reader = rosbag2_py.SequentialReader()
reader.open(rosbag2_py.StorageOptions(uri=str(out/"bag"), storage_id="mcap"),
            rosbag2_py.ConverterOptions("", ""))
found = []
while reader.has_next():
    topic, payload, *_ = reader.read_next_ext()
    if topic != "/perception/cloud":
        continue
    cloud = deserialize_message(payload, PointCloud2)
    t = cloud.header.stamp
    if t.sec*10**9 + t.nanosec != stamp:
        continue
    data = bytes(cloud.data)
    matches = []
    for order in itertools.permutations(("left", "right", "top")):
        for pattern in itertools.product((160,161), repeat=3):
            keys = list(zip(pattern, order))
            if sum(len(parts[k]) for k in keys) == len(data) and b"".join(parts[k] for k in keys) == data:
                matches.append(keys)
    print(cloud.width, zlib.crc32(data), matches)
    assert len(matches) == 1
    found.extend(matches[0])
assert sorted(found) == sorted(parts)
