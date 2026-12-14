"""Separate first use, endpoint setup, small-image delivery and teardown."""
import csv
import os
from pathlib import Path
import sys
from time import monotonic_ns

import rclpy
from rclpy.type_support import check_for_type_support
from sensor_msgs.msg import Image


def measure(node):
    check_for_type_support(Image)
    msg = Image(encoding="mono8", width=16, height=16, step=16)
    msg.data = list(range(256))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["iteration", "create_ns", "delivery_ns", "destroy_ns", "total_ns"])
    if os.environ["PATH_BENCH_EXPECT_RMW"] not in Path("/proc/self/maps").read_text():
        raise RuntimeError("wrong RMW")
    for i in range(51):
        msg.header.frame_id = f"frame_{i}"
        topic = f"/lifecycle_{os.getpid()}_{i}"
        samples = []
        start = monotonic_ns()
        sub = node.create_subscription(Image, topic, samples.append, 1)
        pub = node.create_publisher(Image, topic, 1)
        ready = monotonic_ns()
        pub.publish(msg)
        while not samples:
            if monotonic_ns() - ready > 2_000_000_000:
                raise TimeoutError(topic)
            rclpy.spin_once(node, timeout_sec=0.05)
        delivered = monotonic_ns()
        if samples != [msg]:
            raise RuntimeError(topic)
        before = monotonic_ns()
        if not node.destroy_subscription(sub) or not node.destroy_publisher(pub):
            raise RuntimeError("teardown failed")
        end = monotonic_ns()
        writer.writerow([i, ready-start, delivered-ready, end-before, end-start])


if __name__ == "__main__":
    with rclpy.init():
        node = rclpy.create_node("endpoint_lifecycle", enable_rosout=False)
        try:
            measure(node)
        finally:
            node.destroy_node()
