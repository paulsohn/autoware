# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run the unchanged complete core peer against separately injected map data."""
from pathlib import Path
import shlex
import subprocess
import sys
import tarfile
import tempfile
import unittest

from bazel.deployments.resources import deployer

SOFTWARE, RESOURCES, PROFILE, CLI, PEER = [Path(arg).absolute() for arg in sys.argv[1:]]
del sys.argv[1:]


class CoreTest(unittest.TestCase):
    def test_core_with_external_map_prefix(self):
        with tempfile.TemporaryDirectory(prefix='injected-core-') as temporary:
            root = Path(temporary)
            state = root / 'state'
            software = root / 'software'
            resources = root / 'baseline'
            deployer.unpack(SOFTWARE, software)
            deployer.unpack(RESOURCES, resources)
            with deployer.locked(state):
                deployment = deployer.install(state, software, resources, PROFILE, 'synthetic-core')
                deployer.activate(state, deployment)
            selected, manifest = deployer.selected(state)
            self.assertEqual(Path(manifest['software_path']), software)
            self.assertFalse((state / 'software').exists())
            self.assertFalse((software / 'core_headless.runfiles/_main/share/autoware_map_asset').exists())
            self.assertTrue((selected / 'working/share/autoware_map_asset/pointcloud_map.pcd').is_file())
            launcher = root / 'launch'
            launcher.write_text('#!/bin/sh\nexec ' + shlex.join([str(CLI), 'run', '--state', str(state)]) + ' "$@"\n')
            launcher.chmod(0o755)
            peer = root / 'peer'
            peer.mkdir()
            with tarfile.open(PEER) as archive:
                archive.extractall(peer, filter='data')
            environment = {'PATH': '/usr/bin:/bin', 'HOME': str(root), 'TEST_TMPDIR': str(root),
                           'PYTHONDONTWRITEBYTECODE': '1'}
            result = subprocess.run([str(peer / 'runtime/verify'), str(launcher)],
                                    env=environment, cwd='/', capture_output=True, text=True, timeout=240)
            if result.returncode:
                print(result.stdout[-24000:], result.stderr[-8000:], flush=True)
            self.assertEqual(result.returncode, 0, 'Complete original core behavior peer failed')
            self.assertEqual(deployer.changes(state)['changes'], {})


if __name__ == '__main__':
    unittest.main()
