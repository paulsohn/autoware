# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Load real indexed models through the public build-only node command."""
from pathlib import Path
import subprocess
import sys
import unittest

from ament_index_python.packages import get_package_prefix
from entrypoint_fixture import indexed_models, model_parameters

BACKENDS = sys.argv[1:]
del sys.argv[1:]


class IndexedEntrypoint(unittest.TestCase):
    def test_prepares_each_selected_backend(self):
        executable = Path(get_package_prefix('autoware_diffusion_planner')) / 'lib/autoware_diffusion_planner/autoware_diffusion_planner_node'
        with indexed_models() as (work, weights, plugins, env):
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    arguments = [str(executable.absolute()), '--ros-args']
                    for name, value in model_parameters(backend, work, weights, plugins).items():
                        value = str(value).lower() if isinstance(value, bool) else str(value)
                        arguments.extend(['-p', f'{name}:={value}'])
                    result = subprocess.run(
                        arguments, cwd=work, env=env, capture_output=True, text=True, timeout=150)
                    output = result.stdout + result.stderr
                    self.assertEqual(result.returncode, 0, output)
                    self.assertIn('Build only mode enabled', output)
                    self.assertEqual(len(list(weights.iterdir())), 5)


if __name__ == '__main__':
    unittest.main()
