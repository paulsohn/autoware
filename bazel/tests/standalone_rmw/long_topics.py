# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise independent IPC routes for similar long ROS names."""
from time import monotonic

import rclpy
from rclpy.utilities import get_rmw_implementation_identifier
from std_msgs.msg import String


def main():
    assert get_rmw_implementation_identifier() == "rmw_agnocast"
    rclpy.init()
    node = rclpy.create_node("long_topic_probe")
    try:
        # The common prefix fits the ROS name limit. Adding transport metadata
        # takes each key beyond the kernel's 255-byte payload limit.
        names = ["/" + "a" * 230 + suffix for suffix in ("x", "y")]
        received = [[], []]
        publishers = []
        for index, name in enumerate(names):
            node.create_subscription(String, name, received[index].append, 5)
            publishers.append(node.create_publisher(String, name, 5))
        assert set(names).issubset(dict(node.get_topic_names_and_types()))
        end = monotonic() + 10
        while monotonic() < end and not all(received):
            for name, publisher in zip(names, publishers):
                publisher.publish(String(data=name))
            rclpy.spin_once(node, timeout_sec=0.1)
        for name, messages in zip(names, received):
            assert {message.data for message in messages} == {name}
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
