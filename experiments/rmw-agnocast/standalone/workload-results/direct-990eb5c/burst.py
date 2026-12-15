"""Publish to a deeper reader that does not enter rmw_wait during a burst."""
import os
from pathlib import Path
import time

import rclpy
from rclpy.executors import _rclpy
from std_msgs.msg import Int32


def burst(node, depth, trial):
    topic = f"/burst_{depth}_{trial}"
    if os.getenv("SELECT_DIRECT"):
        os.environ["AGNOCAST_RMW_POLL_TOPIC"] = topic
    sub = node.create_subscription(Int32, topic, lambda _: None, 32)
    pub = node.create_publisher(Int32, topic, depth)
    end = time.monotonic() + 2
    while not pub.get_subscription_count():
        assert time.monotonic() < end
        time.sleep(0.001)
    wait = _rclpy.WaitSet(1, 0, 0, 0, 0, 0, node.context.handle)
    for i in range(16):
        pub.publish(Int32(data=i))
        time.sleep(0.005)
    received = []
    while True:
        wait.clear_entities()
        wait.add_subscription(sub.handle)
        wait.wait(50_000_000)
        if sub.handle.pointer not in wait.get_ready_entities("subscription"):
            break
        received.append(sub.handle.take_message(Int32, False)[0].data)
    assert received and received[-1] == 15 and received == sorted(set(received))
    print("burst", os.getenv("SELECT_DIRECT", "worker"), depth, trial, received, flush=True)
    del wait
    assert node.destroy_publisher(pub)
    assert node.destroy_subscription(sub)


if __name__ == "__main__":
    with rclpy.init():
        assert os.environ["PATH_BENCH_EXPECT_RMW"] in Path("/proc/self/maps").read_text()
        node = rclpy.create_node("burst", start_parameter_services=False, enable_rosout=False)
        for trial in range(4):
            for depth in (1, 4, 32):
                burst(node, depth, trial)
        node.destroy_node()
