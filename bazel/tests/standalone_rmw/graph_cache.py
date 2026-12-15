# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Verify discovery after a warm query, graceful removal and abrupt publisher exit."""
import multiprocessing
import os
import signal
import time

import rclpy
from rclpy.utilities import get_rmw_implementation_identifier
from std_msgs.msg import String


def publish(topic, control):
    rclpy.init()
    node = rclpy.create_node('graph_cache_publisher')
    try:
        node.create_publisher(String, topic, 1)
        control.send('ready')
        control.recv()
    finally:
        node.destroy_node()
        rclpy.shutdown()


def expect_count(nodes, topic, expected):
    deadline = time.monotonic() + 5
    while True:
        counts = [node.count_publishers(topic) for node in nodes]
        if counts == [expected] * len(nodes):
            return
        if time.monotonic() >= deadline:
            raise AssertionError(f'{topic}: expected {expected} publishers, saw {counts}')
        time.sleep(0.02)


def main():
    assert get_rmw_implementation_identifier() == 'rmw_agnocast'
    rclpy.init()
    nodes = [rclpy.create_node(f'graph_cache_observer_{i}') for i in range(2)]
    topic = f'/graph_cache_test_{os.getpid()}'
    ctx = multiprocessing.get_context('spawn')
    try:
        expect_count(nodes, topic, 0)
        for kill in (False, True):
            parent, child = ctx.Pipe()
            actor = ctx.Process(target=publish, args=(topic, child))
            actor.start()
            child.close()
            try:
                assert parent.poll(10) and parent.recv() == 'ready'
                expect_count(nodes, topic, 1)
                if kill:
                    actor.kill()
                else:
                    parent.send('stop')
                actor.join(timeout=5)
                assert actor.exitcode == (-signal.SIGKILL if kill else 0), actor.exitcode
                expect_count(nodes, topic, 0)
            finally:
                if actor.is_alive():
                    actor.kill()
                    actor.join()
                parent.close()
    finally:
        for node in nodes:
            node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
