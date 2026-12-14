"""Time C-layout image round trips through a C++ relay with typed and raw readers."""
from array import array
import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import rclpy
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import Image


def measure(node, topic):
    emit = csv.writer(sys.stdout)
    emit.writerow(["size", "index", "typed_ns", "raw_ns", "both_ns"])
    typed, raw = [], []
    t = node.create_subscription(
        Image, topic + "/out", lambda msg: typed.append((time.monotonic_ns(), msg)), 5)
    r = node.create_subscription(
        Image, topic + "/out", lambda msg: raw.append((time.monotonic_ns(), msg)), 5, raw=True)
    pub = node.create_publisher(Image, topic, 5)
    deadline = time.monotonic() + 5
    while not (pub.get_subscription_count() and t.get_publisher_count() and r.get_publisher_count()):
        if time.monotonic() > deadline:
            raise TimeoutError("relay discovery")
        rclpy.spin_once(node, timeout_sec=0.02)
    for size in (256, 65536, 524288):
        msg = Image(height=size // 256, width=256, step=256, encoding="mono8")
        msg.data = array("B", range(256)) * (size // 256)
        for i in range(110):
            msg.header.frame_id = f"sensor_{size}_{i}"
            msg.data[0] = i
            start = time.monotonic_ns()
            pub.publish(msg)
            while not (typed and raw):
                if time.monotonic_ns() - start > 2_000_000_000:
                    raise TimeoutError((size, i))
                rclpy.spin_once(node, timeout_sec=0.1)
            if len(typed) != 1 or len(raw) != 1:
                raise RuntimeError("duplicate image")
            first, image = typed.pop()
            second, data = raw.pop()
            if msg != image or msg != deserialize_message(data, Image):
                raise RuntimeError((size, i, "payload mismatch"))
            emit.writerow([size, i, first-start, second-start, max(first, second)-start])


def main():
    topic = f"/mixed_{os.getpid()}"
    with tempfile.TemporaryDirectory() as directory, rclpy.init():
        relay = subprocess.Popen([sys.argv[1], topic, "relay"], cwd=directory)
        try:
            node = rclpy.create_node("mixed_probe")
            if os.environ["PATH_BENCH_EXPECT_RMW"] not in Path("/proc/self/maps").read_text():
                raise RuntimeError("wrong RMW")
            measure(node, topic)
            node.destroy_node()
            Path(directory, "received").touch()
            if relay.wait(timeout=5):
                raise RuntimeError("relay failure")
        finally:
            if relay.poll() is None:
                relay.kill()
                relay.wait()


if __name__ == "__main__":
    main()
