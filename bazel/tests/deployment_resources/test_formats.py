# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Inspect actual OCI blobs and check out the matching application OSTree."""
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

from bazel.deployments.resources.deployer import content_inventory, sha256
from third_party.ostree.tool import extract_sdk, run

OCI, OSTREE, SDK = [Path(arg).absolute() for arg in sys.argv[1:]]
del sys.argv[1:]


class FormatsTest(unittest.TestCase):
    def test_same_injectable_payload_in_oci_and_ostree(self):
        with tempfile.TemporaryDirectory(prefix='resource formats ') as temporary:
            root = Path(temporary)
            oci = root / 'oci'
            oci.mkdir()
            with tarfile.open(OCI) as archive:
                archive.extractall(oci, filter='data')

            def blob(digest):
                kind, value = digest.split(':')
                self.assertEqual(kind, 'sha256')
                path = oci / 'blobs/sha256' / value
                self.assertEqual(sha256(path), value)
                return path

            descriptor = json.loads((oci / 'index.json').read_text())['manifests'][0]
            manifest = json.loads(blob(descriptor['digest']).read_text())
            # rules_img can wrap a single-platform manifest in an index.
            if 'manifests' in manifest:
                manifest = json.loads(blob(manifest['manifests'][0]['digest']).read_text())
            config = json.loads(blob(manifest['config']['digest']).read_text())
            self.assertEqual(config['config']['Entrypoint'], ['/usr/lib/autoware-deployment/start'])
            image_root = root / 'image'
            image_root.mkdir()
            for layer in manifest['layers']:
                with tarfile.open(blob(layer['digest'])) as archive:
                    archive.extractall(image_root, filter='data')

            sdk = extract_sdk(SDK, root / 'sdk')
            distribution = root / 'ostree'
            distribution.mkdir()
            with tarfile.open(OSTREE) as archive:
                archive.extractall(distribution, filter='data')
            metadata = json.loads((distribution / 'deployment.json').read_text())
            run(sdk, '--repo=' + str(distribution / 'repo'), 'fsck')
            checkout = root / 'checkout'
            run(sdk, '--repo=' + str(distribution / 'repo'), 'checkout', '--user-mode', '--force-copy',
                metadata['commit'], str(checkout))
            payload = 'usr/lib/autoware-deployment'
            self.assertEqual(sha256(image_root / payload / 'start'), sha256(checkout / payload / 'start'))
            for prefix in ('opt/autoware', 'usr/share/autoware/assets/baseline'):
                self.assertEqual(content_inventory(image_root / prefix, links=True),
                                 content_inventory(checkout / prefix, links=True))
            tool = 'opt/autoware-deployer/deployer'
            self.assertEqual(sha256(image_root / tool), sha256(checkout / tool))
            # Use the shipped pinned interpreter/tool, outside the checkout and cache.
            selections = []
            for name, tree in [('oci', image_root), ('ostree', checkout)]:
                self.assertFalse((tree / payload / 'software.tar.gz').exists())
                self.assertFalse((tree / payload / 'resources.tar.gz').exists())
                self.assertFalse((tree / payload / 'profile.json').exists())
                self.assertTrue((tree / 'opt/autoware/software_probe').is_file())
                for prefix in ('opt/autoware', 'usr/share/autoware/assets/baseline'):
                    for path in (tree / prefix).rglob('*'):
                        if path.is_file() and not path.is_symlink():
                            path.chmod(0o555 if path.stat().st_mode & 0o111 else 0o444)
                state = root / (name + '-state')
                result = subprocess.run([str(tree / payload / 'start')], cwd='/', capture_output=True, text=True,
                                        timeout=40, env={
                                            'PATH': '/usr/bin:/bin', 'PYTHONDONTWRITEBYTECODE': '1',
                                            'AUTOWARE_STATE_DIR': str(state),
                                        })
                self.assertEqual(result.returncode, 0, result.stderr)
                observed = json.loads(result.stdout)
                self.assertEqual(observed['resources']['map'], 'map-alpha\n')
                self.assertEqual(observed['resources']['ml'], 'software-owned-model-fixture\n')
                self.assertIn(str(state), observed['prefixes'][0])
                self.assertTrue(Path(observed['executable']).is_relative_to(tree / 'opt/autoware'))
                self.assertFalse((state / 'software').exists())
                self.assertTrue((state / 'generated/engines/example.engine').is_file())
                self.assertTrue((state / 'generated/rosbag/example.record').is_file())
                self.assertFalse((state / 'vehicle.json').exists())
                selection = json.loads((state / 'selection.json').read_text())
                self.assertFalse((state / 'resources').exists())
                self.assertTrue((state / 'working').is_dir())
                selections.append((selection['software_sha256'], selection['resources_sha256']))
            self.assertEqual(selections[0], selections[1], 'Content identities must survive format/check-out differences')


if __name__ == '__main__':
    unittest.main()
