# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise the installed crosswalk plotter and its actual ROS/figure behavior."""
import importlib.util
import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest

os.environ['MPLBACKEND'] = 'Agg'
os.environ.setdefault('MPLCONFIGDIR', os.environ.get('TEST_TMPDIR', '/tmp'))
from python_ml_runtime import preload_gnu_unwinder

_unwinder = preload_gnu_unwinder()

from ament_index_python.packages import get_package_share_directory  # noqa: E402
from autoware_internal_debug_msgs.msg import StringStamped  # noqa: E402
from PIL import Image  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import rclpy  # noqa: E402

SOURCE = Path(sys.argv.pop(1)).resolve()
spec = importlib.util.spec_from_file_location('crosswalk_plotter', SOURCE)
plotter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plotter)
PACKAGE = 'autoware_behavior_velocity_crosswalk_module'
TOPIC = '/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/debug/collision_info'


def command():
    share = Path(get_package_share_directory(PACKAGE))
    return str(share.parents[1] / 'lib' / PACKAGE / 'time_to_collision_plotter.py')


def environment(work):
    env = dict(os.environ)
    env['LD_LIBRARY_PATH'] = os.pathsep.join(str(Path(p).resolve())
        for p in env.get('LD_LIBRARY_PATH', '').split(os.pathsep) if p)
    env['MPLCONFIGDIR'] = str(Path(work) / 'matplotlib')
    return env


class CrosswalkPlotter(unittest.TestCase):
    def test_installed_command_help(self):
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run([command(), '--help'], cwd=work, env=environment(work),
                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('--depth', result.stdout)

    def test_ros_payload_renders_trims_and_clears(self):
        rclpy.init()
        node = plotter.TimeToCollisionPlotter(SimpleNamespace(depth=2))
        peer = rclpy.create_node('crosswalk_plotter_fixture')
        publisher = peer.create_publisher(StringStamped, TOPIC, 1)
        executor = rclpy.executors.SingleThreadedExecutor()
        executor.add_node(node)
        executor.add_node(peer)
        try:
            msg = StringStamped(data='lane1,abcd,4.0,2.0,go,')
            deadline = time.monotonic() + 15
            while ('lane1abcd' not in node.time_to_collision_hist
                   or len(node.time_to_collision_hist['lane1abcd']) < 2):
                self.assertLess(time.monotonic(), deadline, 'The real plotting subscription received no collision data')
                publisher.publish(msg)
                executor.spin_once(timeout_sec=0.1)
            node.on_timer()
            history = node.time_to_collision_hist['lane1abcd']
            self.assertLessEqual(len(history), 2)
            self.assertEqual(history[-1], [2.0, 4.0])
            self.assertEqual(node.ax.get_title(), 'Time to collision')
            self.assertTrue(any(line.get_label() == 'lane-1abc' for line in node.ax.lines))
            image = io.BytesIO()
            node.ax.figure.savefig(image, format='png')
            image.seek(0)
            with Image.open(image) as rendered:
                self.assertGreater(rendered.width, 100)
                self.assertTrue(any(hi > lo for lo, hi in rendered.convert('RGB').getextrema()))
            node.on_key(SimpleNamespace(key='c'))
            self.assertEqual(node.time_to_collision_hist, {})
        finally:
            executor.shutdown()
            node.destroy_node()
            peer.destroy_node()
            plt.close('all')
            if rclpy.ok():
                rclpy.shutdown()

    def test_installed_command_receives_and_shuts_down(self):
        rclpy.init()
        peer = rclpy.create_node('crosswalk_plotter_cli_fixture')
        publisher = peer.create_publisher(StringStamped, TOPIC, 1)
        try:
            with tempfile.TemporaryDirectory() as work, tempfile.TemporaryFile(mode='w+') as log:
                process = subprocess.Popen([command(), '--depth', '2'], cwd=work,
                    env=environment(work), stdout=log, stderr=subprocess.STDOUT)
                def output():
                    log.seek(0)
                    return log.read()
                try:
                    deadline = time.monotonic() + 20
                    while publisher.get_subscription_count() == 0:
                        self.assertIsNone(process.poll(), output())
                        self.assertLess(time.monotonic(), deadline, output())
                        rclpy.spin_once(peer, timeout_sec=0.1)
                    for _ in range(10):
                        publisher.publish(StringStamped(data='lane1,abcd,4.0,2.0,go,'))
                        rclpy.spin_once(peer, timeout_sec=0.1)
                        self.assertIsNone(process.poll(), output())
                finally:
                    if process.poll() is None:
                        process.send_signal(signal.SIGINT)
                    try:
                        process.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                        self.fail('Crosswalk plotter shutdown timed out: ' + output())
                self.assertEqual(process.returncode, 0, output())
                self.assertNotIn('Traceback', output())
        finally:
            peer.destroy_node()
            if rclpy.ok():
                rclpy.shutdown()


if __name__ == '__main__':
    unittest.main()
