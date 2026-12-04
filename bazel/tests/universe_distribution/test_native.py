# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise the complete replay from relocated software and separate fixtures."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest

SOFTWARE, CHECKS = [Path(arg).resolve() for arg in sys.argv[1:]]
del sys.argv[1:]


class NativeDistribution(unittest.TestCase):
    def test_relocated_replay(self):
        with tempfile.TemporaryDirectory(prefix='universe distribution ') as temporary:
            root = Path(temporary)
            for name, archive in [('software', SOFTWARE), ('checks', CHECKS)]:
                destination = root / name
                destination.mkdir()
                with tarfile.open(archive) as source:
                    source.extractall(destination, filter='data')
                for path in destination.rglob('*'):
                    if path.is_symlink():
                        self.assertTrue(path.resolve().is_relative_to(destination), str(path))
                        self.assertTrue(path.exists(), str(path))
            home, work = root / 'home', root / 'work'
            home.mkdir()
            work.mkdir()
            results = Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR'])
            environment = {'HOME': str(home), 'LOGNAME': 'runtime', 'PATH': '/usr/bin:/bin',
                           'TEST_UNDECLARED_OUTPUTS_DIR': str(results)}
            result = subprocess.run([
                str(root / 'checks/universe_distribution/verify'),
                str(root / 'software/run_modular'),
            ], cwd=work, env=environment, capture_output=True, text=True, timeout=300)
            output = result.stdout + result.stderr
            (results / 'peer.log').write_text(output)
            self.assertEqual(result.returncode, 0, output)
            self.assertEqual(json.loads((results / 'replay-result.json').read_text()), {
                'tests': 1, 'errors': 0, 'failures': 0, 'skipped': 0, 'successful': True})
            product = (results / 'product.log').read_text()
            self.assertNotIn('process has died', product)
            started = set(re.findall(r'\[([^\[\]]+)\]: process started with pid', product))
            stopped = set(re.findall(r'\[([^\[\]]+)\]: process has finished cleanly', product))
            self.assertEqual(len(started), 68)
            self.assertEqual(started, stopped)
            print('Relocated complete replay: 68 clean product processes', flush=True)


if __name__ == '__main__':
    unittest.main()
