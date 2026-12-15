# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Check callback delivery when a single executor mixes direct and worker readers."""
import os
from time import monotonic

import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.utilities import get_rmw_implementation_identifier
from std_msgs.msg import Int32


def main():
    direct, worker = "/poll_input", "/worker_input"
    os.environ["AGNOCAST_RMW_POLL_TOPIC"] = direct
    rclpy.init()
    node = rclpy.create_node("mixed_reader_probe")
    executor = SingleThreadedExecutor()
    executor.add_node(node)
    histories = [[], [], []]
    topics = [direct, direct, worker]
    try:
        assert get_rmw_implementation_identifier() == "rmw_agnocast"
        for topic, history in zip(topics, histories):
            node.create_subscription(Int32, topic, lambda msg, h=history: h.append(msg.data), 64)
        pubs = {topic: node.create_publisher(Int32, topic, 64) for topic in (direct, worker)}
        expected = {direct: [], worker: []}
        for batch in ([worker], [direct], [direct, worker] * 16, [worker, direct] * 16):
            for topic in batch:
                value = len(expected[topic]) + (1000 if topic == worker else 0)
                pubs[topic].publish(Int32(data=value))
                expected[topic].append(value)
            deadline = monotonic() + 5
            while any(len(h) < len(expected[t]) for h, t in zip(histories, topics)):
                assert monotonic() < deadline, [len(h) for h in histories]
                executor.spin_once(timeout_sec=0.1)
            assert histories == [expected[t] for t in topics], histories
        executor.spin_once(timeout_sec=0.1)
        assert histories == [expected[t] for t in topics], histories
    finally:
        executor.shutdown()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
