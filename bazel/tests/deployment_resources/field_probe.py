# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Observe edited core resources through the deployed product's fixed entrypoint."""
import os
import re
import time
import unittest

import launch
from launch.actions import ExecuteProcess
import launch_testing
import launch_testing.actions
import launch_testing.asserts
from rcl_interfaces.srv import GetParameters
import rclpy


def generate_test_description():
    product = ExecuteProcess(cmd=[os.environ['CORE_SYSTEM_BUNDLE_LAUNCHER']], output='screen')
    return launch.LaunchDescription([product, launch_testing.actions.ReadyToTest()]), {'product': product}


class TestFieldEdits(unittest.TestCase):
    def test_controller_parameters_and_launch_selection(self):
        rclpy.init()
        node = rclpy.create_node('field_resource_peer')
        try:
            def wait(condition):
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    if condition():
                        return
                    rclpy.spin_once(node, timeout_sec=0.05)
                self.fail('Edited core resources did not reach their behavior gate')

            def names():
                return {ns.rstrip('/') + '/' + name for name, ns in node.get_node_names_and_namespaces()}

            expected = {
                '/map/pointcloud_map_loader',
                '/perception/object_recognition/euclidean_cluster',
                '/localization/pose_estimator/ndt_scan_matcher',
                '/planning/mission_planning/mission_planner',
                '/planning/scenario_planning/lane_driving/behavior_planning/path_generator',
                '/control/simple_pure_pursuit', '/robot_state_publisher',
            }
            api = '/adapi/node/interface'
            enabled = os.environ['FIELD_EXPECT_API'] == 'true'
            wait(lambda: expected <= names() and (not enabled or api in names()))
            client = node.create_client(GetParameters, '/control/simple_pure_pursuit/get_parameters')
            wait(client.service_is_ready)
            future = client.call_async(GetParameters.Request(names=['lookahead_gain', 'wheel_base']))
            wait(future.done)
            self.assertIsNone(future.exception())
            values = future.result().values
            self.assertAlmostEqual(values[0].double_value, 1.25)
            self.assertAlmostEqual(values[1].double_value, 2.79)
            # Keep observing after the other groups are ready to exclude delayed API startup.
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                rclpy.spin_once(node, timeout_sec=0.1)
                self.assertEqual(api in names(), enabled)
            self.assertEqual('/api/interface/version' in dict(node.get_service_names_and_types()), enabled)
        finally:
            node.destroy_node()
            rclpy.shutdown()


@launch_testing.post_shutdown_test()
class TestShutdown(unittest.TestCase):
    def test_product_and_children_exit_cleanly(self, proc_info, proc_output, product):
        launch_testing.asserts.assertExitCodes(proc_info)
        output = ''.join(event.text.decode() for event in proc_output[product])
        self.assertNotIn('process has died', output)
        self.assertNotIn('failed to terminate', output)
        started = set(re.findall(r'\[([^\[\]]+)\]: process started with pid', output))
        stopped = set(re.findall(r'\[([^\[\]]+)\]: process has finished cleanly', output))
        self.assertTrue(started, 'No deployed child startup reports')
        self.assertEqual(started, stopped, 'Deployed children did not all exit cleanly')
