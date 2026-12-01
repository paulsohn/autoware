"""Reopen a burst MCAP and verify it against the independent reader logs."""
import json
from pathlib import Path
import struct
import sys

out=Path(sys.argv[1])
lanes,points=map(int,sys.argv[2:4])
roles=sys.argv[4:] or ("local","network")
topics=[f"/points_{i}" for i in range(lanes)]
import rosbag2_py
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import PointCloud2
stamps={topic:{} for topic in topics}
if roles != ["local"]:
    reader=rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=str(out/"bag"),storage_id="mcap"),rosbag2_py.ConverterOptions("",""))
    while reader.has_next():
        topic,blob,_=reader.read_next()
        m=deserialize_message(blob,PointCloud2)
        i=topics.index(topic)
        payload=bytes(m.data)
        word,=struct.unpack_from("<I",payload)
        seq=word-0x3f000000-i*1024
        assert 0<=seq<60 and seq not in stamps[topic]
        assert m.header.frame_id==f"lidar_{i}" and m.point_step==16 and m.width==points and m.height==1
        assert [(f.name,f.offset,f.datatype,f.count) for f in m.fields]==[(n,4*j,7,1) for j,n in enumerate(("x","y","z","intensity"))]
        assert m.row_step==points*16 and payload==struct.pack("<I",word)*(4*points)
        stamps[topic][seq]=m.header.stamp.sec*10**9+m.header.stamp.nanosec

result=[]
for i,topic in enumerate(topics):
    row={"bag":stamps[topic]}
    for role in roles:
        samples=[tuple(map(int,line.split()[1:])) for line in (out/f"{role}{i}").read_text().splitlines() if line.startswith("sample ")]
        ids=[n for n,_ in samples]
        assert ids==sorted(set(ids)) and all(0<=n<60 and age>0 for n,age in samples)
        row[role]=dict(samples)
    result.append(row)
(out/"verified.json").write_text(json.dumps(result))
print(out.name,[[len(v) for v in row.values()] for row in result],flush=True)
