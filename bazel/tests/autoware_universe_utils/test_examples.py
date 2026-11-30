# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run the installed upstream examples and observe their public output."""

from contextlib import contextmanager
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import time
import unittest

from ament_index_python.packages import get_package_prefix
import rclpy
from tier4_debug_msgs.msg import ProcessingTimeTree


def executable(name):
    return str(Path(get_package_prefix('autoware_universe_utils')) /
               'lib/autoware_universe_utils' / name)


@contextmanager
def example(name):
    with tempfile.TemporaryFile(mode='w+') as log:
        process = subprocess.Popen([executable(name)], stdout=log, stderr=subprocess.STDOUT)

        def output():
            log.seek(0)
            return log.read()

        try:
            yield process, output
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise AssertionError('Example did not stop: ' + output())
            if process.returncode != 0:
                raise AssertionError('Example failed: ' + output())


class Examples(unittest.TestCase):
    def test_cache_example_finishes_all_inputs(self):
        result = subprocess.run([executable('example_lru_cache')], capture_output=True,
                                text=True, timeout=30, check=True)
        rows = re.findall(r'^(\d+)\s+(\d+)\s+(\d+)\s*$', result.stdout, re.MULTILINE)
        self.assertEqual([int(row[0]) for row in rows], list(range(30, 41)))

    def test_polling_example_receives_its_publisher(self):
        with example('example_polling_subscriber') as (process, output):
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                self.assertIsNone(process.poll(), output())
                if "I heard: 'Hello from publisher node'" in output():
                    break
                time.sleep(0.1)
            self.assertIn("I heard: 'Hello from publisher node'", output())

    def test_time_keeper_publishes_nested_report(self):
        rclpy.init()
        peer = rclpy.create_node('time_keeper_example_peer')
        reports = []
        peer.create_subscription(ProcessingTimeTree, 'processing_time', reports.append, 1)
        try:
            with example('example_time_keeper') as (process, output):
                deadline = time.monotonic() + 15
                while not reports and time.monotonic() < deadline:
                    self.assertIsNone(process.poll(), output())
                    rclpy.spin_once(peer, timeout_sec=0.1)
                self.assertTrue(reports, output())
                nodes = {node.name: node for node in reports[-1].nodes}
                self.assertEqual(set(nodes), {'func_a', 'func_b', 'func_c'})
                self.assertEqual(nodes['func_b'].parent_id, nodes['func_a'].id)
                self.assertEqual(nodes['func_c'].parent_id, nodes['func_b'].id)
                for name, node in nodes.items():
                    self.assertEqual(node.comment, 'This is a comment for ' + name)
                    self.assertGreaterEqual(node.processing_time, 0)
        finally:
            peer.destroy_node()
            rclpy.shutdown()


if __name__ == '__main__':
    unittest.main()
