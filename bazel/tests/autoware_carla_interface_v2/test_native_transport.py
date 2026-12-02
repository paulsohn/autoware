# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Actual CARLA native ROS 2 sensors and control against the selected Lyrical graph."""
from collections import Counter
import json
import math
import os
from pathlib import Path
import struct
import time

from autoware_control_msgs.msg import Control
from autoware_vehicle_msgs.msg import ControlModeReport, SteeringReport, VelocityReport
from geometry_msgs.msg import PoseWithCovarianceStamped
import pytest
import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import Imu, PointCloud2, PointField

from autoware_carla_interface_v2.node import CarlaAutowareNode


def _stamp(message):
    if isinstance(message, Clock):
        value = message.clock
    elif hasattr(message, "header"):
        value = message.header.stamp
    else:
        value = message.stamp
    return value.sec * 1_000_000_000 + value.nanosec


@pytest.fixture
def nodes():
    rclpy.init()
    bridge = CarlaAutowareNode(parameter_overrides=[
        Parameter("host", value=os.environ["CARLA_HOST"]),
        Parameter("port", value=int(os.environ["CARLA_PORT"])),
        Parameter("timeout", value=60.0),
        Parameter("no_rendering_mode", value=True),
        Parameter("vehicle_interface", value="native"),
        Parameter("sensor_kit_file", value=os.environ["CARLA_SENSOR_KIT"]),
        Parameter("spawn_index", value=0),
    ])
    peer = rclpy.create_node("carla_native_transport_peer")
    executor = SingleThreadedExecutor()
    executor.add_node(bridge)
    executor.add_node(peer)
    try:
        yield bridge, peer, executor
    finally:
        world = bridge._world
        owned = {actor.id for actor in bridge._spawned}
        if bridge._ego is not None and bridge._spawned_ego:
            owned.add(bridge._ego.id)
        bridge.shutdown()
        if world is not None:
            # shutdown() has stopped the bridge tick thread and restored the world.
            if world.get_settings().synchronous_mode:
                world.tick()
            else:
                world.wait_for_tick()
        remaining = sorted(owned.intersection(actor.id for actor in world.get_actors())) if world else []
        output = Path(os.environ["TEST_UNDECLARED_OUTPUTS_DIR"])
        (output / "carla_cleanup.json").write_text(json.dumps({
            "owned_actor_ids": sorted(owned), "remaining_actor_ids": remaining,
        }, indent=2) + "\n")
        executor.shutdown()
        peer.destroy_node()
        bridge.destroy_node()
        rclpy.shutdown()
        assert not remaining, f"Owned CARLA actors survived fixture shutdown: {remaining}"


def test_native_sensors_clock_and_control(nodes):
    bridge, peer, executor = nodes
    latest, stamps = {}, {}
    counts = Counter()
    motion, azimuth = [], {}

    def receive(key, message):
        latest[key] = message
        stamps.setdefault(key, []).append(_stamp(message))
        counts[key] += 1

    sensor_qos = QoSProfile(depth=5, reliability=ReliabilityPolicy.BEST_EFFORT)
    status_qos = QoSProfile(depth=5, reliability=ReliabilityPolicy.RELIABLE)
    topics = [
        ("clock", Clock, "/clock", sensor_qos),
        ("cloud", PointCloud2, "/sensing/lidar/top/pointcloud_raw_ex", sensor_qos),
        ("imu", Imu, "/sensing/imu/tamagawa/imu_raw", sensor_qos),
        ("gnss", PoseWithCovarianceStamped, "/sensing/gnss/pose_with_covariance", sensor_qos),
        ("velocity", VelocityReport, "/vehicle/status/velocity_status", status_qos),
        ("steering", SteeringReport, "/vehicle/status/steering_status", status_qos),
        ("mode", ControlModeReport, "/vehicle/status/control_mode", status_qos),
    ]
    subscriptions = [
        peer.create_subscription(kind, topic, lambda message, key=key: receive(key, message), qos)
        for key, kind, topic, qos in topics
    ]

    def wait_for(predicate, description, timeout=20.0, publish=None):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if publish is not None:
                publish()
            executor.spin_once(timeout_sec=0.05)
            if predicate():
                return
        pytest.fail(f"Timed out waiting for {description}; received {dict(counts)}")

    def publish_command(publisher, speed, acceleration):
        command = Control()
        command.stamp = latest["clock"].clock
        command.lateral.stamp = command.stamp
        command.longitudinal.stamp = command.stamp
        command.longitudinal.velocity = speed
        command.longitudinal.acceleration = acceleration
        command.longitudinal.is_defined_acceleration = True
        publisher.publish(command)

    try:
        bridge.start()
        assert bridge._vehicle_interface is None, "The client fallback must not supply native status/control"
        wait_for(
            lambda: all(counts[key] >= 3 for key, *_ in topics),
            "native clock, LiDAR, IMU, GNSS and vehicle reports",
            timeout=40.0,
        )
        for key, values in stamps.items():
            assert values[-1] > values[0] >= 0, (key, values)
            assert values == sorted(values), f"{key} timestamps go backwards"
        assert latest["cloud"].header.frame_id == "velodyne_top"
        assert latest["imu"].header.frame_id == "tamagawa/imu_link"
        assert latest["mode"].mode == ControlModeReport.AUTONOMOUS

        cloud = latest["cloud"]
        expected = [
            ("x", 0, PointField.FLOAT32), ("y", 4, PointField.FLOAT32),
            ("z", 8, PointField.FLOAT32), ("intensity", 12, PointField.UINT8),
            ("return_type", 13, PointField.UINT8), ("channel", 14, PointField.UINT16),
            ("azimuth", 16, PointField.FLOAT32), ("elevation", 20, PointField.FLOAT32),
            ("distance", 24, PointField.FLOAT32), ("time_stamp", 28, PointField.UINT32),
        ]
        assert [(field.name, field.offset, field.datatype) for field in cloud.fields] == expected
        assert all(field.count == 1 for field in cloud.fields)
        assert cloud.point_step == 32 and cloud.width * cloud.height > 0
        assert not cloud.is_bigendian
        assert len(cloud.data) == cloud.row_step * cloud.height
        for offset in range(0, min(len(cloud.data), 32 * 100), 32):
            point = struct.unpack_from("<fffBBHfffI", cloud.data, offset)
            assert all(math.isfinite(value) for value in (*point[:3], *point[6:9]))
            assert 0 <= point[5] < 16
            assert point[8] > 0 and point[9] == 0

        previous, steps = {}, []
        for offset in range(0, len(cloud.data), cloud.point_step):
            channel = struct.unpack_from("<H", cloud.data, offset + 14)[0]
            angle = struct.unpack_from("<f", cloud.data, offset + 16)[0]
            assert 0.0 <= angle < 2 * math.pi, (channel, angle)
            if channel in previous:
                steps.append(math.remainder(angle - previous[channel], 2 * math.pi))
            previous[channel] = angle
        assert len(steps) > 100
        azimuth = {
            "pairs": len(steps),
            "increasing_fraction": sum(step > 0 for step in steps) / len(steps),
        }
        assert azimuth["increasing_fraction"] > 0.95, azimuth

        for durability in (DurabilityPolicy.VOLATILE, DurabilityPolicy.TRANSIENT_LOCAL):
            publisher = peer.create_publisher(Control, "/control/command/control_cmd", QoSProfile(
                depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=durability,
            ))
            try:
                wait_for(lambda: publisher.get_subscription_count() > 0, "native control subscription")
                location = bridge._ego.get_location()
                start = (location.x, location.y, location.z)
                wait_for(
                    lambda: abs(latest["velocity"].longitudinal_velocity) > 0.5,
                    f"vehicle acceleration with {durability.name}",
                    publish=lambda: publish_command(publisher, 2.0, 1.0),
                )
                location = bridge._ego.get_location()
                distance = math.dist(start, (location.x, location.y, location.z))
                assert distance > 0.1, f"No physical motion observed: {distance}"
                wait_for(
                    lambda: abs(latest["velocity"].longitudinal_velocity) < 0.1,
                    f"vehicle braking with {durability.name}",
                    publish=lambda: publish_command(publisher, 0.0, -4.0),
                )
                motion.append({"durability": durability.name, "motion_m": distance, "stopped": True})
            finally:
                peer.destroy_publisher(publisher)
    finally:
        report = {
            "received": dict(counts),
            "last_stamps_ns": {key: values[-1] for key, values in stamps.items()},
            "motion": motion, "azimuth": azimuth,
        }
        output = Path(os.environ["TEST_UNDECLARED_OUTPUTS_DIR"])
        (output / "carla_native_transport.json").write_text(json.dumps(report, indent=2) + "\n")
        for subscription in subscriptions:
            peer.destroy_subscription(subscription)
