# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run generated mains whose constructors stop their selected runtime."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

WRAPPER, ROS, THROW, SPINNING, LIBRARY, NATIVE_RUNNER, ROS_SINGLE = [
    Path(sys.argv.pop(1)).resolve() for _ in range(7)
]


class ConstructorShutdown(unittest.TestCase):
    def test_success_and_failure_with_selected_middleware(self):
        middleware = os.environ["RMW_IMPLEMENTATION"]
        native = middleware == "rmw_agnocast"
        for kind, executable, expected, marker in [
            ('wrapper', WRAPPER, 0, 'constructor shutdown complete'),
            ('ros', ROS, 0, 'constructor shutdown complete'),
            ('throw', THROW, 1, 'Failed to load node class: expected constructor failure'),
            ('spinning', SPINNING, 0, 'timer callback reached'),
            ('ros_single', ROS_SINGLE, 0, 'constructor shutdown complete'),
        ]:
            with self.subTest(middleware=middleware, kind=kind):
                env = os.environ.copy()
                directories = [str(LIBRARY.parent)] + [str(Path(p).absolute())
                    for p in env.get('LD_LIBRARY_PATH', '').split(os.pathsep) if p]
                env['LD_LIBRARY_PATH'] = os.pathsep.join(directories)
                command = [NATIVE_RUNNER, executable] if native else [executable]
                result = subprocess.run(command, env=env, text=True, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, timeout=30)
                (Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR']) / f'{kind}.log').write_text(result.stdout)
                self.assertEqual(result.returncode, expected, result.stdout)
                self.assertIn(marker, result.stdout)
                if expected == 0:
                    self.assertIn('node destroyed', result.stdout)


if __name__ == '__main__':
    unittest.main()
