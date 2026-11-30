# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise declared ROS/scientific consumers through the public Python launcher."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROBE = Path(sys.argv.pop(1)).resolve(strict=True)


def run(command, *arguments, cwd):
    env = dict(os.environ)
    env['LD_LIBRARY_PATH'] = os.pathsep.join(str(Path(path).resolve())
        for path in env.get('LD_LIBRARY_PATH', '').split(os.pathsep) if path)
    return subprocess.run([str(command), *arguments], cwd=cwd, env=env,
        text=True, capture_output=True, timeout=60)


class GnuPythonEntrypoint(unittest.TestCase):
    def check_native_behavior(self, command, directory, value):
        result = run(command, '--value', str(value), cwd=directory)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout.splitlines()[-1])
        self.assertEqual(payload['value'], value)
        self.assertEqual(payload['main'], '__main__')
        self.assertEqual(payload['file'], 'gnu_import_probe.py')
        self.assertTrue(payload['native_exception'])
        self.assertGreater(payload['png_bytes'], 1000)

    def test_direct_subprocess_native_behavior(self):
        with tempfile.TemporaryDirectory() as directory:
            self.check_native_behavior(PROBE, directory, 17)

    def test_symlinked_command_from_directory_with_spaces(self):
        with tempfile.TemporaryDirectory(prefix='gnu python runtime ') as directory:
            first = Path(directory) / 'first hop'
            command = Path(directory) / 'installed command'
            first.symlink_to(PROBE)
            command.symlink_to(first)
            self.check_native_behavior(command, directory, 23)

    def test_original_main_identity_in_help(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run(PROBE, '--help', cwd=directory)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('gnu_import_probe.py', result.stdout)
        self.assertNotIn('_gnu_main', result.stdout)
        self.assertIn('--value', result.stdout)


if __name__ == '__main__':
    unittest.main()
