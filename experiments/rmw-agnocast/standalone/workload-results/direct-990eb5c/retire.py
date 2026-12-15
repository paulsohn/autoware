"""Separate notification, acquisition and take across a publisher lifetime."""
import os
from pathlib import Path
import subprocess
import sys
import time

import rclpy
from rclpy.executors import _rclpy
from std_msgs.msg import Int32

TOPIC = "/retire"


def publish(node):
    for line in sys.stdin:
        sequence = int(line)
        pub = node.create_publisher(Int32, TOPIC, 32)
        end = time.monotonic() + 2
        while not pub.get_subscription_count():
            assert time.monotonic() < end
            time.sleep(0.001)
        pub.publish(Int32(data=sequence))
        print("published", flush=True)
        if sys.stdin.readline().strip() != "destroy":
            raise RuntimeError("lost reader")
        assert node.destroy_publisher(pub)
        print("retired", flush=True)


def exchange(writer, request, reply):
    print(request, file=writer.stdin, flush=True)
    assert writer.stdout.readline().strip() == reply


def receive(node):
    sub = node.create_subscription(Int32, TOPIC, lambda _: None, 32)
    wait_set = _rclpy.WaitSet(1, 0, 0, 0, 0, 0, node.context.handle)

    def ready(ns):
        wait_set.clear_entities()
        wait_set.add_subscription(sub.handle)
        wait_set.wait(ns)
        return sub.handle.pointer in wait_set.get_ready_entities("subscription")

    def take():
        return sub.handle.take_message(Int32, False)[0].data

    sequence = 0
    for condition in ["live", "admitted", "idle", "immediate", "exit", "exit_admitted"]:
        delivered = 0
        attempts = 5 if condition.startswith("exit") else 20
        for i in range(attempts):
            if i == 0 or condition.startswith("exit"):
                writer = subprocess.Popen([sys.executable, __file__, "writer"],
                                          text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            sequence += 1
            exchange(writer, sequence, "published")
            if condition in ("live", "admitted", "exit_admitted"):
                assert ready(2_000_000_000)
            if condition == "live":
                assert take() == sequence
                delivered += 1
            if condition in ("idle", "exit"):
                time.sleep(0.050)
            exchange(writer, "destroy", "retired")
            if i+1 == attempts or condition.startswith("exit"):
                writer.stdin.close()
                assert writer.wait(timeout=5) == 0
                writer.stdout.close()
            if condition != "live" and ready(50_000_000):
                assert take() == sequence
                delivered += 1
            assert not ready(0)
        print(os.getenv("AGNOCAST_RMW_POLL_TOPIC", "worker"), condition,
              delivered, attempts, flush=True)
    del wait_set


if __name__ == "__main__":
    with rclpy.init():
        assert os.environ["PATH_BENCH_EXPECT_RMW"] in Path("/proc/self/maps").read_text()
        node = rclpy.create_node("retire_" + sys.argv[1], start_parameter_services=False,
                                 enable_rosout=False)
        try:
            (publish if sys.argv[1] == "writer" else receive)(node)
        finally:
            node.destroy_node()
