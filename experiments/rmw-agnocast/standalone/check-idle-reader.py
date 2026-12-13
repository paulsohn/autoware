"""Delay all executor work until a depth-four publisher has exited."""

import os
import subprocess
import sys
import time

import rclpy
from std_msgs.msg import Int32


def publish(node, topic):
    writer = node.create_publisher(Int32, topic, 4)
    deadline = time.monotonic() + 3
    while not writer.get_subscription_count():
        if time.monotonic() >= deadline:
            raise TimeoutError("no matching reader")
        time.sleep(0.01)
    for value in range(8):
        writer.publish(Int32(data=value))
        time.sleep(0.01)
    # Give a background reader time to admit the messages without spinning.
    time.sleep(0.25)


def check(node, topic):
    received = []
    node.create_subscription(Int32, topic, lambda msg: received.append(msg.data), 4)
    subprocess.run([sys.executable, __file__, "writer", topic], timeout=8, check=True)
    deadline = time.monotonic() + 1
    while len(received) < 4 and time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=0.05)
    if received != [4, 5, 6, 7]:
        raise RuntimeError(f"expected the last four samples after writer exit, got {received}")
    print("received after writer exit", received)


if __name__ == "__main__":
    writer = sys.argv[1:2] == ["writer"]
    topic = sys.argv[2] if writer else f"/idle_reader_{os.getpid()}"
    with rclpy.init():
        node = rclpy.create_node("idle_writer" if writer else "idle_reader")
        try:
            (publish if writer else check)(node, topic)
        finally:
            node.destroy_node()
