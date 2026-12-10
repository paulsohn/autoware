# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Qualify fresh native/scoped crop groups and the cold DDS diagnostic boundary."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import unittest

from bazel.tests.scoped_pointcloud_loans.run_case import input_path, run_group

OBSERVER, CASE = [str(input_path(value)) for value in sys.argv[1:3]]
CASE_ARGS = sys.argv[3:]
del sys.argv[1:]


class CropPipeline(unittest.TestCase):
    def run_case(self, mode, destination):
        run_group([CASE, mode, str(destination), *CASE_ARGS])

    def test_native_and_scoped_payloads(self):
        root = Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR']) / 'payloads'
        root.mkdir()
        for mode in ['agnocast', 'scope']:
            self.run_case(mode, root / (mode + '.csv'))

    def test_cold_cyclone_diagnostic(self):
        root = Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR']) / 'cold'
        root.mkdir()
        ready, result = root / 'ready', root / 'diagnostics.txt'
        prefix = Path(os.environ['RUNFILES_DIR']) / '_main'
        environment = dict(os.environ, AMENT_PREFIX_PATH=str(prefix),
                           LD_LIBRARY_PATH=str(prefix / 'lib'),
                           RMW_IMPLEMENTATION='rmw_cyclonedds_cpp')
        environment.pop('LD_PRELOAD', None)
        environment['CYCLONEDDS_URI'] = (
            '<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/>'
            '</Interfaces><AllowMulticast>false</AllowMulticast></General>'
            '<Discovery><ParticipantIndex>auto</ParticipantIndex><Peers>'
            '<Peer Address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>')
        with (root / 'observer.log').open('w') as log:
            observer = subprocess.Popen([OBSERVER, str(ready), str(result)], env=environment,
                                        stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                deadline = time.monotonic() + 12
                while not ready.exists():
                    self.assertIsNone(observer.poll(), 'diagnostic observer exited before readiness')
                    self.assertLess(time.monotonic(), deadline, 'diagnostic observer did not become ready')
                    time.sleep(0.01)
                self.run_case('scope', root / 'scope.csv')
                self.assertEqual(observer.wait(timeout=15), 0)
                self.assertEqual(result.read_text().strip(), '60')
            finally:
                if observer.poll() is None:
                    os.killpg(observer.pid, signal.SIGINT)
                    try:
                        observer.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(observer.pid, signal.SIGKILL)
                        observer.wait(timeout=5)


if __name__ == '__main__':
    unittest.main()
