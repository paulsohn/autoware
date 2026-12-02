# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""One bounded modular Autoware drive with native sensor inputs and evaluator truth."""
from collections import Counter
import json
import math
import os
from pathlib import Path
import signal
import struct
import subprocess
import time

from ament_index_python.packages import get_package_share_directory
from autoware_adapi_v1_msgs.msg import LocalizationInitializationState, OperationModeState, RouteState
from autoware_adapi_v1_msgs.srv import ChangeOperationMode, SetRoutePoints
from autoware_control_msgs.msg import Control
from autoware_perception_msgs.msg import PredictedObjects
from autoware_planning_msgs.msg import Trajectory
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav_msgs.msg import Odometry
import pytest
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import PointCloud2
from tier4_system_msgs.msg import DiagGraphStatus, DiagGraphStruct

from autoware_carla_interface_v2.node import from_carla_transform
from autoware_carla_interface_v2.sensor_kit import load_sensor_kit
from test_native_transport import nodes  # noqa: F401


def test_modular_product_closed_loop(nodes):
    bridge, peer, executor = nodes
    output = Path(os.environ["TEST_UNDECLARED_OUTPUTS_DIR"])
    log_path = output / "product.log"
    latest, counts, milestones = {}, Counter(), []
    diagnostics, clouds = {}, {}
    graph = {}
    samples = []
    last_sample = 0.0
    process, obstacle = None, None
    seed, start_xy = None, None
    retained = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)

    def receive(key, message):
        latest[key] = message
        counts[key] += 1
        if key == "diagnostics":
            for status in message.status:
                diagnostics[status.name] = {
                    "level": status.level[0] if isinstance(status.level, bytes) else status.level,
                    "message": status.message,
                    "values": {item.key: item.value for item in status.values},
                }

        if key == "graph_status" and "graph_struct" in latest:
            for node, status in zip(latest["graph_struct"].nodes, message.nodes):
                level = status.level[0] if isinstance(status.level, bytes) else status.level
                graph[node.path] = level

        if isinstance(message, PointCloud2):
            fields = {field.name: field.offset for field in message.fields}
            angles = []
            if "azimuth" in fields and "channel" in fields:
                for offset in range(0, min(len(message.data), message.point_step * 256), message.point_step):
                    channel = struct.unpack_from("<H", message.data, offset + fields["channel"])[0]
                    if channel == 0:
                        angles.append(struct.unpack_from("<f", message.data, offset + fields["azimuth"])[0])
            clouds[key] = {
                "points": message.width * message.height,
                "frame": message.header.frame_id,
                "azimuth_step": [
                    math.remainder(b - a, 2 * math.pi)
                    for a, b in zip(angles, angles[1:])
                ][:8],
            }

    topics = [
        ("graph_struct", DiagGraphStruct, "/diagnostics_graph/struct", retained),
        ("graph_status", DiagGraphStatus, "/diagnostics_graph/status", qos_profile_sensor_data),
        ("clock", Clock, "/clock", qos_profile_sensor_data),
        ("raw_cloud", PointCloud2, "/sensing/lidar/top/pointcloud_raw_ex", qos_profile_sensor_data),
        ("self_cloud", PointCloud2, "/sensing/lidar/top/self_cropped/pointcloud_ex", qos_profile_sensor_data),
        ("mirror_cloud", PointCloud2, "/sensing/lidar/top/mirror_cropped/pointcloud_ex", qos_profile_sensor_data),
        ("rectified_cloud", PointCloud2, "/sensing/lidar/top/rectified/pointcloud_ex", qos_profile_sensor_data),
        ("downsample_cloud", PointCloud2, "/localization/util/downsample/pointcloud", qos_profile_sensor_data),
        ("cloud", PointCloud2, "/sensing/lidar/concatenated/pointcloud", qos_profile_sensor_data),
        ("ndt", PoseWithCovarianceStamped, "/localization/pose_estimator/pose_with_covariance", qos_profile_sensor_data),
        ("odometry", Odometry, "/localization/kinematic_state", qos_profile_sensor_data),
        ("objects", PredictedObjects, "/perception/object_recognition/objects", qos_profile_sensor_data),
        ("trajectory", Trajectory, "/planning/trajectory", qos_profile_sensor_data),
        ("control", Control, "/control/command/control_cmd", qos_profile_sensor_data),
        ("diagnostics", DiagnosticArray, "/diagnostics", qos_profile_sensor_data),
        ("localization", LocalizationInitializationState, "/api/localization/initialization_state", retained),
        ("operation", OperationModeState, "/api/operation_mode/state", retained),
        ("route", RouteState, "/api/routing/state", retained),
    ]
    subscriptions = [
        peer.create_subscription(kind, topic, lambda msg, key=key: receive(key, msg), qos)
        for key, kind, topic, qos in topics
    ]

    def fail(description):
        context = {key: str(latest.get(key))[:1100] for key in ("localization", "operation", "route")}
        tail = log_path.read_text(errors="replace")[-9000:] if log_path.exists() else ""
        relevant = {
            name: value for name, value in diagnostics.items()
            if any(key in name for key in ("ndt", "scan_matching", "ekf", "initial"))
        }
        pytest.fail(
            f"{description}; received={dict(counts)}; states={context}; "
            f"clouds={clouds}; graph={graph}; localization_diagnostics={relevant}\n{tail}"
        )

    def wait_for(predicate, description, timeout=100.0):
        nonlocal last_sample
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            executor.spin_once(timeout_sec=0.05)
            if process is not None and process.poll() is not None:
                fail(f"Product exited with {process.returncode}: {description}")
            if "odometry" in latest and time.monotonic() - last_sample >= 1.0:
                last_sample = time.monotonic()
                position = latest["odometry"].pose.pose.position
                sample = {
                    "stage": description,
                    "truth_xy": ground_truth_xy(),
                    "estimated_xy": [position.x, position.y],
                    "speed": latest["odometry"].twist.twist.linear.x,
                    "obstacle_distance": math.dist(ground_truth_xy(), obstacle_xy),
                    "goal_distance": math.dist(ground_truth_xy(), (goal.x, goal.y)),
                    "autonomous_health": graph.get("/autoware/modes/autonomous"),
                }
                samples.append(sample)
                if len(samples) % 10 == 0:
                    print(json.dumps(sample), flush=True)
            if predicate():
                milestones.append(description)
                print(description, flush=True)
                return
        fail("Timed out: " + description)

    def call(kind, name, request):
        client = peer.create_client(kind, name)
        try:
            wait_for(client.service_is_ready, "Service ready " + name)
            future = client.call_async(request)
            wait_for(future.done, "Response received " + name)
            assert future.exception() is None, str(future.exception())
            response = future.result()
            assert response.status.success, str(response.status)
            return response
        finally:
            peer.destroy_client(client)

    def ground_truth_xy():
        location = bridge._ego.get_location()
        return location.x, -location.y

    def displacement():
        return math.dist(ground_truth_xy(), start_xy)

    try:
        map_share = Path(get_package_share_directory("autoware_carla_map_asset"))
        bridge.set_parameters([
            Parameter("time_scale", value=0.2),
            Parameter("spawn_index", value=10),
            Parameter("traffic_light.publish", value=True),
            Parameter("traffic_light.topic", value="/perception/traffic_light_recognition/traffic_signals"),
            Parameter("traffic_light.map_path", value=str(map_share / "lanelet2_map.osm")),
        ])
        bridge.start()
        lidar = bridge._world.get_blueprint_library().find("sensor.lidar.ray_cast")
        required = ("azimuth_direction", "azimuth_range_start", "azimuth_range_end")
        assert all(lidar.has_attribute(name) for name in required), (
            "The selected CARLA server lacks the LiDAR azimuth attributes from "
            "carla-simulator/carla#10206; its native clouds cannot pass Autoware's ring filter"
        )
        wait_for(lambda: counts["clock"] >= 15, "Native sensors are ticking")
        start_xy = ground_truth_xy()
        kit = load_sensor_kit(os.environ["CARLA_SENSOR_KIT"])
        pose = from_carla_transform(bridge._ego.get_transform()).compose(kit.base_link)
        seed = [pose.x, pose.y, pose.z, 0.0, 0.0, math.sin(pose.yaw / 2), math.cos(pose.yaw / 2)]
        world = bridge._world
        waypoint = world.get_map().get_waypoint(bridge._ego.get_location())
        destination = waypoint.next(30.0)[0]
        blocking_point = waypoint.next(18.0)[0]
        assert not waypoint.is_junction and not destination.is_junction
        assert abs(math.remainder(
            destination.transform.rotation.yaw - waypoint.transform.rotation.yaw, 360.0
        )) < 2.0, "The bounded scenario requires a straight road"
        goal = from_carla_transform(destination.transform)
        blueprint = world.get_blueprint_library().find("vehicle.lincoln.mkz")
        blueprint.set_attribute("role_name", "evaluation_obstacle")
        blueprint.set_attribute("ros2_autoware_control", "false")
        transform = blocking_point.transform
        transform.location.z += 0.5
        obstacle = world.try_spawn_actor(blueprint, transform)
        assert obstacle is not None, "Could not spawn the evaluated obstacle"
        obstacle_xy = transform.location.x, -transform.location.y
        # Both actors are MKZs; require clear space between their bodies.
        stop_separation = 2 * bridge._ego.bounding_box.extent.x + 0.5

        with log_path.open("w") as log:
            command = [
                str(Path(os.environ["CARLA_PRODUCT"]).resolve()),
                str(Path(os.environ["CARLA_PRODUCT_LAUNCH"]).resolve()),
                "initial_pose:=" + str(seed), "gnss_enabled:=false",
            ]
            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            wait_for(lambda: clouds.get("downsample_cloud", {}).get("points", 0) > 0,
                     "Nonempty preprocessed localization cloud", timeout=35.0)
            wait_for(
                lambda: all(key in latest for key in ("ndt", "odometry", "cloud", "localization"))
                and latest["localization"].state == LocalizationInitializationState.INITIALIZED,
                "Computed localization initialized", timeout=180.0,
            )
            position = latest["odometry"].pose.pose.position
            assert math.hypot(position.x - seed[0], position.y - seed[1]) < 2.0
            wait_for(lambda: latest.get("route") and latest["route"].state == RouteState.UNSET,
                     "Routing is ready")
            request = SetRoutePoints.Request()
            request.header.frame_id = "map"
            request.header.stamp = latest["clock"].clock
            request.goal.position.x, request.goal.position.y, request.goal.position.z = goal.x, goal.y, goal.z
            request.goal.orientation.z, request.goal.orientation.w = math.sin(goal.yaw / 2), math.cos(goal.yaw / 2)
            call(SetRoutePoints, "/api/routing/set_route_points", request)
            wait_for(lambda: latest.get("trajectory") and len(latest["trajectory"].points) >= 2,
                     "Planned trajectory is available")

            wait_for(lambda: any(math.hypot(
                point.pose.position.x - obstacle_xy[0],
                point.pose.position.y - obstacle_xy[1],
            ) < 2.0 for point in latest["trajectory"].points),
                     "The planned path crosses the obstacle location")

            def sees_obstacle():
                if "objects" not in latest:
                    return False
                assert latest["objects"].header.frame_id == "map"
                return any(math.hypot(
                    item.kinematics.initial_pose_with_covariance.pose.position.x - obstacle_xy[0],
                    item.kinematics.initial_pose_with_covariance.pose.position.y - obstacle_xy[1],
                ) < 3.0 for item in latest["objects"].objects)

            wait_for(sees_obstacle, "Perception observes the physical obstacle")
            ready_since = None

            def autonomous_ready():
                nonlocal ready_since
                ready = (latest.get("operation")
                         and latest["operation"].is_autonomous_mode_available
                         and graph.get("/autoware/modes/autonomous") == 0)
                if not ready:
                    ready_since = None
                    return False
                if ready_since is None:
                    ready_since = time.monotonic()
                return time.monotonic() - ready_since >= 2.0

            wait_for(autonomous_ready, "Autonomous mode is stably available")
            call(ChangeOperationMode, "/api/operation_mode/change_to_autonomous", ChangeOperationMode.Request())
            wait_for(lambda: latest["operation"].mode == OperationModeState.AUTONOMOUS
                     and latest["operation"].is_autoware_control_enabled
                     and not latest["operation"].is_in_transition, "Autonomous control engaged")
            wait_for(lambda: displacement() > 1.0 and abs(latest["odometry"].twist.twist.linear.x) > 0.2,
                     "The controlled vehicle moves")
            wait_for(lambda: displacement() > 1.0 and abs(latest["odometry"].twist.twist.linear.x) < 0.1
                     and math.dist(ground_truth_xy(), obstacle_xy) > stop_separation,
                     "The vehicle stops before the obstacle", timeout=150.0)
            obstacle.destroy()
            obstacle = None
            wait_for(lambda: latest["route"].state == RouteState.ARRIVED
                     and math.dist(ground_truth_xy(), (goal.x, goal.y)) < 3.5
                     and abs(latest["odometry"].twist.twist.linear.x) < 0.1,
                     "The vehicle arrives and stops", timeout=300.0)
            assert counts["control"] > 0 and counts["diagnostics"] > 0
    finally:
        if process is not None and process.poll() is None:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=40)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=10)
        if obstacle is not None:
            obstacle.destroy()
        for subscription in subscriptions:
            peer.destroy_subscription(subscription)
        (output / "carla_product.json").write_text(json.dumps({
            "seed": seed, "received": dict(counts), "milestones": milestones,
            "product_exit": process.returncode if process else None,
            "diagnostics": diagnostics, "clouds": clouds, "graph": graph, "samples": samples,
        }, indent=2) + "\n")
    assert process.returncode == 0, f"Unclean product shutdown: {process.returncode}"
