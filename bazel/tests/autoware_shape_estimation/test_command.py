# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Qualify installed CPU/learned commands without test-only SDK preloads."""
import hashlib
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from ament_index_python.packages import get_package_prefix, get_package_share_directory

MODE = sys.argv.pop(1)
MODELS = [Path(sys.argv.pop(1)).resolve() for _ in range(2)] if MODE == 'gpu' else []


def identity(path):
    with path.open('rb') as stream:
        return path.stat().st_size, path.stat().st_mtime_ns, hashlib.file_digest(stream, 'sha256').hexdigest()


def environment():
    env = dict(os.environ)
    for variable in ('LD_LIBRARY_PATH', 'AMENT_PREFIX_PATH'):
        env[variable] = os.pathsep.join(str(Path(p).absolute())
            for p in env.get(variable, '').split(os.pathsep) if p)
    if 'LD_PRELOAD' in env:
        raise RuntimeError('The public command must own its SDK setup')
    return env


class LearnedShapeCommand(unittest.TestCase):
    def test_prepares_both_batch_profiles_and_reuses_caches(self):
        package = 'autoware_shape_estimation'
        executable = Path(get_package_prefix(package)) / 'lib' / package / 'shape_estimation_node'
        parameters = Path(get_package_share_directory(package)) / 'config/shape_estimation.param.yaml'
        env = environment()
        for batch, source in enumerate(MODELS, 1):
            with self.subTest(batch=batch), tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                before = identity(source)
                model = work / 'shape.onnx'
                engine = model.with_suffix('.engine')
                shutil.copyfile(source, model)
                args = [str(executable.absolute()), '--ros-args', '--params-file', str(parameters.resolve())]
                for key, value in {
                    'model_path': model,
                    'model_params.use_ml_shape_estimator': 'true',
                    'model_params.precision': 'fp32',
                    'model_params.batch_size': batch,
                    'model_params.build_only': 'true',
                }.items():
                    args.extend(['-p', f'{key}:={value}'])
                cached = None
                for phase in ('cold', 'warm'):
                    result = subprocess.run(args, cwd=work, env=env, text=True,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
                    (Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR']) / f'batch_{batch}_{phase}.log').write_text(result.stdout)
                    self.assertEqual(result.returncode, 0, result.stdout)
                    self.assertIn('TensorRT engine is built and shutdown node.', result.stdout)
                    self.assertTrue(engine.is_file(), result.stdout)
                    self.assertGreater(engine.stat().st_size, 0)
                    if cached is not None:
                        self.assertEqual(identity(engine), cached, 'Warm command rewrote its engine')
                    cached = identity(engine)
                    self.assertEqual(identity(source), before)


class CpuShapeCommand(unittest.TestCase):
    def test_starts_with_indexed_parameters_and_stops(self):
        import rclpy
        from rcl_interfaces.srv import GetParameters

        package = 'autoware_shape_estimation'
        executable = Path(get_package_prefix(package)) / 'lib' / package / 'shape_estimation_node'
        parameters = Path(get_package_share_directory(package)) / 'config/shape_estimation.param.yaml'
        rclpy.init(args=[])
        peer = rclpy.create_node('shape_command_peer')
        client = peer.create_client(GetParameters, '/shape_command_under_test/get_parameters')
        try:
            with tempfile.TemporaryDirectory() as work, tempfile.TemporaryFile(mode='w+') as log:
                args = [str(executable.absolute()), '--ros-args', '--params-file',
                    str(parameters.resolve()), '-r', '__node:=shape_command_under_test']
                process = subprocess.Popen(args, cwd=work, env=environment(),
                    stdout=log, stderr=subprocess.STDOUT)

                def logs():
                    return os.pread(log.fileno(), os.fstat(log.fileno()).st_size, 0).decode(errors='replace')

                try:
                    deadline = time.monotonic() + 30
                    while not client.wait_for_service(timeout_sec=0.1):
                        self.assertIsNone(process.poll(), logs())
                        self.assertLess(time.monotonic(), deadline, logs())
                    request = GetParameters.Request(names=['use_corrector', 'use_filter', 'use_vehicle_reference_yaw'])
                    future = client.call_async(request)
                    rclpy.spin_until_future_complete(peer, future, timeout_sec=10)
                    self.assertTrue(future.done(), logs())
                    self.assertEqual([v.bool_value for v in future.result().values], [True, True, False])
                    process.send_signal(signal.SIGINT)
                    self.assertEqual(process.wait(timeout=10), 0, logs())
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait()
                    (Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR']) / 'cpu_command.log').write_text(logs())
        finally:
            peer.destroy_node()
            rclpy.shutdown()


if __name__ == '__main__':
    unittest.main(defaultTest='LearnedShapeCommand' if MODE == 'gpu' else 'CpuShapeCommand')
