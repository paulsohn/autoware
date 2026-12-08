#!/usr/bin/env python3

# Copyright 2023 The Autoware Contributors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
import unittest

from ament_index_python import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node
import launch_testing
import pytest
import rclpy
from rclpy.parameter_client import AsyncParameterClient


@pytest.mark.launch_test
def generate_test_description():
    lanelet2_map_path = os.path.join(
        get_package_share_directory("autoware_map_loader"), "test/data/test_map.osm"
    )

    # First launch the map loader node to publish the lanelet2 map
    lanelet2_map_loader = Node(
        package="autoware_map_loader",
        executable="autoware_lanelet2_map_loader",
        parameters=[
            {
                "lanelet2_map_path": lanelet2_map_path,
                "center_line_resolution": 5.0,
                "use_waypoints": True,
                "allow_unsupported_version": True,
                "enable_selected_map_loading": False,
                "lanelet2_map_metadata_path": "",
            }
        ],
    )

    # Then launch the visualizer node
    lanelet2_map_visualizer = Node(
        package="autoware_lanelet2_map_visualizer",
        executable="autoware_lanelet2_map_visualizer",
    )

    context = {}

    return (
        LaunchDescription(
            [
                lanelet2_map_loader,
                lanelet2_map_visualizer,
                launch_testing.actions.ReadyToTest(),
            ]
        ),
        context,
    )


class TestProcessReady(unittest.TestCase):
    def test_nodes_are_ready(self):
        rclpy.init()
        node = rclpy.create_node("lanelet2_map_visualizer_launch_test")
        try:
            for name in ["/lanelet2_map_loader", "/lanelet2_map_visualization"]:
                client = AsyncParameterClient(node, name)
                self.assertTrue(client.wait_for_services(timeout_sec=60.0), name)
                future = client.get_parameters([])
                rclpy.spin_until_future_complete(node, future, timeout_sec=60.0)
                self.assertTrue(future.done(), name + " did not answer its parameter service")
                self.assertIsNone(future.exception())
                self.assertEqual(list(future.result().values), [])
        finally:
            node.destroy_node()
            rclpy.shutdown()


@launch_testing.post_shutdown_test()
class TestProcessOutput(unittest.TestCase):
    def test_exit_code(self, proc_info):
        # Check that process exits with code 0: no error
        launch_testing.asserts.assertExitCodes(proc_info)
