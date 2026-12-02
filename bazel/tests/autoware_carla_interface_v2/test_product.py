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
from autoware_adapi_v1_msgs.msg import LocalizationInitializationState, MrmState, OperationModeState, RouteState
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

from autoware_carla_interface_v2.carla_client import as_sensor
from autoware_carla_interface_v2.node import from_carla_transform
from autoware_carla_interface_v2.sensor_kit import load_sensor_kit
from test_native_transport import _stamp, nodes  # noqa: F401


def run_product(nodes, inject_failures):
    bridge, peer, executor = nodes
    output = Path(os.environ["TEST_UNDECLARED_OUTPUTS_DIR"])
    log_path = output / "product.log"
    latest, counts, milestones = {}, Counter(), []
    diagnostics, clouds = {}, {}
    graph, graph_inputs = {}, {}
    samples, faults, seeds, product_exits = [], [], [], []
    last_sample = 0.0
    process, obstacle, obstacle_id, world = None, None, None, None
    seed, start_xy = None, None
    retained = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)

    def receive(key, message):
        latest[key] = message
        counts[key] += 1
        if key == "diagnostics":
            for status in message.status:
                diagnostics[status.name] = {
                    "stamp_ns": _stamp(message),
                    "level": status.level[0] if isinstance(status.level, bytes) else status.level,
                    "message": status.message,
                    "values": {item.key: item.value for item in status.values},
                }

        if (key == "graph_status" and "graph_struct" in latest
                and latest["graph_struct"].id == message.id):
            for node, status in zip(latest["graph_struct"].nodes, message.nodes):
                level = status.level[0] if isinstance(status.level, bytes) else status.level
                graph[node.path] = level
            for leaf, status in zip(latest["graph_struct"].diags, message.diags):
                path = latest["graph_struct"].nodes[leaf.parent].path
                graph_inputs[path] = status.level[0] if isinstance(status.level, bytes) else status.level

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
        ("mrm", MrmState, "/api/fail_safe/mrm_state", qos_profile_sensor_data),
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
        context = {key: str(latest.get(key))[:1100] for key in ("localization", "operation", "route", "mrm")}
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
                    "physical_speed": physical_speed(),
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

    def call(kind, name, request, expected_success=True):
        client = peer.create_client(kind, name)
        try:
            wait_for(client.service_is_ready, "Service ready " + name)
            future = client.call_async(request)
            wait_for(future.done, "Response received " + name)
            assert future.exception() is None, str(future.exception())
            response = future.result()
            assert response.status.success == expected_success, str(response.status)
            return response
        finally:
            peer.destroy_client(client)

    def ground_truth_xy():
        location = bridge._ego.get_location()
        return location.x, -location.y

    def displacement():
        return math.dist(ground_truth_xy(), start_xy)

    def product_processes():
        owned = []
        if process is None:
            return owned
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                if os.getpgid(int(entry.name)) == process.pid:
                    owned.append(int(entry.name))
            except ProcessLookupError:
                pass
        return owned

    def stop_product():
        nonlocal process
        if process is None:
            return
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=40)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=10)
        product_exits.append(process.returncode)
        deadline = time.monotonic() + 10
        while product_processes() and time.monotonic() < deadline:
            time.sleep(0.1)
        assert not product_processes(), f"Product processes survived shutdown: {product_processes()}"
        assert process.returncode == 0, f"Unclean product shutdown: {process.returncode}"
        process = None

    def start_product(log):
        nonlocal process, seed
        pose = from_carla_transform(bridge._ego.get_transform()).compose(kit.base_link)
        seed = [pose.x, pose.y, pose.z, 0.0, 0.0, math.sin(pose.yaw / 2), math.cos(pose.yaw / 2)]
        seeds.append(seed)
        clock_before_start = _stamp(latest["clock"])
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
            and latest["localization"].state == LocalizationInitializationState.INITIALIZED
            and _stamp(latest["ndt"]) > clock_before_start,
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

    def engage():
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

    def snapshot_fault(name):
        value = {
            "name": name, "clock_ns": _stamp(latest["clock"]),
            "received": dict(counts), "graph": dict(graph), "graph_inputs": dict(graph_inputs),
            "diagnostics": dict(diagnostics),
            "physical_speed": physical_speed(),
            "physical_xy": ground_truth_xy(),
            "operation": str(latest.get("operation")), "mrm": str(latest.get("mrm")),
            "command": str(latest.get("control")),
        }
        faults.append(value)
        print(f"Fault evidence: {name}", flush=True)

    def physical_speed():
        value = bridge._ego.get_velocity()
        return math.hypot(value.x, value.y)

    def fault_response(name):
        wait_for(lambda: graph.get("/autoware/localization", 0) != 0
                 and latest.get("operation") and not latest["operation"].is_autonomous_mode_available,
                 name + ": localization unhealthy and engagement unavailable", timeout=45)
        response = call(ChangeOperationMode, "/api/operation_mode/change_to_autonomous",
                        ChangeOperationMode.Request(), expected_success=False)
        assert response.status.code == response.ERROR_NOT_AVAILABLE, str(response.status)
        wait_for(lambda: latest.get("mrm") and latest["mrm"].behavior == MrmState.EMERGENCY_STOP
                 and latest["mrm"].state in (MrmState.MRM_OPERATING, MrmState.MRM_SUCCEEDED)
                 and latest["control"].longitudinal.acceleration < 0,
                 name + ": emergency braking commanded", timeout=45)
        wait_for(lambda: physical_speed() < 0.1,
                 name + ": physical vehicle stopped", timeout=45)
        snapshot_fault(name)

    def lidar_failures():
        lidar = [as_sensor(actor) for actor in bridge._spawned
                 if actor.type_id == "sensor.lidar.ray_cast"]
        assert len(lidar) == 1
        frozen = latest["raw_cloud"]
        stale_publisher = None
        lidar[0].disable_for_ros()
        try:
            clock_before = counts["clock"]
            wait_for(lambda: counts["clock"] >= clock_before + 5, "Drain native LiDAR delivery")
            raw_before, clock_before = counts["raw_cloud"], counts["clock"]
            wait_for(lambda: counts["clock"] >= clock_before + 10, "Clock advances without LiDAR")
            assert counts["raw_cloud"] == raw_before
            fault_response("missing_lidar")
            call(ChangeOperationMode, "/api/operation_mode/change_to_stop", ChangeOperationMode.Request())
            wait_for(lambda: latest["operation"].mode == OperationModeState.STOP, "STOP selected before input restoration")
            stale_publisher = peer.create_publisher(
                PointCloud2, "/sensing/lidar/top/pointcloud_raw_ex", qos_profile_sensor_data)
            timer = peer.create_timer(0.25, lambda: stale_publisher.publish(frozen))
            try:
                raw_before = counts["raw_cloud"]
                wait_for(lambda: counts["raw_cloud"] >= raw_before + 10,
                         "Frozen-stamp LiDAR messages arrive")
                assert _stamp(latest["raw_cloud"]) == _stamp(frozen)
                wait_for(lambda: diagnostics.get("localization: ekf_localizer", {}).get(
                    "values", {}).get("pose_is_passed_delay_gate") == "False"
                    and "experiencing latency" in diagnostics.get(
                        "ndt_scan_matcher: scan_matching_status", {}).get("message", ""),
                         "NDT reports latency and EKF rejects delayed poses")
                until = _stamp(latest["clock"]) + 1_000_000_000

                def stale_remains_blocked():
                    assert not latest["operation"].is_autonomous_mode_available
                    assert graph.get("/autoware/localization", 0) != 0
                    return _stamp(latest["clock"]) >= until

                wait_for(stale_remains_blocked, "Stale data cannot restore autonomous availability")
                response = call(ChangeOperationMode, "/api/operation_mode/change_to_autonomous",
                                ChangeOperationMode.Request(), expected_success=False)
                assert response.status.code == response.ERROR_NOT_AVAILABLE
                snapshot_fault("stale_lidar")
            finally:
                peer.destroy_timer(timer)
        finally:
            if stale_publisher is not None:
                peer.destroy_publisher(stale_publisher)
            lidar[0].enable_for_ros()
        restored_at = _stamp(latest["clock"])
        wait_for(lambda: _stamp(latest["ndt"]) > restored_at
                 and graph.get("/autoware/modes/autonomous") == 0,
                 "Fresh native sensing restores localization and diagnostics", timeout=180)
        until = _stamp(latest["clock"]) + 1_000_000_000

        def remains_stopped():
            assert latest["operation"].mode == OperationModeState.STOP
            assert physical_speed() < 0.1
            return _stamp(latest["clock"]) >= until

        wait_for(remains_stopped, "Recovered inputs retain STOP until explicit engagement")
        stopped_xy = ground_truth_xy()
        engage()
        wait_for(lambda: math.dist(ground_truth_xy(), stopped_xy) > 1.0 and physical_speed() > 0.2,
                 "Explicit re-engagement restores physical motion")

    def ndt_failure(log):
        pids = []
        for pid in product_processes():
            try:
                args = (Path("/proc") / str(pid) / "cmdline").read_bytes().split(b"\0")
            except FileNotFoundError:
                continue
            if args and Path(os.fsdecode(args[0])).name == "autoware_ndt_scan_matcher_node":
                pids.append(pid)
        assert len(pids) == 1, pids
        raw_before = counts["raw_cloud"]
        os.kill(pids[0], signal.SIGTERM)
        wait_for(lambda: not (Path("/proc") / str(pids[0])).exists(), "Owned NDT process terminated")
        wait_for(lambda: graph_inputs.get("/autoware/localization/scan_matching_status") == 3,
                 "NDT diagnostic input becomes STALE", timeout=45)
        fault_response("ndt_process_exit")
        assert counts["raw_cloud"] > raw_before, "Simulator and sensor publication must continue"
        stop_product()
        latest.clear()
        graph.clear()
        graph_inputs.clear()
        diagnostics.clear()
        clouds.clear()
        # The independent bridge keeps its clock advancing across product restart.
        wait_for(lambda: "clock" in latest, "Clock available for product restart")
        start_product(log)
        engage()
        snapshot_fault("product_restart_recovered")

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
        obstacle_id = obstacle.id
        obstacle_xy = transform.location.x, -transform.location.y
        # Both actors are MKZs; require clear space between their bodies.
        stop_separation = 2 * bridge._ego.bounding_box.extent.x + 0.5

        with log_path.open("w") as log:
            start_product(log)

            def sees_obstacle():
                if "objects" not in latest:
                    return False
                assert latest["objects"].header.frame_id == "map"
                return any(math.hypot(
                    item.kinematics.initial_pose_with_covariance.pose.position.x - obstacle_xy[0],
                    item.kinematics.initial_pose_with_covariance.pose.position.y - obstacle_xy[1],
                ) < 3.0 for item in latest["objects"].objects)

            wait_for(sees_obstacle, "Perception observes the physical obstacle")
            engage()
            wait_for(lambda: displacement() > 1.0 and abs(latest["odometry"].twist.twist.linear.x) > 0.2,
                     "The controlled vehicle moves")
            if inject_failures:
                lidar_failures()
            wait_for(lambda: displacement() > 1.0 and physical_speed() < 0.1
                     and abs(latest["odometry"].twist.twist.linear.x) < 0.1
                     and math.dist(ground_truth_xy(), obstacle_xy) > stop_separation,
                     "The vehicle stops before the obstacle", timeout=150.0)
            if inject_failures:
                ndt_failure(log)
            obstacle.destroy()
            obstacle = None
            wait_for(lambda: latest["route"].state == RouteState.ARRIVED
                     and math.dist(ground_truth_xy(), (goal.x, goal.y)) < 3.5
                     and physical_speed() < 0.1
                     and abs(latest["odometry"].twist.twist.linear.x) < 0.1,
                     "The vehicle arrives and stops", timeout=300.0)
            assert counts["control"] > 0 and counts["diagnostics"] > 0
    finally:
        stop_product()
        if obstacle is not None:
            obstacle.destroy()
        if obstacle_id is not None:
            # The client retains destroyed handles until its next world snapshot.
            world.wait_for_tick()
        obstacle_destroyed = obstacle_id is None or obstacle_id not in {
            actor.id for actor in world.get_actors()
        }
        for subscription in subscriptions:
            peer.destroy_subscription(subscription)
        (output / "carla_product.json").write_text(json.dumps({
            "seed": seed, "received": dict(counts), "milestones": milestones,
            "product_exits": product_exits, "seeds": seeds, "faults": faults,
            "obstacle_actor_id": obstacle_id, "obstacle_destroyed": obstacle_destroyed,
            "diagnostics": diagnostics, "clouds": clouds, "graph": graph, "graph_inputs": graph_inputs, "samples": samples,
        }, indent=2) + "\n")
    assert obstacle_destroyed, "Evaluated obstacle survived cleanup"
    assert product_exits and all(code == 0 for code in product_exits)


def test_modular_product_closed_loop(nodes):
    run_product(nodes, inject_failures=False)


def test_modular_product_failure_recovery(nodes):
    run_product(nodes, inject_failures=True)
