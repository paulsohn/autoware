"""Take the pinned Universe examples and the tracker test bag as inputs."""
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import sys
import yaml

root = Path(sys.argv[1])
dest = Path('data')
dest.mkdir(exist_ok=True)
bag = root / 'perception/autoware_multi_object_tracker/test/data/test_data1/test_data1.db3'
db = sqlite3.connect(f'file:{bag}?mode=ro&immutable=1', uri=True)
def record(path):
    print(hashlib.sha256(path.read_bytes()).hexdigest(), path.relative_to(root))
record(bag)
with (dest / 'bag-detected.cdr').open('wb') as stream:
    for (data,) in db.execute('SELECT data FROM messages JOIN topics ON topics.id=messages.topic_id '
                              "WHERE type='autoware_perception_msgs/msg/DetectedObjects' ORDER BY timestamp"):
        stream.write(struct.pack('<I', len(data)))
        stream.write(data)
with (dest / "tf.cdr").open("wb") as stream:
    for (data,) in db.execute("SELECT data FROM messages JOIN topics ON topics.id=messages.topic_id "
                              "WHERE type='tf2_msgs/msg/TFMessage' ORDER BY timestamp"):
        stream.write(struct.pack("<I", len(data)))
        stream.write(data)
messages = []
for path in sorted((root / 'planning').rglob('test_data/*.yaml')):
    if 'predicted_paths:' not in path.read_text():
        continue
    data = yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)
    msg = data.get('dynamic_object', data)
    assert 'objects' in msg and 'header' in msg
    record(path)
    messages.append(msg)
(dest / 'predicted.json').write_text(json.dumps(messages))
