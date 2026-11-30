# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
import math
import os
from pathlib import Path
import subprocess
import time
import unittest

from ament_index_python.packages import get_package_prefix
from autoware_adapi_visualizers.planning_factors import PlanningFactorVisualizer
from autoware_adapi_v1_msgs.msg import PlanningBehavior, SteeringFactor, SteeringFactorArray, VelocityFactor, VelocityFactorArray
from geometry_msgs.msg import Pose
import rclpy
from rclpy.executors import SingleThreadedExecutor
from visualization_msgs.msg import MarkerArray


class MarkerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init(args=['--ros-args', '-p', 'front_offset:=2.0'])

    @classmethod
    def tearDownClass(cls):
        rclpy.shutdown()

    def setUp(self):
        self.node = PlanningFactorVisualizer()
        self.peer = rclpy.create_node('planning_factor_peer')
        self.executor = SingleThreadedExecutor()
        self.executor.add_node(self.node)
        self.executor.add_node(self.peer)
        self.received = {}
        self.subs = [self.peer.create_subscription(MarkerArray, '/visualizer/' + name + '_factors',
                     lambda msg, name=name: self.received.__setitem__(name, msg), 1) for name in ['velocity', 'steering']]
        self.velocity = self.peer.create_publisher(VelocityFactorArray, '/api/planning/velocity_factors', 1)
        self.steering = self.peer.create_publisher(SteeringFactorArray, '/api/planning/steering_factors', 1)

    def tearDown(self):
        self.executor.remove_node(self.node)
        self.executor.remove_node(self.peer)
        self.node.destroy_node()
        self.peer.destroy_node()
        self.executor.shutdown()

    def wait(self, predicate, publish=lambda: None):
        end = time.monotonic() + 5
        while time.monotonic() < end:
            publish()
            self.executor.spin_once(timeout_sec=0.02)
            if predicate():
                return
        self.fail('Timed out waiting for marker output')

    @staticmethod
    def pose():
        value = Pose()
        value.position.x, value.position.y, value.position.z = 1., 2., 3.
        value.orientation.z, value.orientation.w = math.sin(math.pi / 4), math.cos(math.pi / 4)
        return value

    def test_velocity_geometry_status_and_extensible_behavior(self):
        msg = VelocityFactorArray()
        msg.header.frame_id = 'map'
        factor = VelocityFactor(pose=self.pose(), status=VelocityFactor.APPROACHING, behavior=PlanningBehavior.CROSSWALK)
        msg.factors = [factor]
        self.wait(lambda: 'velocity' in self.received, lambda: self.velocity.publish(msg))
        wall, text = self.received['velocity'].markers
        self.assertEqual((wall.header.frame_id, text.text), ('map', 'crosswalk'))
        self.assertAlmostEqual(wall.pose.position.x, 1.)
        self.assertAlmostEqual(wall.pose.position.y, 4.)
        self.assertAlmostEqual(wall.pose.position.z, 4.)
        self.assertEqual((wall.color.r, wall.color.g, wall.color.b), (1., 0., 0.))
        self.received.clear()
        factor.behavior = 'custom-odd-behavior'
        msg.factors = [factor]
        self.wait(lambda: 'velocity' in self.received, lambda: self.velocity.publish(msg))
        self.assertEqual(self.received['velocity'].markers[1].text, factor.behavior)

    def test_steering_segment_and_empty_arrays(self):
        msg = SteeringFactorArray()
        factor = SteeringFactor(status=SteeringFactor.TURNING, behavior=PlanningBehavior.LANE_CHANGE)
        factor.pose = [self.pose(), self.pose()]
        msg.factors = [factor]
        self.wait(lambda: 'steering' in self.received, lambda: self.steering.publish(msg))
        markers = self.received['steering'].markers
        self.assertEqual(len(markers), 4)
        self.assertEqual([m.id for m in markers], [0, 1, 0, 1])
        self.assertEqual([m.text for m in markers[2:]], ['lane change', 'lane change'])
        self.received.clear()
        self.wait(lambda: 'steering' in self.received and not self.received['steering'].markers,
                  lambda: self.steering.publish(SteeringFactorArray()))

    def test_indexed_command_publishes(self):
        executable = Path(get_package_prefix('autoware_adapi_visualizers')) / 'lib/autoware_adapi_visualizers/planning_factors'
        self.assertTrue(executable.is_file())
        received = []
        sub = self.peer.create_subscription(MarkerArray, '/cli_fixture/markers', received.append, 1)
        pub = self.peer.create_publisher(VelocityFactorArray, '/cli_fixture/factors', 1)
        with open(os.devnull, 'w') as quiet:
            process = subprocess.Popen([str(executable), '--ros-args', '-r', '__node:=indexed_visualizer',
                                        '-r', '/visualizer/velocity_factors:=/cli_fixture/markers',
                                        '-r', '/api/planning/velocity_factors:=/cli_fixture/factors'], stdout=quiet, stderr=quiet)
            try:
                self.wait(lambda: bool(received), lambda: pub.publish(VelocityFactorArray()))
                self.assertIsNone(process.poll())
            finally:
                process.terminate()
                process.wait(timeout=10)
        self.peer.destroy_subscription(sub)
        self.peer.destroy_publisher(pub)


if __name__ == '__main__':
    unittest.main()
