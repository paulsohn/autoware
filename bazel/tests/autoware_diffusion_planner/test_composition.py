# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Load each ORT backend in the unwrapped, externally supplied ROS container."""
from pathlib import Path
import subprocess
import time
import unittest

from ament_index_python.packages import get_package_prefix
from composition_interfaces.srv import LoadNode
from entrypoint_fixture import indexed_models, model_parameters
import rclpy
from rclpy.parameter import Parameter


class ComponentContainer(unittest.TestCase):
    def test_prepares_each_ort_backend(self):
        prefix = Path(get_package_prefix('autoware_diffusion_planner')).absolute()
        library_directory = prefix / 'lib'
        # Require the installed SDK closure even if a cached archive still has adjacent providers.
        required = [
            'libonnxruntime.so', 'libonnxruntime.so.1',
            'libonnxruntime_providers_shared.so', 'libonnxruntime_providers_cuda.so',
            'libonnxruntime_providers_tensorrt.so', 'libz.so.1',
        ] + [f'libcudnn{name}.so.9' for name in (
            '', '_adv', '_cnn', '_ops', '_graph', '_heuristic',
            '_engines_precompiled', '_engines_runtime_compiled', '_engines_tensor_ir',
        )]
        for filename in required:
            self.assertTrue((library_directory / filename).is_file(), library_directory / filename)
        container = Path(get_package_prefix('rclcpp_components')).absolute() / 'lib/rclcpp_components/component_container'
        self.assertTrue(container.is_file(), container)
        rclpy.init()
        peer = rclpy.create_node('diffusion_component_peer')
        try:
            with indexed_models() as (work, weights, plugins, env):
                env['LD_LIBRARY_PATH'] = str(library_directory)
                env.pop('LD_PRELOAD', None)
                for backend in ('ort_cpu', 'ort_cuda', 'ort_tensorrt'):
                    with self.subTest(backend=backend):
                        name = 'diffusion_' + backend + '_container'
                        client = peer.create_client(LoadNode, f'/{name}/_container/load_node')
                        log_path = work / (backend + '.log')
                        try:
                            with log_path.open('w') as log:
                                process = subprocess.Popen(
                                    [str(container), '--ros-args', '-r', f'__node:={name}'],
                                    cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT)
                                try:
                                    deadline = time.monotonic() + 25
                                    while not client.wait_for_service(timeout_sec=0.1):
                                        self.assertIsNone(process.poll(), log_path.read_text())
                                        self.assertLess(time.monotonic(), deadline, log_path.read_text())
                                    request = LoadNode.Request(
                                        package_name='autoware_diffusion_planner',
                                        plugin_name='autoware::diffusion_planner::DiffusionPlanner',
                                        node_name='diffusion_' + backend,
                                        parameters=[
                                            Parameter(key, value=value).to_parameter_msg()
                                            for key, value in model_parameters(backend, work, weights, plugins).items()])
                                    client.call_async(request)
                                    # Successful build_only exits inside the constructor before an RPC response.
                                    try:
                                        process.wait(timeout=150)
                                    except subprocess.TimeoutExpired:
                                        self.fail('Container did not finish build_only:\n' + log_path.read_text())
                                    output = log_path.read_text()
                                    self.assertEqual(process.returncode, 0, output)
                                    self.assertIn('Build only mode enabled. Exiting after loading model.', output)
                                    self.assertEqual(len(list(weights.iterdir())), 5)
                                finally:
                                    if process.poll() is None:
                                        process.terminate()
                                        try:
                                            process.wait(timeout=5)
                                        except subprocess.TimeoutExpired:
                                            process.kill()
                                            process.wait(timeout=5)
                        finally:
                            peer.destroy_client(client)
        finally:
            peer.destroy_node()
            rclpy.shutdown()


if __name__ == '__main__':
    unittest.main()
