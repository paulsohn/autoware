# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Replay original inputs through selected real Autoware module boundaries."""
from collections import Counter
from contextlib import closing
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

from geometry_msgs.msg import TwistWithCovarianceStamped
import rclpy
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.event_handler import SubscriptionEventCallbacks
from sensor_msgs.msg import Imu, PointCloud2
from tf2_msgs.msg import TFMessage

PRODUCT = Path(sys.argv.pop(1)).resolve()
CLI = Path(sys.argv.pop(1)).resolve()
BAG = Path(sys.argv.pop(1)).resolve().parent
ENTRY = Path(sys.argv.pop(1)).resolve()
REQUESTED_MODE = sys.argv.pop(1)
LOAD = REQUESTED_MODE in ('load', 'load_probe')
MODE = 'modular' if LOAD else REQUESTED_MODE
CAPTURE = MODE == 'sensing' and sys.argv[1:2] == ['--capture-clouds']
if CAPTURE:
    sys.argv.pop(1)
SCENARIO = Path(sys.argv.pop(1)).resolve() if MODE == 'modular' else None
LOAD_PROFILE = Path(sys.argv.pop(1)).resolve() if LOAD else None
INVENTORY = Path(sys.argv.pop(1)).resolve() if LOAD else None


def stop(process):
    if process.poll() is None:
        process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=25)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def wait_for_replay_components(product, log_path):
    # These callbacks must be available before the bag's first LiDAR scans.
    pending = {
        *(f'/sensing/lidar/{side}/ring_outlier_filter' for side in ('left', 'right', 'top')),
        '/sensing/lidar/concatenate_data',
        '/localization/util/crop_box_filter_measurement_range',
        '/perception/object_recognition/detection/clustering/euclidean_cluster',
        '/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner',
        '/control/trajectory_follower/controller_node_exe',
    }
    started = time.monotonic()
    with log_path.open() as stream:
        while pending and time.monotonic() - started < 300:
            for line in stream:
                if 'Loaded node ' in line:
                    pending.discard(line.partition("Loaded node '")[2].partition("'")[0])
                if any(error in line for error in ('process has died', 'Failed to load node', 'Caught exception in launch')):
                    raise RuntimeError(line.strip())
            if product.poll() is not None:
                raise RuntimeError(f'Product exited during startup: {product.returncode}')
            if pending:
                time.sleep(0.2)
    if pending:
        raise RuntimeError(f'Replay components missing after startup: {sorted(pending)}')
    elapsed = time.monotonic() - started
    print(f'Replay components ready after {elapsed:.1f} seconds', flush=True)
    return elapsed


def initial_pose():
    from autoware_lanelet2_extension_python.projection import MGRSProjector
    from lanelet2.core import GPSPoint
    from lanelet2.io import load
    from rclpy.serialization import deserialize_message
    from sensor_msgs.msg import NavSatFix
    from ublox_msgs.msg import NavPVT

    with closing(sqlite3.connect((BAG / 'sample-rosbag_0.db3').as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        def first(topic, kind):
            raw, = db.execute('SELECT m.data FROM messages m JOIN topics t ON t.id=m.topic_id '
                              'WHERE t.name=? ORDER BY m.timestamp,m.id LIMIT 1', (topic,)).fetchone()
            return deserialize_message(raw, kind)
        fix = first('/sensing/gnss/ublox/nav_sat_fix', NavSatFix)
        nav = first('/sensing/gnss/ublox/navpvt', NavPVT)
    projector = MGRSProjector()
    projector.setMGRSCode('54SUE')
    point = projector.forward(GPSPoint(fix.latitude, fix.longitude, fix.altitude))
    from ament_index_python.packages import get_package_share_directory
    road = load(str(Path(get_package_share_directory('autoware_replay_map_asset')) / 'lanelet2_map.osm'), projector)
    centerline = [vertex for lane in road.laneletLayer for vertex in lane.centerline]
    nearest = min(centerline, key=lambda vertex: (vertex.x - point.x) ** 2 + (vertex.y - point.y) ** 2)
    # This legacy sample map has local road elevation, not GNSS ellipsoidal altitude.
    height = nearest.z
    yaw = math.radians(90.0 - nav.heading * 1e-5)
    return [point.x, point.y, height, 0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2)]


class SensorReplay(unittest.TestCase):
    def test_recorded_sensor_pipeline(self):
        rclpy.init()
        peer = rclpy.create_node('sample_kit_replay_peer')
        received, frames = {}, set()
        counts, max_objects, last_valid = Counter(), Counter(), {}
        route_states = []
        route_client, route_future = None, None
        processes = []
        load, resources, load_report = None, None, None
        profiler = None
        measurement_events = None
        ndt_diagnostics = []
        destination = Path(os.environ.get('TEST_UNDECLARED_OUTPUTS_DIR', tempfile.gettempdir()))
        if LOAD:
            from load_metrics import Delivery, Resources, violations, cdr_stamp, cdr_header_end, cdr_count, cdr_cloud_size, stamp_ns
            from rosgraph_msgs.msg import Clock
            from velodyne_msgs.msg import VelodyneScan
            from rclpy.serialization import deserialize_message
            from autoware_internal_debug_msgs.msg import Float32Stamped
            from rclpy.utilities import get_rmw_implementation_identifier
            middleware = get_rmw_implementation_identifier()
            self.assertEqual(middleware, os.environ['RMW_IMPLEMENTATION'])
            print('Replay middleware:', middleware, flush=True)
            profile = json.loads(LOAD_PROFILE.read_text())
            sampling = os.environ.get('AUTOWARE_REPLAY_PROBE_SAMPLING', 'full') if REQUESTED_MODE == 'load_probe' else 'full'
            if sampling not in ('full', 'cpu'):
                raise ValueError('AUTOWARE_REPLAY_PROBE_SAMPLING must be full or cpu')
            diagnostics = os.environ.get('AUTOWARE_REPLAY_PROBE_DIAGNOSTICS', '1') if REQUESTED_MODE == 'load_probe' else '0'
            if diagnostics not in ('0', '1'):
                raise ValueError('AUTOWARE_REPLAY_PROBE_DIAGNOSTICS must be 0 or 1')
            inventory = json.loads(INVENTORY.read_text())
            load = Delivery(profile, inventory)
            # Delivery/type checks already fail closed; avoid unused per-subscription waitables.
            measurement_events = SubscriptionEventCallbacks(use_default_callbacks=False)
            if REQUESTED_MODE == 'load_probe':
                import cProfile
                import pstats
                profiler = cProfile.Profile()
            raw_topics = [name for name in inventory['topics'] if name.endswith('/velodyne_packets')]
            expected_inputs = {}
            with (BAG / "sample-rosbag_0.db3").open("rb") as stream:
                input_digest = hashlib.file_digest(stream, "sha256").hexdigest()
            with closing(sqlite3.connect((BAG / 'sample-rosbag_0.db3').as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
                for topic in raw_topics:
                    stamps = set()
                    for raw, in db.execute('SELECT m.data FROM messages m JOIN topics t ON t.id=m.topic_id WHERE t.name=?', (topic,)):
                        message = deserialize_message(raw, VelodyneScan)
                        stamp = message.header.stamp.sec * 1_000_000_000 + message.header.stamp.nanosec
                        if load.window[0] <= stamp <= load.window[1]:
                            stamps.add(stamp)
                    expected_inputs[topic] = stamps
            monitors = [('/clock', Clock), ('/localization/util/downsample/pointcloud', PointCloud2)]
            monitors += [(name, VelodyneScan) for name in raw_topics]
            for topic, kind in monitors:
                peer.create_subscription(kind, topic, lambda data, name=topic: load.observe_stamp(name, cdr_stamp(data)),
                                         QoSProfile(depth=100, reliability=qos_profile_sensor_data.reliability), raw=True,
                                         event_callbacks=measurement_events)
            peer.create_subscription(Float32Stamped, '/localization/pose_estimator/exe_time_ms',
                                     lambda msg: load.observe('/localization/pose_estimator/exe_time_ms', msg),
                                     qos_profile_sensor_data, event_callbacks=measurement_events)

            def save_raw(name, kind, data):
                stamp = cdr_stamp(data)
                valid = cdr_count(data) >= 2 if name == '/planning/trajectory' else True
                if kind is PointCloud2:
                    valid = cdr_cloud_size(data) > 100
                if 'object_recognition/' in name:
                    max_objects[name] = max(max_objects[name], cdr_count(data))
                load.observe_stamp(name, stamp, valid)
                counts[name] += 1
                if valid:
                    last_valid[name] = stamp / 1e9
                # Validate typed bodies outside the steady-state timing window.
                if name not in received or stamp >= load.end - 500_000_000:
                    message = deserialize_message(data, kind)
                    assert stamp_ns(message) == stamp
                    if 'object_recognition/' in name:
                        assert len(message.objects) == cdr_count(data)
                    if kind is PointCloud2:
                        assert message.width * message.height == cdr_cloud_size(data)
                    if name == '/planning/trajectory':
                        assert len(message.points) == cdr_count(data)
                    received[name] = message
        streams = [
            ('/sensing/lidar/concatenated/pointcloud', PointCloud2),
            ('/sensing/imu/imu_data', Imu),
            ('/sensing/vehicle_velocity_converter/twist_with_covariance', TwistWithCovarianceStamped),
        ]
        packaged_launcher = os.environ.get('MODULAR_REPLAY_BUNDLE_LAUNCHER')
        command = [packaged_launcher] if packaged_launcher else [str(PRODUCT), str(ENTRY)]
        if LOAD:
            command += ["openmp_wait_policy:=" + profile["openmp_wait_policy"],
                        "openmp_threads:=" + str(profile["openmp_threads"])]
        if MODE != 'modular':
            command += ['planning:=false', 'control:=false', 'system:=false', 'api:=false']
        if MODE == 'sensing':
            command += ['localization:=false', 'perception:=false']
        elif MODE in ('perception', 'modular'):
            from autoware_perception_msgs.msg import DetectedObjects, TrackedObjects, PredictedObjects
            from geometry_msgs.msg import PoseWithCovarianceStamped
            from nav_msgs.msg import Odometry, OccupancyGrid
            seed = initial_pose()
            print('One-time GNSS/heading initialization seed:', seed, flush=True)
            command += ['gnss_enabled:=false', 'initial_pose:=' + str(seed)]
            streams += [
                ('/localization/pose_estimator/pose_with_covariance', PoseWithCovarianceStamped),
                ('/localization/kinematic_state', Odometry),
                ('/perception/obstacle_segmentation/pointcloud', PointCloud2),
                ('/perception/occupancy_grid_map/map', OccupancyGrid),
                ('/perception/object_recognition/detection/clustering/objects', DetectedObjects),
                ('/perception/object_recognition/tracking/objects', TrackedObjects),
                ('/perception/object_recognition/objects', PredictedObjects),
            ]
            if MODE == 'modular':
                from autoware_adapi_v1_msgs.msg import RouteState
                from autoware_adapi_v1_msgs.srv import SetRoutePoints
                from autoware_control_msgs.msg import Control
                from autoware_planning_msgs.msg import Trajectory
                from diagnostic_msgs.msg import DiagnosticArray
                import yaml
                scenario = yaml.safe_load(SCENARIO.read_text())
                goal = scenario['goal_pose']
                streams += [
                    ('/planning/trajectory', Trajectory),
                    ('/control/trajectory_follower/control_cmd', Control),
                    ('/control/command/control_cmd', Control),
                    ('/diagnostics', DiagnosticArray),
                ]
                route_client = peer.create_client(SetRoutePoints, '/api/routing/set_route_points')
                peer.create_subscription(RouteState, '/api/routing/state', route_states.append,
                                         QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL),
                                         event_callbacks=measurement_events)
        else:
            raise ValueError('Unknown replay gate: ' + MODE)
        captured_stamps = set()

        def save(name, message):
            if CAPTURE and name == '/sensing/lidar/concatenated/pointcloud' and len(captured_stamps) < 2:
                from rclpy.serialization import serialize_message
                stamp = (message.header.stamp.sec, message.header.stamp.nanosec)
                if stamp not in captured_stamps and message.width > 100:
                    self.assertEqual(message.header.frame_id, 'base_link')
                    self.assertEqual(message.point_step, 16)
                    captured_stamps.add(stamp)
                    (destination / f'cloud-{len(captured_stamps)}.cdr').write_bytes(serialize_message(message))

            if load is not None:
                valid = (not isinstance(message, PointCloud2) or message.width * message.height > 100)
                valid = valid and (not hasattr(message, 'points') or len(message.points) >= 2)
                load.observe(name, message, valid=valid)
            received[name] = message
            counts[name] += 1
            if hasattr(message, 'objects'):
                max_objects[name] = max(max_objects[name], len(message.objects))
            stamp = message.header.stamp if hasattr(message, 'header') else getattr(message, 'stamp', None)
            if stamp is not None and (not hasattr(message, 'points') or len(message.points) >= 2):
                last_valid[name] = stamp.sec + stamp.nanosec * 1e-9

        playback_rate = str(scenario['playback_rate']) if MODE == 'modular' else '0.5'
        if LOAD:
            playback_rate = str(profile['playback_rate'])
            if diagnostics == '1':
                # Retain failure reasons without constructing every diagnostic array in callbacks.
                peer.create_subscription(
                    DiagnosticArray, '/diagnostics',
                    lambda data: ndt_diagnostics.append(data) if b'scan_matching_status' in data else None,
                    QoSProfile(depth=100, reliability=qos_profile_sensor_data.reliability), raw=True,
                    event_callbacks=measurement_events)
        read_ahead = '1000' if MODE == 'modular' else '50'
        diagnostic_subscription = None
        diagnostic_paused = False
        try:
            for topic, kind in streams:
                if LOAD:
                    subscription = peer.create_subscription(kind, topic, lambda data, name=topic, kind=kind: save_raw(name, kind, data),
                                                            qos_profile_sensor_data, raw=True, event_callbacks=measurement_events)
                    if topic == '/diagnostics':
                        diagnostic_subscription = subscription
                else:
                    peer.create_subscription(kind, topic, lambda msg, name=topic: save(name, msg),
                                             qos_profile_sensor_data)
            peer.create_subscription(TFMessage, '/tf_static',
                                     lambda msg: frames.update(t.child_frame_id for t in msg.transforms),
                                     QoSProfile(depth=100, durability=DurabilityPolicy.TRANSIENT_LOCAL),
                                     event_callbacks=measurement_events)
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                logs = []
                try:
                    for name, command in [
                        ('product', command),
                        ('playback', [str(CLI), 'bag', 'play', str(BAG), '--rate', playback_rate, '--delay', '12',
                                      '--read-ahead-queue-size', read_ahead, '--disable-keyboard-controls',
                                      '--progress-bar-update-rate', '0']),
                    ]:
                        if LOAD and name == 'playback':
                            startup_seconds = wait_for_replay_components(processes[0], root / 'product.log')
                        log = (root / (name + '.log')).open('w+')
                        logs.append(log)
                        child_env = None
                        if LOAD and middleware == 'rmw_agnocast':
                            child_env = os.environ.copy()
                            child_env.pop('LD_PRELOAD', None)
                            if name != 'product' or not packaged_launcher:
                                wrapper = Path(os.environ['RUNFILES_DIR']) / '_main/bazel/tests/standalone_rmw/with_standalone_rmw'
                                command = [str(wrapper), '--python', *command]
                        processes.append(subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                                          env=child_env, start_new_session=True))

                    player_exit_at = None
                    if LOAD:
                        resources = Resources(processes[0], processes[1], destination, load,
                                              sample_pss=sampling == 'full', profile=profiler is not None)

                    def output():
                        result = []
                        for log in logs:
                            result.append(Path(log.name).read_text())
                        return '\n'.join(result)

                    expected = {topic for topic, _ in streams}
                    deadline = time.monotonic() + (300 if MODE == 'modular' else 90)
                    last_process_check = time.monotonic()
                    while time.monotonic() < deadline:
                        if processes[0].poll() is not None:
                            self.fail(output())
                        if packaged_launcher and time.monotonic() - last_process_check >= 1:
                            last_process_check = time.monotonic()
                            text = output()
                            if any(error in text for error in ('process has died', 'Failed to load node',
                                                               'Caught exception in launch')):
                                self.fail(text)
                        rclpy.spin_once(peer, timeout_sec=0.05)
                        if LOAD and load.clock is not None:
                            if load.window[0] <= load.clock <= load.window[1] and not diagnostic_paused:
                                if profiler is not None:
                                    profiler.enable()
                                # The product's diagnostic graph still receives every update.
                                peer.destroy_subscription(diagnostic_subscription)
                                diagnostic_subscription = None
                                diagnostic_paused = True
                            elif load.clock > load.window[1] and diagnostic_paused:
                                if profiler is not None:
                                    profiler.disable()
                                diagnostic_subscription = peer.create_subscription(
                                    DiagnosticArray, '/diagnostics',
                                    lambda data: save_raw('/diagnostics', DiagnosticArray, data),
                                    qos_profile_sensor_data, raw=True, event_callbacks=measurement_events)
                                diagnostic_paused = False
                        if LOAD and processes[1].poll() is not None and player_exit_at is None:
                            player_exit_at = time.monotonic()
                        if LOAD and player_exit_at is not None and time.monotonic() - player_exit_at > profile['maximum_drain_seconds']:
                            break
                        if MODE == 'modular':
                            if (route_future is None and route_client.service_is_ready() and route_states and
                                route_states[-1].state == RouteState.UNSET and
                                {'/localization/pose_estimator/pose_with_covariance',
                                 '/localization/kinematic_state'} <= received.keys()):
                                request = SetRoutePoints.Request()
                                request.header.frame_id = 'map'
                                request.header.stamp = received['/localization/kinematic_state'].header.stamp
                                request.goal.position.x, request.goal.position.y, request.goal.position.z = goal[:3]
                                request.goal.orientation.z, request.goal.orientation.w = math.sin(goal[3] / 2), math.cos(goal[3] / 2)
                                route_future = route_client.call_async(request)
                            if route_future is not None and route_future.done():
                                self.assertIsNone(route_future.exception())
                                self.assertTrue(route_future.result().status.success, str(route_future.result().status))
                        if CAPTURE and len(captured_stamps) < 2:
                            continue
                        if set(received) == expected and {'velodyne_top', 'velodyne_left', 'velodyne_right'} <= frames:
                            if MODE in ('perception', 'modular') and not all(
                                max_objects[topic] for topic in expected if 'object_recognition/' in topic
                            ):
                                continue
                            if MODE == 'modular':
                                if processes[1].poll() is None or not all(
                                    last_valid.get(topic, 0.0) >= 1585897278.0
                                    for topic in expected if topic != '/diagnostics'
                                ):
                                    continue
                            if LOAD and not all(last_valid.get(topic, 0) * 1e9 >= load.end - 500_000_000
                                                    for topic in profile['streams']):
                                continue
                            break
                    if LOAD:
                        if profiler is not None:
                            profiler.disable()
                            profiler.dump_stats(str(destination / 'observer_profile.prof'))
                            with (destination / 'observer_profile.txt').open('w') as stream:
                                pstats.Stats(profiler, stream=stream).strip_dirs().sort_stats('tottime').print_stats(40)
                        drain = max(0.0, time.monotonic() - player_exit_at) if player_exit_at is not None else float('inf')
                        resource_report = resources.finish()
                        resources = None
                        load_report = load.report(expected_inputs)
                        load_report.update({
                            'profile': profile, 'rmw_implementation': middleware, 'probe': REQUESTED_MODE == 'load_probe',
                            'component_startup_seconds': startup_seconds, 'resource_sampling': sampling,
                            'ndt_diagnostic_probe': diagnostics == '1',
                            'observer_default_qos_events': measurement_events.use_default_callbacks,
                            'functional_passed': False, 'input_sha256': input_digest,
                            'cache_mode': 'warm file cache, fresh product processes',
                            'resources': resource_report, 'drain_seconds': drain,
                            'observer_cpu_cores': resource_report['observer_cpu_cores'],
                        })
                        load_report['violations'] = violations(load_report, profile)
                        (destination / 'load.json').write_text(json.dumps(load_report, indent=2) + '\n')
                        (destination / 'events.json').write_text(json.dumps(load.events) + '\n')
                        if REQUESTED_MODE == 'load_probe':
                            diagnostics = []
                            for raw in ndt_diagnostics:
                                message = deserialize_message(raw, DiagnosticArray)
                                for status in message.status:
                                    if 'scan_matching_status' in status.name:
                                        diagnostics.append({'stamp_ns': stamp_ns(message), 'name': status.name,
                                                            'level': ord(status.level) if isinstance(status.level, bytes) else status.level,
                                                            'message': status.message,
                                                            'values': {pair.key: pair.value for pair in status.values}})
                            (destination / 'ndt_diagnostics.json').write_text(json.dumps(diagnostics, indent=2) + '\n')
                        print('Load result:', json.dumps(load_report), flush=True)
                    print('Output counts:', dict(counts), flush=True)
                    print('Last valid stamps:', last_valid, flush=True)
                    print('Maximum objects:', dict(max_objects), flush=True)
                    self.assertEqual(set(received), expected, output())
                    self.assertTrue({'velodyne_top', 'velodyne_left', 'velodyne_right'} <= frames, output())
                    cloud = received['/sensing/lidar/concatenated/pointcloud']
                    self.assertEqual(cloud.header.frame_id, 'base_link')
                    self.assertEqual(cloud.header.stamp.sec // 100, 15858972)
                    self.assertGreater(cloud.width * cloud.height, 100)
                    self.assertEqual(len(cloud.data), cloud.row_step * cloud.height)
                    if CAPTURE:
                        self.assertEqual(len(captured_stamps), 2)
                    imu = received['/sensing/imu/imu_data']
                    self.assertTrue(math.isfinite(imu.angular_velocity.z))
                    twist = received['/sensing/vehicle_velocity_converter/twist_with_covariance']
                    self.assertEqual(twist.header.frame_id, 'base_link')
                    self.assertTrue(math.isfinite(twist.twist.twist.linear.x))
                    if MODE in ('perception', 'modular'):
                        for topic in expected:
                            if 'object_recognition/' in topic:
                                self.assertGreater(max_objects[topic], 0, topic)
                        odom = received['/localization/kinematic_state']
                        self.assertEqual(odom.header.frame_id, 'map')
                        self.assertLess(math.hypot(odom.pose.pose.position.x - seed[0],
                                                  odom.pose.pose.position.y - seed[1]), 200.0)
                        self.assertEqual(received['/perception/object_recognition/tracking/objects'].header.frame_id, 'map')
                    if MODE == 'modular':
                        self.assertIsNotNone(route_future, 'Route was not requested')
                        self.assertTrue(route_future.done(), 'Route response is missing')
                        self.assertEqual(processes[1].poll(), 0, output())
                        for topic in expected - {'/diagnostics'}:
                            self.assertGreaterEqual(last_valid.get(topic, 0.0), 1585897278.0, topic)
                        control = received['/control/trajectory_follower/control_cmd']
                        self.assertTrue(math.isfinite(control.lateral.steering_tire_angle))
                        self.assertTrue(math.isfinite(control.longitudinal.acceleration))
                        self.assertNotIn('Ignoring a topic', output())
                    if LOAD:
                        for topic in profile['streams']:
                            self.assertGreaterEqual(last_valid.get(topic, 0) * 1e9, load.end - 500_000_000, topic)
                    self.assertNotIn('Failed to load node', output())
                    self.assertNotIn('process has died', output())
                    self.assertNotIn('Caught exception in launch', output())
                    stop(processes[0])
                    self.assertEqual(processes[0].returncode, 0, output())
                    self.assertNotIn('process has died', output())
                    if LOAD:
                        load_report['functional_passed'] = True
                        (destination / 'load.json').write_text(json.dumps(load_report, indent=2) + '\n')
                        if REQUESTED_MODE != 'load_probe':
                            self.assertEqual(load_report['violations'], [], json.dumps(load_report, indent=2))
                finally:
                    if profiler is not None:
                        profiler.disable()
                    if resources is not None:
                        resources.finish()
                    for process in reversed(processes):
                        stop(process)
                    destination = Path(os.environ.get('TEST_UNDECLARED_OUTPUTS_DIR', temporary))
                    for log in logs:
                        (destination / Path(log.name).name).write_text(Path(log.name).read_text())
                        log.close()
        finally:
            peer.destroy_node()
            rclpy.shutdown()


if __name__ == '__main__':
    unittest.main()
