# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Replay original inputs through selected real Autoware module boundaries."""
from collections import Counter
from contextlib import closing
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
from sensor_msgs.msg import Imu, PointCloud2
from tf2_msgs.msg import TFMessage

PRODUCT = Path(sys.argv.pop(1)).resolve()
CLI = Path(sys.argv.pop(1)).resolve()
BAG = Path(sys.argv.pop(1)).resolve().parent
ENTRY = Path(sys.argv.pop(1)).resolve()
MODE = sys.argv.pop(1)
SCENARIO = Path(sys.argv.pop(1)).resolve() if MODE == 'modular' else None


def stop(process):
    if process.poll() is None:
        process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=25)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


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
        streams = [
            ('/sensing/lidar/concatenated/pointcloud', PointCloud2),
            ('/sensing/imu/imu_data', Imu),
            ('/sensing/vehicle_velocity_converter/twist_with_covariance', TwistWithCovarianceStamped),
        ]
        command = [str(PRODUCT), str(ENTRY)]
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
                                         QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        else:
            raise ValueError('Unknown replay gate: ' + MODE)
        def save(name, message):
            received[name] = message
            counts[name] += 1
            if hasattr(message, 'objects'):
                max_objects[name] = max(max_objects[name], len(message.objects))
            stamp = message.header.stamp if hasattr(message, 'header') else getattr(message, 'stamp', None)
            if stamp is not None and (not hasattr(message, 'points') or len(message.points) >= 2):
                last_valid[name] = stamp.sec + stamp.nanosec * 1e-9

        playback_rate = str(scenario['playback_rate']) if MODE == 'modular' else '0.5'
        read_ahead = '1000' if MODE == 'modular' else '50'
        try:
            for topic, kind in streams:
                peer.create_subscription(kind, topic, lambda msg, name=topic: save(name, msg),
                                         qos_profile_sensor_data)
            peer.create_subscription(TFMessage, '/tf_static',
                                     lambda msg: frames.update(t.child_frame_id for t in msg.transforms),
                                     QoSProfile(depth=100, durability=DurabilityPolicy.TRANSIENT_LOCAL))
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
                        log = (root / (name + '.log')).open('w+')
                        logs.append(log)
                        processes.append(subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                                          start_new_session=True))

                    def output():
                        result = []
                        for log in logs:
                            result.append(Path(log.name).read_text())
                        return '\n'.join(result)

                    expected = {topic for topic, _ in streams}
                    deadline = time.monotonic() + (300 if MODE == 'modular' else 90)
                    while time.monotonic() < deadline:
                        if processes[0].poll() is not None:
                            self.fail(output())
                        rclpy.spin_once(peer, timeout_sec=0.05)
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
                            break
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
                    self.assertNotIn('Failed to load node', output())
                    self.assertNotIn('process has died', output())
                    self.assertNotIn('Caught exception in launch', output())
                    stop(processes[0])
                    self.assertEqual(processes[0].returncode, 0, output())
                    self.assertNotIn('process has died', output())
                finally:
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
