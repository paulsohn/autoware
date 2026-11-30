# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
import time
import unittest

import launch
import launch_testing
import launch_testing.actions
import launch_testing.asserts
from launch_ros.actions import Node
from autoware_adapi_v1_msgs.msg import OperationModeState
from geometry_msgs.msg import PoseWithCovarianceStamped, TwistWithCovarianceStamped
from nav_msgs.msg import Odometry
import pytest
import rclpy
from rclpy.qos import QoSProfile, DurabilityPolicy
from tf2_msgs.msg import TFMessage


@pytest.mark.launch_test
def generate_test_description():
    actions = [Node(package="autoware_carla_interface", executable="carla_state_publisher", parameters=[{"max_time_diff_sec": 0.2}], output="screen")]
    for mode in ["AUTONOMOUS", "STOP", "LOCAL", "REMOTE", "UNKNOWN"]:
        actions.append(Node(package="autoware_carla_interface", executable="carla_operation_mode_publisher", name="mode_" + mode.lower(), parameters=[{"mode": mode, "publish_rate_hz": 20.0}], output="screen"))
    return launch.LaunchDescription([*actions, launch_testing.actions.ReadyToTest()])


class NodeTest(unittest.TestCase):
    def setUp(self):
        rclpy.init()
        self.node = rclpy.create_node("carla_native_node_peer")

    def tearDown(self):
        self.node.destroy_node()
        rclpy.shutdown()

    def wait(self, predicate, timeout=5):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=0.01)
            if predicate():
                return True
        return predicate()

    def test_pose_twist_readiness_timestamp_rejection_and_recovery(self):
        pose_pub = self.node.create_publisher(PoseWithCovarianceStamped, "/carla_state_publisher/input/pose_with_covariance", 10)
        twist_pub = self.node.create_publisher(TwistWithCovarianceStamped, "/carla_state_publisher/input/twist_with_covariance", 10)
        odometry, transforms = [], []
        self.node.create_subscription(Odometry, "/carla_state_publisher/output/odometry", odometry.append, 10)
        self.node.create_subscription(TFMessage, "/tf", transforms.append, 10)
        self.assertTrue(self.wait(lambda: pose_pub.get_subscription_count() and twist_pub.get_subscription_count()))
        pose = PoseWithCovarianceStamped()
        pose.header.stamp.sec = 10
        pose.pose.pose.position.x = 12.5
        pose.pose.pose.orientation.w = 1.0
        pose.pose.covariance[0] = 0.4
        pose_pub.publish(pose)
        self.assertFalse(self.wait(lambda: bool(odometry), 0.2))
        twist = TwistWithCovarianceStamped()
        twist.header.stamp.sec = 11
        twist.twist.twist.linear.x = 3.5
        twist.twist.covariance[0] = 0.2
        twist_pub.publish(twist)
        self.assertFalse(self.wait(lambda: bool(odometry), 0.2))
        twist.header.stamp.sec = 10
        twist.header.stamp.nanosec = 10000000
        twist_pub.publish(twist)
        self.assertTrue(self.wait(lambda: bool(odometry) and bool(transforms)))
        msg = odometry[-1]
        self.assertEqual(msg.header.stamp, pose.header.stamp)
        self.assertEqual((msg.header.frame_id, msg.child_frame_id), ("map", "base_link"))
        self.assertEqual(msg.pose, pose.pose)
        self.assertEqual(msg.twist, twist.twist)
        tf = transforms[-1].transforms[0]
        self.assertEqual(tf.transform.translation.x, 12.5)
        self.assertEqual(tf.child_frame_id, "base_link")

    def test_all_operation_modes_flags_and_invalid_fallback(self):
        found = {}
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        for mode in ["AUTONOMOUS", "STOP", "LOCAL", "REMOTE", "UNKNOWN"]:
            self.node.create_subscription(OperationModeState, "/mode_" + mode.lower() + "/output/state", lambda msg, mode=mode: found.__setitem__(mode, msg), qos)
        self.assertTrue(self.wait(lambda: len(found) == 5))
        for name, msg in found.items():
            self.assertEqual(msg.mode, getattr(OperationModeState, "AUTONOMOUS" if name == "UNKNOWN" else name))
            self.assertTrue(msg.is_autoware_control_enabled)
            self.assertFalse(msg.is_in_transition)
            self.assertTrue(msg.is_autonomous_mode_available)
            self.assertTrue(msg.is_stop_mode_available)
            self.assertFalse(msg.is_local_mode_available)
            self.assertFalse(msg.is_remote_mode_available)


@launch_testing.post_shutdown_test()
class ShutdownTest(unittest.TestCase):
    def test_exit(self, proc_info):
        launch_testing.asserts.assertExitCodes(proc_info)
