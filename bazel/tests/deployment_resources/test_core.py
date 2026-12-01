# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run the complete core peer, then observe persistent parameter and launch edits."""
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tarfile
import tempfile
import unittest

from bazel.deployments.resources import deployer

SOFTWARE, RESOURCES, CLI, PEER = [Path(arg).absolute() for arg in sys.argv[1:]]
del sys.argv[1:]


class CoreTest(unittest.TestCase):
    def test_core_with_editable_resources(self):
        with tempfile.TemporaryDirectory(prefix='injected-core-') as temporary:
            root = Path(temporary)
            state = root / 'state'
            software = root / 'software'
            resources = root / 'baseline'
            deployer.unpack(SOFTWARE, software)
            deployer.unpack(RESOURCES, resources)
            with deployer.locked(state):
                deployer.prepare(state, software, resources)
            selected, manifest = deployer.selected(state)
            self.assertEqual(Path(manifest['software_path']), software)
            self.assertFalse((state / 'software').exists())
            for package in ('autoware_map_asset', 'autoware_core', 'autoware_core_control'):
                self.assertFalse((software / 'core_headless.runfiles/_main/share' / package).exists())
                self.assertTrue((selected / 'working/share' / package / 'package.xml').is_file())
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

            prefix = peer / 'core_system_headless_launch_test.runfiles/_main'
            field_environment = dict(environment, RUNFILES_DIR=str(prefix.parent), AMENT_PREFIX_PATH=str(prefix),
                                     LD_LIBRARY_PATH=str(prefix / 'lib'), PYTHONNOUSERSITE='1',
                                     CORE_SYSTEM_BUNDLE_LAUNCHER=str(launcher), ENABLE_AGNOCAST='0',
                                     RMW_IMPLEMENTATION='rmw_cyclonedds_cpp', ROS_DISTRO='lyrical',
                                     ROS_DOMAIN_ID='87', OMP_NUM_THREADS='1')

            def run_edited_core(api):
                # Ordinary restart must neither reset edits nor import new defaults.
                with deployer.locked(state):
                    deployer.prepare(state, software, resources)
                result = subprocess.run(
                    [str(peer / 'core_system_headless_launch_test'),
                     str(Path(__file__).with_name('field_probe.py').absolute())],
                    env=dict(field_environment, FIELD_EXPECT_API=api), cwd='/',
                    capture_output=True, text=True, timeout=180)
                if result.returncode:
                    print(result.stdout[-24000:], result.stderr[-8000:], flush=True)
                self.assertEqual(result.returncode, 0, 'Edited core resource behavior failed')

            parameter = 'share/autoware_core_control/config/simple_pure_pursuit.param.yaml'
            launch = 'share/autoware_core/launch/autoware_core.launch.xml'
            config = state / 'working' / parameter
            original = config.read_text()
            self.assertIn('lookahead_gain: 1.0', original)
            config.write_text(original.replace('lookahead_gain: 1.0', 'lookahead_gain: 1.25'))
            run_edited_core('true')

            source = state / 'working' / launch
            original = source.read_text()
            self.assertIn('name="launch_api" default="true"', original)
            source.write_text(original.replace('name="launch_api" default="true"',
                                              'name="launch_api" default="false"'))
            run_edited_core('false')
            report = deployer.changes(state)
            self.assertEqual(set(report['changes']), {parameter, launch})
            self.assertIn('+    lookahead_gain: 1.25', report['changes'][parameter]['patch'])
            self.assertIn('default="false"', report['changes'][launch]['patch'])
            self.assertEqual(report['software_sha256'], manifest['software_sha256'])
            self.assertEqual(report['resources_sha256'], manifest['resources_sha256'])
            self.assertEqual(deployer.identity(deployer.content_inventory(software, links=True)),
                             manifest['software_sha256'])
            snapshot = root / 'field-edits.tar'
            self.assertEqual(deployer.checkpoint(state, snapshot), report)
            with tarfile.open(snapshot) as archive:
                self.assertEqual(json.load(archive.extractfile('changes.json')), report)
                self.assertIn(b'lookahead_gain: 1.25', archive.extractfile('working/' + parameter).read())
                self.assertTrue(all(member.name == 'changes.json' or member.name == 'working' or
                                    member.name.startswith('working/') for member in archive))
            self.assertTrue(any((state / 'generated/ros_logs').rglob('*.log')))


if __name__ == '__main__':
    unittest.main()
