"""Verify the generated Python messages and serialized samples on each edge."""
from pathlib import Path
import sys
import time

import rclpy
from rclpy.serialization import deserialize_message
from codec_msgs.msg import Batch, Series

types = {'batch': Batch, 'series': Series}


def verify(msg):
    i = msg.index
    assert msg.source == ('s' * 257 if i % 2 else '')
    assert len(msg.tiles) == (2 if isinstance(msg, Batch) else i % 4)
    assert bytes(msg.auxiliary) == bytes([i]) * (65536 if i % 3 else 0)
    for j, t in enumerate(msg.tiles):
        assert t.label == chr(97+j) * (129 if i % 2 else 2)
        assert list(t.origin) == [i, -j, .25]
        assert bytes(t.pixels) == bytes([i+j]) * (4096+j if i % 3 else 0)


def bag():
    import rosbag2_py
    reader = rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri='bag',storage_id='mcap'),
                rosbag2_py.ConverterOptions('', ''))
    seen = {name: [] for name in types}
    while reader.has_next():
        topic, raw, *_ = reader.read_next_ext()
        name = topic[1:]
        if name not in types:
            continue
        msg = deserialize_message(raw, types[name])
        verify(msg)
        if msg.index:
            seen[name].append(msg.index)
    assert all(v == list(range(1,9)) for v in seen.values()), seen
    print('MCAP verified', seen)


def live(role):
    remote = role == 'remote'
    counts = {}
    with rclpy.init(args=[]):
        node = rclpy.create_node('codec_' + role)

        def listen(name, topic, key, raw=False, reply=None):
            counts[key] = []
            def callback(value):
                msg = deserialize_message(value,types[name]) if raw else value
                verify(msg)
                if reply:
                    reply.publish(msg)
                if not msg.index:
                    Path(key+'.ready').touch()
                else:
                    counts[key].append(msg.index)
                    assert counts[key] == list(range(1,len(counts[key])+1)),counts
            node.create_subscription(types[name],topic,callback,16,raw=raw)

        for name, msg_type in types.items():
            if remote:
                pub = node.create_publisher(msg_type,'/reply/'+name,16)
                listen(name,'/wire/'+name,'out'+name,reply=pub)
            else:
                pub = node.create_publisher(msg_type,'/py/'+name,16)
                listen(name,'/'+name,'typed'+name,reply=pub)
                listen(name,'/'+name,'raw'+name,raw=True)
                listen(name,'/back/'+name,'in'+name)
        while not Path('done').exists():
            rclpy.spin_once(node,timeout_sec=.1)
            if all(len(v)==8 for v in counts.values()):
                Path(role+'.complete').touch()
        print(role,counts,flush=True)
        node.destroy_node()


if sys.argv[1]=='bag':
    bag()
else:
    live(sys.argv[1])
