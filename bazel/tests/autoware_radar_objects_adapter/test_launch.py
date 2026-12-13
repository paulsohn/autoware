# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise the installed radar adapter, including its remaps and executor selection."""
from pathlib import Path
import time
import unittest

from ament_index_python.packages import get_package_share_directory
from autoware_perception_msgs.msg import DetectedObjects, TrackedObjects
from autoware_sensing_msgs.msg import RadarFieldInfo, RadarInfo, RadarObjects
from cie_config_msgs.msg import CallbackGroupInfo
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import AnyLaunchDescriptionSource
import launch_testing
import launch_testing.actions
import launch_testing.asserts
import pytest
import rclpy
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.utilities import get_rmw_implementation_identifier


@pytest.mark.launch_test
def generate_test_description():
    share = Path(get_package_share_directory("autoware_radar_objects_adapter"))
    source = AnyLaunchDescriptionSource(str(share / "launch/radar_objects_adapter.launch.xml"))
    return LaunchDescription([IncludeLaunchDescription(source), launch_testing.actions.ReadyToTest()])


class TestRadar(unittest.TestCase):
    def test_frame(self):
        with rclpy.init():
            node = rclpy.create_node("radar_integration_peer")
            try:
                infos = node.create_publisher(RadarInfo, "/radar_info", qos_profile_sensor_data)
                scans = node.create_publisher(RadarObjects, "/radar_objects", qos_profile_sensor_data)
                detections, tracks, announcements = [], [], []
                node.create_subscription(DetectedObjects, "/detections", detections.append, 10)
                node.create_subscription(TrackedObjects, "/tracks", tracks.append, 10)
                native = get_rmw_implementation_identifier() == "rmw_agnocast"
                if native:
                    node.create_subscription(
                        CallbackGroupInfo, "/cie_thread_configurator/callback_group_info",
                        announcements.append, QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL),
                    )
                info = RadarInfo()
                for name in ("existence_probability", "position_x", "position_y", "velocity_x",
                             "velocity_y", "acceleration_x", "acceleration_y", "orientation"):
                    field = RadarFieldInfo()
                    field.field_name.data = name
                    info.object_fields_info.append(field)
                scan = RadarObjects()
                scan.header.frame_id = "radar_front"
                scan.header.stamp.sec = 73
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    if infos.get_subscription_count() and scans.get_subscription_count():
                        infos.publish(info)
                        scans.publish(scan)
                    rclpy.spin_once(node, timeout_sec=0.1)
                    isolated = any("/radar_objects_adapter@" in a.callback_group_id and a.thread_id > 0
                                   for a in announcements)
                    if detections and tracks and (not native or isolated):
                        break
                else:
                    self.fail(f"Missing radar output or executor announcement: "
                              f"detections={len(detections)}, tracks={len(tracks)}, CIE={announcements}")
                for msg in (detections[-1], tracks[-1]):
                    self.assertEqual(msg.header, scan.header)
                    self.assertEqual(len(msg.objects), 0)
            finally:
                node.destroy_node()


@launch_testing.post_shutdown_test()
class TestShutdown(unittest.TestCase):
    def test_exit(self, proc_info):
        launch_testing.asserts.assertExitCodes(proc_info, allowable_exit_codes=[0])
