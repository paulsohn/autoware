# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run the pinned loadable-RMW ownership probes as isolated process groups."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

PROBE, HOOK = [str(Path(value).resolve()) for value in sys.argv[1:]]
del sys.argv[1:]


class LoanContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.access('/dev/agnocast', os.R_OK | os.W_OK):
            raise RuntimeError('A matching loaded Agnocast kernel module/device is required')
        prefix = Path(os.environ['TEST_SRCDIR']) / '_main'
        cls.environment = dict(
            os.environ,
            AMENT_PREFIX_PATH=str(prefix),
            LD_LIBRARY_PATH=str(prefix / 'lib'),
            LD_PRELOAD=HOOK,
            RMW_IMPLEMENTATION='rmw_agnocast',
            ROS_DISABLE_LOANED_MESSAGES='0',
            AGNOCAST_RMW_TOPIC='/trajectory_loan_probe',
            AGNOCAST_BRIDGE_MODE='OFF',
            AGNOCAST_NO_DISCOVERY_AGENT='1',
            ENABLE_AGNOCAST='0',
            CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces>'
            '<NetworkInterface name="lo"/></Interfaces><AllowMulticast>false</AllowMulticast>'
            '</General><Discovery><ParticipantIndex>auto</ParticipantIndex>'
            '<Peers><Peer Address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>',
        )

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=os.environ['TEST_TMPDIR'])
        self.root = Path(self.temporary.name)
        self.children = []

    def tearDown(self):
        for child, log in reversed(self.children):
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGINT)
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=5)
            log.seek(0)
            print(log.read(), end='')
            log.close()
        self.temporary.cleanup()

    def start(self, role, mode, *arguments, **environment):
        log = tempfile.TemporaryFile(mode='w+')
        child = subprocess.Popen(
            [PROBE, role, mode, *arguments], cwd=self.root,
            env=dict(self.environment, **environment),
            stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        self.children.append((child, log))
        return child

    def finish(self, child, expected=0):
        self.assertEqual(child.wait(timeout=40), expected)

    def test_flat_and_dynamic_messages(self):
        for message in ['point', 'path', 'trajectory']:
            for mode, disabled in [('loan', '0'), ('copy', '1')]:
                with self.subTest(message=message, mode=mode):
                    reader = self.start('reader', mode, message, ROS_DISABLE_LOANED_MESSAGES=disabled)
                    writer = self.start('writer', mode, message)
                    self.finish(writer)
                    self.finish(reader)
                    # Each pair needs fresh synchronization files.
                    for path in self.root.iterdir():
                        path.unlink()

    def test_receiver_owned_cloud_views(self):
        for options in [
            {},
            {'AGNOCAST_RMW_HOST_VIEW': '1'},
            {'AGNOCAST_RMW_HOST_VIEW': '1', 'AGNOCAST_RMW_HOST_LOAN': '1'},
        ]:
            with self.subTest(options=options):
                environment = dict(AGNOCAST_RMW_HOST_CLOUD='1', **options)
                if options.get('AGNOCAST_RMW_HOST_VIEW'):
                    environment['AGNOCAST_VIEW_ADDRESS_FILE'] = 'view-address'
                reader = self.start('reader', 'host-cloud', **environment)
                writer = self.start('writer', 'host-cloud', **environment)
                self.finish(writer)
                self.finish(reader)
                for path in self.root.iterdir():
                    path.unlink()

    def test_retained_loan_across_pressure_and_restart(self):
        fast = self.start('fast', 'pressure')
        slow = self.start('slow', 'pressure')
        writer = self.start('writer', 'pressure')
        self.finish(slow)
        deadline = time.monotonic() + 12
        while not (self.root / 'restart_now').exists():
            self.assertLess(time.monotonic(), deadline, 'restart rendezvous timed out')
            self.assertIsNone(writer.poll(), 'writer exited before reader restart')
            time.sleep(0.01)
        restart = self.start('restart', 'pressure')
        self.finish(restart)
        self.finish(fast)
        self.finish(writer)


if __name__ == '__main__':
    unittest.main()
