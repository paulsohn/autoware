# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise deployer-visible state, relocation, preservation and rejection."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

from bazel.deployments.resources import deployer

SOFTWARE, RESOURCES, CLI = [Path(arg).absolute() for arg in sys.argv[1:]]
del sys.argv[1:]
MAP = 'share/autoware_demo_map_asset/value.txt'
CALIBRATION = 'share/autoware_demo_calibration_asset/value.txt'


class DeployerTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='deployment with spaces ')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.state = self.root / 'state'
        self.state.mkdir()
        self.software = self.root / 'installed software'
        self.resources = self.root / 'installed assets'
        # Native transport is extracted once, before the deployer is invoked.
        deployer.unpack(SOFTWARE, self.software)
        deployer.unpack(RESOURCES, self.resources)

    def prepare(self, resources=None):
        with deployer.locked(self.state):
            return deployer.prepare(self.state, self.software, resources or self.resources)

    def run_cli(self, *args, success=True):
        result = subprocess.run([str(CLI), *map(str, args)], cwd='/',
                                env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'},
                                capture_output=True, text=True, timeout=40)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return result

    def second_resources(self):
        prefix = self.root / 'resource source'
        shutil.copytree(self.resources, prefix)
        (prefix / MAP).write_text('map-beta\n')
        return prefix

    def test_fixed_baseline_and_separate_initial_resource_injection(self):
        original_software = deployer.identity(deployer.content_inventory(self.software, links=True))
        a = self.prepare()
        root_a, manifest_a = deployer.selected(self.state)
        self.assertEqual(deployer.changes(self.state)['changes'], {})
        observed = json.loads(self.run_cli('run', '--state', self.state, '--', 'argument with spaces').stdout)
        self.assertEqual(observed['resources']['map'], 'map-alpha\n')
        self.assertEqual(observed['resources']['ml'], 'software-owned-model-fixture\n')
        self.assertEqual(observed['prefixes'][0], str(root_a / 'working'))
        self.assertNotIn(str(root_a / 'working'), observed['libraries'])
        self.assertEqual(observed['arguments'][-1], 'argument with spaces')
        self.assertEqual(observed['arguments'], ['argument with spaces'])
        self.assertEqual(Path(manifest_a['baseline_path']), self.resources)
        self.assertFalse((root_a / 'baseline').exists())
        self.assertFalse((self.state / 'resources').exists())

        calibration = root_a / 'working' / CALIBRATION
        calibration.write_text('wheelbase: 2.81\n')
        (root_a / 'working' / MAP).unlink()
        added = root_a / 'working/share/autoware_demo_calibration_asset/new.bin'
        added.write_bytes(b'\x00\xff\x01')
        status = json.loads(self.run_cli('status', '--state', self.state).stdout)
        self.assertEqual(len(status['changes']), 3)
        self.assertIn('+wheelbase: 2.81', status['changes'][CALIBRATION]['patch'])
        self.assertIsNone(status['changes'][MAP]['current'])
        self.assertIsNone(status['changes'][str(added.relative_to(root_a / 'working'))]['deployed'])
        checkpoint = self.root / 'calibration-checkpoint.tar'
        self.run_cli('checkpoint', '--state', self.state, '--output', checkpoint)
        with tarfile.open(checkpoint) as archive:
            self.assertEqual(archive.extractfile('working/' + CALIBRATION).read(), b'wheelbase: 2.81\n')
            self.assertEqual(json.load(archive.extractfile('changes.json'))['selection'], a)
        self.assertEqual(self.prepare(), a)
        self.assertEqual(calibration.read_text(), 'wheelbase: 2.81\n')
        (root_a / 'working' / MAP).write_text('map-alpha\n')
        deleted = 'share/autoware_demo_calibration_asset/package.xml'
        (root_a / 'working' / deleted).unlink()

        beta = self.second_resources()
        (beta / 'new-default.txt').write_text('new baseline default\n')
        working_before = deployer.inventory(self.state / 'working')
        with self.assertRaisesRegex(ValueError, 'baseline is fixed'):
            self.prepare(beta)
        self.assertEqual(deployer.inventory(self.state / 'working'), working_before)
        self.assertEqual(Path(deployer.selected(self.state)[1]['baseline_path']), self.resources)
        beta_state = self.root / 'separate-initial-deployment'
        with deployer.locked(beta_state):
            b = deployer.prepare(beta_state, self.software, beta)
        self.assertNotEqual(a, b)
        _, beta_manifest = deployer.selected(beta_state)
        self.assertEqual(manifest_a['software_sha256'], beta_manifest['software_sha256'])
        beta_result = json.loads(self.run_cli('run', '--state', beta_state).stdout)
        self.assertEqual(beta_result['resources']['map'], 'map-beta\n')
        self.assertEqual(beta_result['resources']['calibration'], 'wheelbase: 2.79\n')
        root_b, manifest_b = deployer.selected(self.state)
        self.assertEqual(deployer.inventory(self.state / 'working'), working_before)
        self.assertEqual(Path(manifest_b['baseline_path']), self.resources)
        difference = deployer.changes(self.state)['changes']
        self.assertNotIn(MAP, difference)
        self.assertNotIn('new-default.txt', difference)
        self.assertIsNone(difference[deleted]['current'])
        self.assertEqual(manifest_a['software_sha256'], manifest_b['software_sha256'])
        self.assertEqual(manifest_b['software_sha256'], original_software)
        self.assertFalse((self.state / 'software').exists())
        self.assertEqual(Path(manifest_a['software_path']), self.software)
        self.assertEqual(Path(manifest_b['software_path']), self.software)
        observed = json.loads(self.run_cli('run', '--state', self.state).stdout)
        self.assertEqual(observed['resources']['map'], 'map-alpha\n')
        self.assertEqual(observed['resources']['calibration'], 'wheelbase: 2.81\n')
        self.assertEqual(self.prepare(), a)
        self.assertEqual(deployer.selected(self.state)[0], root_a)
        self.assertEqual(calibration.read_text(), 'wheelbase: 2.81\n')
        self.assertEqual((self.resources / CALIBRATION).read_text(), 'wheelbase: 2.79\n')
        self.assertEqual(deployer.identity(deployer.content_inventory(self.software, links=True)), original_software)
        self.assertEqual(root_a, root_b)

    def test_software_keeps_models_but_no_asset_payload_or_marker(self):
        prefix = self.software
        files = list(prefix.rglob('*'))
        self.assertFalse(any('_asset' in str(path.relative_to(prefix)) for path in files))
        models = [path for path in files if path.name == 'value.txt' and path.is_file()]
        self.assertTrue(models)
        self.assertTrue(all(path.read_text() == 'software-owned-model-fixture\n' for path in models))

    def test_product_rejects_missing_required_resource(self):
        self.prepare()
        root, _ = deployer.selected(self.state)
        marker = root / 'working/share/ament_index/resource_index/packages/autoware_demo_map_asset'
        marker.unlink()
        self.run_cli('run', '--state', self.state, success=False)

    def test_software_and_baseline_modification_rejected(self):
        self.prepare()
        root, manifest = deployer.selected(self.state)
        software = Path(manifest['software_path']) / 'setup.bash'
        software.write_text(software.read_text() + '\n# changed\n')
        self.assertIn('Software content changed', self.run_cli('run', '--state', self.state, success=False).stderr)
        (self.resources / CALIBRATION).write_text('tampered\n')
        with self.assertRaisesRegex(ValueError, 'baseline was modified'):
            deployer.changes(self.state)

    def test_symlink_and_executable_resource_rejected(self):
        prefix = self.root / 'resources'
        shutil.copytree(self.resources, prefix)
        (prefix / MAP).unlink()
        (prefix / MAP).symlink_to('/etc/passwd')
        with self.assertRaisesRegex(ValueError, 'link'):
            deployer.pack(prefix, self.root / 'bad.tar')
        (prefix / MAP).unlink()
        (prefix / MAP).write_text('map\n')
        executable = prefix / 'arbitrary-command'
        executable.write_text('#!/bin/sh\n')
        executable.chmod(0o755)
        with self.assertRaisesRegex(ValueError, 'Executable'):
            deployer.pack(prefix, self.root / 'bad.tar')

    def test_archives_are_transport_only_and_escape_is_rejected(self):
        archive = self.root / 'unsafe.tar'
        with tarfile.open(archive, 'w') as output:
            member = tarfile.TarInfo('../escape')
            member.size = 1
            output.addfile(member, io.BytesIO(b'x'))
        with self.assertRaisesRegex(ValueError, 'directories, not archives'):
            self.prepare(archive)
        with self.assertRaises(tarfile.TarError):
            deployer.unpack(archive, self.root / 'unpacked')
        self.assertFalse((self.state / 'selection.json').exists())
        self.assertFalse((self.root / 'escape').exists())

    def test_binary_and_permission_changes_are_trackable(self):
        prefix = self.root / 'binary-baseline'
        shutil.copytree(self.resources, prefix)
        binary_name = 'share/autoware_demo_calibration_asset/calibration.bin'
        (prefix / binary_name).write_bytes(b'\x00\xff')
        self.prepare(prefix)
        root, _ = deployer.selected(self.state)
        (root / 'working' / binary_name).write_bytes(b'\x00\xfe')
        (root / 'working' / CALIBRATION).chmod(0o640)
        report = deployer.changes(self.state)['changes']
        self.assertNotEqual(report[binary_name]['deployed']['sha256'], report[binary_name]['current']['sha256'])
        self.assertNotIn('patch', report[binary_name])
        self.assertEqual(report[CALIBRATION]['current']['mode'], 0o640)

    def test_restart_preserves_working_set_and_rejects_another_baseline(self):
        args = ['start', '--software', self.software, '--resources', self.resources, '--state', self.state]
        self.run_cli(*args)
        root, _ = deployer.selected(self.state)
        (root / 'working' / CALIBRATION).write_text('wheelbase: 2.85\n')
        output = json.loads(self.run_cli(*args).stdout)
        self.assertEqual(output['resources']['calibration'], 'wheelbase: 2.85\n')
        beta = self.second_resources()
        args[args.index(self.resources)] = beta
        result = self.run_cli(*args, success=False)
        self.assertIn('baseline is fixed', result.stderr)
        self.assertEqual((root / 'working' / CALIBRATION).read_text(), 'wheelbase: 2.85\n')
        self.assertEqual(deployer.selected(self.state)[0], root)

    def test_software_update_reuses_calibration_for_unchanged_resource_baseline(self):
        a = self.prepare()
        old, _ = deployer.selected(self.state)
        (old / 'working' / CALIBRATION).write_text('wheelbase: 2.91\n')
        software_tree = self.root / 'updated-software'
        shutil.copytree(self.software, software_tree, symlinks=True)
        (software_tree / 'release-note.txt').write_text('software update\n')
        with deployer.locked(self.state):
            b = deployer.prepare(self.state, software_tree, self.resources)
        updated, _ = deployer.selected(self.state)
        self.assertNotEqual(a, b)
        self.assertEqual(old, updated)
        self.assertEqual((old / 'working').resolve(), (updated / 'working').resolve())
        self.assertEqual((updated / 'working' / CALIBRATION).read_text(), 'wheelbase: 2.91\n')
        self.assertEqual(self.prepare(), a)
        self.assertEqual((deployer.selected(self.state)[0] / 'working' / CALIBRATION).read_text(), 'wheelbase: 2.91\n')

    def test_readonly_software_runs_in_place_and_identity_survives_relocation(self):
        expected = deployer.identity(deployer.content_inventory(self.software, links=True))
        for path in self.software.rglob('*'):
            if path.is_file() and not path.is_symlink():
                path.chmod(0o555 if path.stat().st_mode & 0o111 else 0o444)
        for path in self.resources.rglob('*'):
            if path.is_file():
                path.chmod(0o444)
        self.resources.chmod(0o555)
        self.addCleanup(self.resources.chmod, 0o755)
        self.assertEqual(deployer.identity(deployer.content_inventory(self.software, links=True)), expected)
        a = self.prepare()
        (self.state / 'working/new-calibration.txt').write_text('writable working root\n')
        observed = json.loads(self.run_cli('run', '--state', self.state).stdout)
        self.assertTrue(Path(observed['executable']).is_relative_to(self.software))
        self.assertFalse((self.state / 'software').exists())
        relocated = self.root / 'relocated-software'
        shutil.copytree(self.software, relocated, symlinks=True)
        with deployer.locked(self.state):
            b = deployer.prepare(self.state, relocated, self.resources)
        self.assertEqual(a, b)
        observed = json.loads(self.run_cli('run', '--state', self.state).stdout)
        self.assertTrue(Path(observed['executable']).is_relative_to(relocated))

    def test_generated_outputs_are_separate_and_survive_restart(self):
        args = ['start', '--software', self.software, '--resources', self.resources, '--state', self.state]
        observed = json.loads(self.run_cli(*args).stdout)
        generated = Path(observed['generated'])
        self.assertEqual(generated, self.state / 'generated')
        for name in ('rosbag/example.record', 'engines/example.engine'):
            self.assertTrue((generated / name).is_file())
        (generated / 'retained.record').write_text('recorded output\n')
        self.run_cli(*args)
        self.assertEqual((generated / 'retained.record').read_text(), 'recorded output\n')
        self.assertEqual(deployer.changes(self.state)['changes'], {})
        checkpoint = self.root / 'resources-only.tar'
        deployer.checkpoint(self.state, checkpoint)
        with tarfile.open(checkpoint) as archive:
            self.assertFalse(any('generated' in name or 'example.engine' in name for name in archive.getnames()))

    def test_non_ros_entrypoint_needs_no_launch_profile_or_vehicle_assignment(self):
        self.state = self.root / 'non-ros:state'
        software = self.root / 'native-product'
        resources = self.root / 'plain-resources'
        software.mkdir()
        resources.mkdir()
        (resources / 'configuration.txt').write_text('unified configuration\n')
        entrypoint = software / 'run'
        entrypoint.write_text('#!/bin/sh\nset -eu\ncat "$AUTOWARE_RESOURCE_PREFIX/configuration.txt"\n'
                              'printf "%s\\n" "$@"\nprintf "generated\\n" > "$AUTOWARE_GENERATED_DIR/output.txt"\n')
        entrypoint.chmod(0o755)
        result = self.run_cli('start', '--software', software, '--resources', resources,
                              '--state', self.state, '--', 'argument with spaces')
        self.assertEqual(result.stdout.splitlines(), ['unified configuration', 'argument with spaces'])
        self.assertTrue((self.state / 'generated/output.txt').is_file())
        self.assertFalse((self.state / 'vehicle.json').exists())
        _, manifest = deployer.selected(self.state)
        self.assertNotIn('profile', manifest)
        self.assertNotIn('vehicle', manifest)

    def test_legacy_state_is_rejected_without_resetting_data(self):
        (self.state / 'deployments').mkdir()
        record = self.state / 'calibration-record.txt'
        record.write_text('preserve me\n')
        with self.assertRaisesRegex(ValueError, 'explicit migration'):
            self.prepare()
        self.assertEqual(record.read_text(), 'preserve me\n')
        self.assertFalse((self.state / 'working').exists())

    def test_missing_or_unbound_working_set_is_not_automatically_reseeded(self):
        working = self.state / 'working'
        working.mkdir()
        (working / 'calibration.txt').write_text('preserve orphaned data\n')
        with self.assertRaisesRegex(ValueError, 'without baseline metadata'):
            self.prepare()
        self.assertEqual((working / 'calibration.txt').read_text(), 'preserve orphaned data\n')
        shutil.rmtree(working)
        self.prepare()
        shutil.rmtree(working)
        with self.assertRaisesRegex(ValueError, 'explicit recovery'):
            self.prepare()
        self.assertFalse(working.exists())


if __name__ == '__main__':
    unittest.main()
