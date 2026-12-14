# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Check process and component launch for RMW-backed registrations."""
from unittest import TestCase, main
from unittest.mock import patch

from autoware_agnocast_wrapper.actions import AutowareNode
from autoware_agnocast_wrapper.actions import autoware_node
from launch import LaunchContext
from launch_ros.actions import LoadComposableNodes, Node


class MiddlewareLaunch(TestCase):
    @patch.object(autoware_node, "get_resource", return_value=("fixture::Node;rmw", "/fixture"))
    def test_process_inherits_transport_and_component_keeps_container(self, resource):
        context = LaunchContext()
        for implementation in ("rmw_agnocast", "rmw_cyclonedds_cpp"):
            with self.subTest(implementation=implementation), patch.dict(
                "os.environ", RMW_IMPLEMENTATION=implementation, ENABLE_AGNOCAST="1"
            ):
                (process,) = AutowareNode(package="fixture", executable="node").execute(context)
                self.assertIsInstance(process, Node)
                self.assertFalse(process.additional_env)
                (load,) = AutowareNode(
                    package="fixture", executable="node", target="/container"
                ).execute(context)
                self.assertIsInstance(load, LoadComposableNodes)
        resource.assert_called_with("autoware_node_plugins", "fixture__node")


if __name__ == "__main__":
    main()
