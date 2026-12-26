"""Use only tracker bag detections covered by recorded map to base_link TF."""
from pathlib import Path
import runpy
import signal
import struct
import subprocess
import time

import rclpy
from autoware_perception_msgs.msg import DetectedObjects, TrackedObjects
from tf2_msgs.msg import TFMessage
from rclpy.serialization import serialize_message, deserialize_message

root = Path('/out/data')
def read(name, cls):
    with (root / name).open('rb') as f:
        while size := f.read(4):
            yield deserialize_message(f.read(struct.unpack('<I', size)[0]), cls)


def stamp(msg):
    return msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec


def shift_time(msg, offset):
    msg.header.stamp.sec, msg.header.stamp.nanosec = divmod(stamp(msg) + offset, 10**9)


def wait(pred):
    until = time.monotonic() + 6
    while not pred():
        if proc.poll() is not None or time.monotonic() >= until:
            raise RuntimeError('no tracker response')
        rclpy.spin_once(node, timeout_sec=.01)


transforms = sorted((t for msg in read('tf.cdr', TFMessage) for t in msg.transforms if t.child_frame_id == 'base_link'), key=stamp)
assert all(t.header.frame_id == 'map' and t.child_frame_id == 'base_link' for t in transforms)
frames = [d for d in read('bag-detected.cdr', DetectedObjects)
          if stamp(transforms[0]) <= stamp(d) <= stamp(transforms[-1])]
print('covered', len(frames), flush=True)
args = runpy.run_path('replay-tracks.py')['tracker_command']('tracker')
args = [a.replace(':=lidar_clustering', ':=detected_objects') for a in args]
rclpy.init()
node = rclpy.create_node('recorded_source')
pub = node.create_publisher(DetectedObjects, '/tracker/input/detection01/objects', 1)
tf = node.create_publisher(TFMessage, '/tf', 10)
answers = []
sub = node.create_subscription(TrackedObjects, '/tracker/output/objects', answers.append, 10)
proc = subprocess.Popen(args)
try:
    wait(lambda: pub.get_subscription_count() and sub.get_publisher_count() and tf.get_subscription_count())
    start = stamp(frames[0])
    offset = time.time_ns() + 200_000_000 - start
    for t in transforms:
        shift_time(t, offset)
    tf.publish(TFMessage(transforms=transforms))
    with (root / 'bag-tracked.cdr').open('wb') as f:
        for i, msg in enumerate(frames):
            shift_time(msg, offset)
            time.sleep(max(0, (stamp(msg) - time.time_ns()) / 1e9))
            pub.publish(msg)
            wait(lambda: answers)
            out = answers.pop()
            assert stamp(out) == stamp(msg) and not answers
            payload = serialize_message(out)
            f.write(struct.pack('<I', len(payload)) + payload)
            print(i, len(out.objects), sum(not o.shape.footprint.points for o in out.objects), flush=True)
finally:
    if proc.poll() is None:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=5)
    node.destroy_node()
    rclpy.shutdown()
