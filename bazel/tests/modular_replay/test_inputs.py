# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Read the pinned real recording through Lyrical and qualify its replay boundary."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

from rclpy.serialization import deserialize_message
from rosgraph_msgs.msg import Clock
from rosidl_runtime_py.utilities import get_message
import rclpy
from rclpy.qos import QoSProfile, ReliabilityPolicy
import rosbag2_py

from bazel.tests.modular_replay.inspect_bag import inspect, stamp_ns

METADATA, EXPECTED, CLI = [Path(arg).resolve() for arg in sys.argv[1:]]
del sys.argv[1:]


class ReplayInputs(unittest.TestCase):
    def test_recorded_inputs_publish_through_native_player(self):
        expected = json.loads(EXPECTED.read_text())
        rclpy.init()
        node = rclpy.create_node('recorded_input_peer')
        received = Counter()
        qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
        for topic, item in expected['topics'].items():
            node.create_subscription(get_message(item['recorded_type']), topic,
                                     lambda message, name=topic: received.update([name]), qos)
        try:
            with tempfile.TemporaryFile(mode='w+') as log:
                process = subprocess.Popen(
                    [str(CLI), 'bag', 'play', str(METADATA.parent), '--rate', '5', '--delay', '2',
                     '--read-ahead-queue-size', '50', '--disable-keyboard-controls',
                     '--progress-bar-update-rate', '0'], stdout=log, stderr=subprocess.STDOUT)
                try:
                    deadline = time.monotonic() + 35
                    while time.monotonic() < deadline and (process.poll() is None or set(received) != set(expected['topics'])):
                        rclpy.spin_once(node, timeout_sec=0.05)
                    if process.poll() is None:
                        process.send_signal(signal.SIGINT)
                        process.wait(timeout=10)
                    log.seek(0)
                    output = log.read()
                    self.assertEqual(process.returncode, 0, output)
                    self.assertEqual(set(received), set(expected['topics']), output)
                    self.assertNotIn('Ignoring a topic', output)
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait()
        finally:
            node.destroy_node()
            rclpy.shutdown()

    def test_database_metadata_and_message_schemas(self):
        self.assertEqual(inspect(METADATA), json.loads(EXPECTED.read_text()))

    def test_original_bag_readable_by_lyrical(self):
        reader = rosbag2_py.SequentialReader()
        reader.open(rosbag2_py.StorageOptions(uri=str(METADATA.parent), storage_id='sqlite3'),
                    rosbag2_py.ConverterOptions('', ''))
        counts = Counter()
        previous = 0
        while reader.has_next():
            topic, data, timestamp, _ = reader.read_next_ext()
            self.assertGreaterEqual(timestamp, previous)
            self.assertTrue(data)
            counts[topic] += 1
            previous = timestamp
        expected = json.loads(EXPECTED.read_text())
        self.assertEqual(dict(counts), {name: item['count'] for name, item in expected['topics'].items()})
        self.assertEqual(sum(counts.values()), 8262)

    def test_recorded_clock_is_the_sensor_timebase(self):
        expected = json.loads(EXPECTED.read_text())
        database = METADATA.with_name('sample-rosbag_0.db3')
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
            clock = [stamp_ns(deserialize_message(data, Clock).clock) for data, in db.execute(
                'SELECT m.data FROM messages m JOIN topics t ON t.id=m.topic_id '
                'WHERE t.name="/clock" ORDER BY m.timestamp,m.id')]
        self.assertEqual(clock, sorted(clock))
        self.assertGreater(clock[-1] - clock[0], 29_000_000_000)
        self.assertGreater(expected['start_ns'] - clock[0], 28_000_000_000_000_000)
        for name, item in expected['topics'].items():
            if 'first_stamp_ns' in item:
                self.assertLess(abs(item['first_stamp_ns'] - clock[0]), 1_000_000_000, name)
                self.assertLess(abs(item['last_stamp_ns'] - clock[-1]), 1_000_000_000, name)
        for side in ('left', 'right', 'top'):
            item = expected['topics']['/sensing/lidar/' + side + '/velodyne_packets']
            self.assertEqual(item['frame'], 'velodyne_' + side)
            self.assertEqual(item['packet_bytes'], 1206)
            self.assertGreater(item['first_packet_count'], 0)
        self.assertFalse(any(name.startswith(('/localization/', '/perception/', '/planning/', '/tf'))
                             for name in expected['topics']))


if __name__ == '__main__':
    unittest.main()
