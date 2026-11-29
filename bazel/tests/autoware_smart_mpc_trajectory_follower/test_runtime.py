# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise the original Smart MPC Python/native controller and ROS interfaces."""
import io
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from python.runfiles import runfiles
from python_ml_runtime import preload_gnu_unwinder

PACKAGE = 'autoware_smart_mpc_trajectory_follower'


class SmartMpc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.directory = Path(cls.scratch.name)
        os.environ['NUMBA_CACHE_DIR'] = str(cls.directory / 'numba')
        os.environ['MPLCONFIGDIR'] = str(cls.directory / 'matplotlib')
        cls.unwinder = preload_gnu_unwinder()
        from autoware_smart_mpc_trajectory_follower.scripts import drive_controller, drive_functions, drive_NN
        import numpy as np
        import torch
        cls.functions, cls.networks = drive_functions, drive_NN
        cls.controller_type = drive_controller.drive_controller
        cls.np, cls.torch = np, torch
        torch.set_num_threads(1)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_indexed_parameters_python_and_executable(self):
        from ament_index_python.packages import get_package_prefix, get_package_share_directory
        prefix = Path(get_package_prefix(PACKAGE))
        share = Path(get_package_share_directory(PACKAGE))
        for name in ['mpc_param.yaml', 'nominal_param.yaml', 'trained_model_param.yaml']:
            self.assertTrue((share / 'param' / name).is_file(), name)
        python = prefix / 'lib/python3.14/site-packages' / PACKAGE
        self.assertTrue((python / 'scripts/drive_controller.py').is_file())
        self.assertTrue((python / 'proxima_calc.so').is_file())
        executable = prefix / 'lib' / PACKAGE / 'pympc_trajectory_follower.py'
        self.assertTrue(os.access(executable, os.X_OK))
        import rclpy
        rclpy.init()
        peer = rclpy.create_node('smart_mpc_startup_peer')
        with tempfile.TemporaryFile(mode='w+') as log:
            child = subprocess.Popen([str(executable)], stdout=log, stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline and child.poll() is None:
                    if 'pympc_trajectory_follower' in peer.get_node_names():
                        break
                    rclpy.spin_once(peer, timeout_sec=0.1)
                else:
                    log.seek(0)
                    self.fail('Indexed node did not join the ROS graph: ' + log.read()[-3000:])
            finally:
                if child.poll() is None:
                    child.send_signal(signal.SIGINT)
                    try:
                        child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()
                peer.destroy_node()
                rclpy.shutdown()

    def test_mlp_native_predictions_and_jacobian(self):
        np, torch, functions = self.np, self.torch, self.functions
        torch.manual_seed(7)
        network = self.networks.DriveNeuralNetwork().double().eval()
        adapter = self.networks.transform_model_to_c(network, np.zeros((6, 9)), np.zeros(6), 1)
        x = torch.linspace(0.1, 0.9, 3 + functions.acc_ctrl_queue_size + functions.steer_ctrl_queue_size, dtype=torch.float64)

        def forward(value):
            return network(value[None])[0]
        actual = adapter.transform.error_prediction_with_diff(x.numpy())
        np.testing.assert_allclose(actual[:, 0], forward(x).detach().numpy(), rtol=1e-10, atol=1e-12)
        np.testing.assert_allclose(actual[:, 1:], torch.autograd.functional.jacobian(forward, x).numpy(), rtol=1e-8, atol=1e-12)

    def test_lstm_native_sequence_and_memory_reset(self):
        np, torch, functions = self.np, self.torch, self.functions
        torch.manual_seed(8)
        network = self.networks.DriveNeuralNetworkWithMemory().double().eval()
        adapter = self.networks.transform_model_with_memory_to_c(network, np.zeros((6, 9)), np.zeros(6), 1)
        dimension = 3 + functions.acc_ctrl_queue_size + functions.steer_ctrl_queue_size
        x = torch.linspace(0.1, 0.9, 3 * dimension, dtype=torch.float64).reshape(1, 3, dimension)
        expected = network(x).detach().numpy()[0]
        actual = np.array([adapter.transform.error_prediction(row.numpy(), -1) for row in x[0]])
        np.testing.assert_allclose(actual, expected, rtol=1e-9, atol=1e-11)
        self.assertGreater(np.linalg.norm(adapter.transform.get_h()), 0)
        hidden = network.lstm.hidden_size
        adapter.transform.set_lstm(np.zeros(hidden), np.zeros(hidden))
        np.testing.assert_allclose(adapter.transform.error_prediction(x[0, 0].numpy(), -1), expected[0], rtol=1e-9, atol=1e-11)

    def test_nominal_mpc_modes(self):
        np, functions = self.np, self.functions
        for mode in ['ilqr', 'mppi', 'mppi_ilqr']:
            with self.subTest(mode=mode):
                np.random.seed(9)
                controller = self.controller_type(use_trained_model=False, mode=mode)
                try:
                    desired = np.zeros((functions.N + 1, 8))
                    desired[:, 0] = 2.0 * functions.ctrl_time_step * functions.mpc_freq * np.arange(functions.N + 1)
                    desired[:, 2] = 2.0
                    state = np.array([0, 0, 2.0, 0, 0, 0])
                    command = controller.update_input_queue_and_get_optimal_control(
                        [0.0], [0.0], [0.0], state, desired)
                    self.assertEqual(command.shape, (2,))
                    self.assertTrue(np.isfinite(command).all())
                    self.assertLessEqual(abs(command[0]), max(functions.acc_lim_points))
                    self.assertLessEqual(abs(command[1]), max(functions.steer_lim_points))
                    self.assertEqual(controller.nominal_traj.shape[0], functions.N + 1)
                    self.assertTrue(np.isfinite(controller.nominal_traj).all())
                finally:
                    controller.stop_model_update()

    def test_learned_checkpoint_controller(self):
        np = self.np
        checkpoint = Path(runfiles.Create().Rlocation(sys.argv[2]))
        directory = checkpoint.parent
        controller = self.controller_type(
            use_trained_model=True, update_trained_model=False, model_file_name=str(checkpoint),
            load_polynomial_reg_dir=str(directory), load_GP_dir=str(directory), mode='ilqr')
        try:
            self.assertTrue(controller.use_trained_model)
            dimension = 3 + self.functions.acc_ctrl_queue_size + self.functions.steer_ctrl_queue_size
            self.assertTrue(np.isfinite(controller.transform_model.transform.error_prediction(np.zeros(dimension), -1)).all())
        finally:
            controller.stop_model_update()

    def test_short_seeded_simulation(self):
        directory = self.directory / 'simulation'
        directory.mkdir()
        source = runfiles.Create().Rlocation(sys.argv[1])
        shutil.copyfile(source, directory / 'slalom_course_data.csv')
        previous = Path.cwd()
        try:
            os.chdir(directory)
            from autoware_smart_mpc_trajectory_follower.python_simulator import python_simulator as simulation
            from matplotlib import ft2font
            # Exercise a native font exception after ROS imports, with a fresh cache.
            with self.assertRaises(RuntimeError):
                ft2font.FT2Font(io.BytesIO(b'not a font'))
            simulation.drive_sim(save_file=True, save_dir=str(directory / 'logs'), visualize=False,
                                 use_trained_model=False, t_range=[0, 0.2], seed=11)
            states = self.np.loadtxt(directory / 'logs/kinematic_state.csv', delimiter=',', ndmin=2)
            commands = self.np.loadtxt(directory / 'logs/control_cmd_orig.csv', delimiter=',', ndmin=2)
            self.assertGreater(len(states), 2)
            self.assertGreater(len(commands), 2)
            self.assertTrue(self.np.isfinite(states).all())
            self.assertTrue(self.np.isfinite(commands).all())
        finally:
            os.chdir(previous)

    def test_ros_control_and_predicted_trajectory(self):
        from autoware_adapi_v1_msgs.msg import OperationModeState
        from autoware_control_msgs.msg import Control
        from autoware_planning_msgs.msg import Trajectory, TrajectoryPoint
        from autoware_vehicle_msgs.msg import SteeringReport
        from geometry_msgs.msg import AccelWithCovarianceStamped
        from nav_msgs.msg import Odometry
        from pympc_trajectory_follower import PyMPCTrajectoryFollower
        import rclpy
        from rclpy.executors import SingleThreadedExecutor
        rclpy.init()
        peer = rclpy.create_node('smart_mpc_peer')
        node = PyMPCTrajectoryFollower()
        executor = SingleThreadedExecutor()
        executor.add_node(peer)
        executor.add_node(node)
        commands, predictions = [], []
        peer.create_subscription(Control, '/control/trajectory_follower/control_cmd', commands.append, 10)
        peer.create_subscription(Trajectory, '/control/trajectory_follower/lateral/predicted_trajectory', predictions.append, 10)
        trajectory = Trajectory()
        trajectory.header.frame_id = 'map'
        for i in range(120):
            point = TrajectoryPoint()
            point.pose.position.x = i * 0.5
            point.pose.orientation.w = 1.0
            point.longitudinal_velocity_mps = 2.0
            trajectory.points.append(point)
        odometry = Odometry()
        odometry.pose.pose.orientation.w = 1.0
        odometry.twist.twist.linear.x = 2.0
        operation = OperationModeState()
        operation.mode = OperationModeState.AUTONOMOUS
        operation.is_autoware_control_enabled = True
        publishers = [
            (peer.create_publisher(Trajectory, '/planning/trajectory', 1), trajectory),
            (peer.create_publisher(Odometry, '/localization/kinematic_state', 1), odometry),
            (peer.create_publisher(AccelWithCovarianceStamped, '/localization/acceleration', 1), AccelWithCovarianceStamped()),
            (peer.create_publisher(SteeringReport, '/vehicle/status/steering_status', 1), SteeringReport()),
            (peer.create_publisher(OperationModeState, '/system/operation_mode/state', 1), operation),
        ]
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline and (not commands or not predictions):
                for publisher, message in publishers:
                    publisher.publish(message)
                executor.spin_once(timeout_sec=0.03)
            self.assertTrue(commands, 'no control output')
            self.assertTrue(predictions, 'no predicted trajectory output')
            self.assertTrue(math.isfinite(commands[-1].longitudinal.acceleration))
            self.assertTrue(math.isfinite(commands[-1].lateral.steering_tire_angle))
            self.assertGreater(len(predictions[-1].points), 1)
        finally:
            node.controller.stop_model_update()
            executor.shutdown()
            node.destroy_node()
            peer.destroy_node()
            rclpy.shutdown()


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0], *sys.argv[3:]], verbosity=2)
