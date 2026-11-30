# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Temporary immutable indexed weights and parameters for public node entrypoints."""
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import tempfile

from ament_index_python.packages import get_package_share_directory


@contextmanager
def indexed_models():
    source = Path(get_package_share_directory('autoware_diffusion_planner_models'))
    plugins = Path(get_package_share_directory('autoware_tensorrt_plugins')) / 'plugins/libautoware_tensorrt_plugins.so'
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        weights = work / 'weights'
        weights.mkdir()
        for file in source.iterdir():
            if file.suffix == '.onnx' or file.name == 'diffusion_planner.param.json':
                destination = weights / file.name
                shutil.copyfile(file, destination)
                destination.chmod(0o400)
        if len(list(weights.iterdir())) != 5:
            raise AssertionError('Expected four indexed ONNX models and their parameter JSON')
        weights.chmod(0o500)
        env = dict(os.environ)
        for variable in ('LD_LIBRARY_PATH', 'AMENT_PREFIX_PATH'):
            env[variable] = os.pathsep.join(
                str(Path(path).absolute())
                for path in env.get(variable, '').split(os.pathsep) if path)
        env['ROS_HOME'] = str(work / 'ros')
        try:
            yield work, weights, plugins.absolute(), env
        finally:
            weights.chmod(0o700)


def model_parameters(backend, work, weights, plugins):
    return {
        'model.backend': backend,
        'model.type': 'single_step',
        'model.base_model_directory': str(weights),
        'model.engine_cache_directory': str(work / backend),
        'model.use_cuda_graph': False,
        'plugins_path': str(plugins),
        'build_only': True,
        'wheel_radius': 0.39, 'wheel_width': 0.42,
        'wheel_base': 2.74, 'wheel_tread': 1.64,
        'front_overhang': 1.0, 'rear_overhang': 1.03,
        'left_overhang': 0.1, 'right_overhang': 0.1,
        'vehicle_height': 2.5, 'max_steer_angle': 0.7,
    }
