# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise the complete replay from native, OCI and OSTree distributions."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
import uuid

MODE = sys.argv.pop(1)
SOFTWARE, CHECKS = [Path(arg).resolve() for arg in sys.argv[1:3]]
EXTRA = [Path(arg).resolve() for arg in sys.argv[3:]]
del sys.argv[1:]


def docker(*args, check=True):
    return subprocess.run(['docker', *map(str, args)], check=check, capture_output=True, text=True)


class Distribution(unittest.TestCase):
    def extract(self, archive, destination):
        destination.mkdir()
        with tarfile.open(archive) as source:
            source.extractall(destination, filter='data')
        for path in destination.rglob('*'):
            if path.is_symlink():
                self.assertTrue(path.resolve().is_relative_to(destination), str(path))
                self.assertTrue(path.exists(), str(path))

    def test_relocated_replay(self):
        with tempfile.TemporaryDirectory(prefix='universe distribution ') as temporary:
            root = Path(temporary)
            checks = root / 'checks'
            self.extract(CHECKS, checks)
            results = Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR'])
            if MODE == 'native':
                self.extract(SOFTWARE, root / 'software')
                self.replay(root, checks, root / 'software', results)
            elif MODE == 'oci':
                self.image(root, checks, results)
            elif MODE == 'ostree':
                self.ostree(root, checks, results)
            else:
                self.fail('Unknown distribution: ' + MODE)

    def replay(self, root, checks, software, results, image=None):
        home, work = root / 'home', root / 'work'
        for path in [home, work, results]:
            path.mkdir(parents=True, exist_ok=True)
        if image is None:
            result = subprocess.run([
                str(checks / 'universe_distribution/verify'), str(software / 'run_modular'),
            ], cwd=work, env={'HOME': str(home), 'LOGNAME': 'runtime', 'PATH': '/usr/bin:/bin',
                             'TEST_UNDECLARED_OUTPUTS_DIR': str(results)},
                capture_output=True, text=True, timeout=300)
        else:
            name = 'autoware-modular-replay-' + uuid.uuid4().hex[:12]
            try:
                result = subprocess.run([
                    'docker', 'run', '--rm', '--name', name, '--pull=never', '--network=none', '--read-only',
                    '--cap-drop=ALL', '--security-opt=no-new-privileges',
                    '--device=nvidia.com/gpu=all',
                    '--tmpfs', '/tmp:rw,exec,nosuid,nodev',
                    '--mount', f'type=bind,src={checks},dst=/checks,readonly',
                    '--mount', f'type=bind,src={results},dst=/results',
                    '--entrypoint', '/bin/sh', image, '-ec',
                    'test ! -d /opt/ros; test ! -d /workspace; '
                    'if command -v bazel || command -v python3; then exit 1; fi; '
                    'mkdir /tmp/home; exec env -i HOME=/tmp/home LOGNAME=runtime PATH=/usr/bin:/bin '
                    'TEST_UNDECLARED_OUTPUTS_DIR=/results '
                    '/checks/universe_distribution/verify /opt/autoware/run_modular',
                ], capture_output=True, text=True, timeout=300)
            finally:
                docker('rm', '--force', name, check=False)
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
        print(MODE + ': complete replay, 68 clean product processes', flush=True)

    def image(self, root, checks, results):
        with tarfile.open(SOFTWARE) as archive:
            entries = json.load(archive.extractfile('manifest.json'))
        self.assertEqual(len(entries), 1)
        image, = entries[0]['RepoTags']
        docker('load', '--input', SOFTWARE)
        config, = json.loads(docker('image', 'inspect', image).stdout)
        self.assertEqual(config['Config']['Entrypoint'], ['/opt/autoware/run_modular'])
        self.assertFalse(config['Config'].get('Cmd'))
        self.assertEqual(config['Config']['User'], '1000:1000')
        self.assertEqual(config['Config']['WorkingDir'], '/')
        self.assertEqual(config['Config']['StopSignal'], 'SIGINT')
        self.assertEqual((config['Os'], config['Architecture']), ('linux', 'amd64'))
        self.assertEqual(len(config['RootFS']['Layers']), 2)
        self.replay(root, checks, None, results, image=image)
        name = 'autoware-modular-test-' + uuid.uuid4().hex[:12]
        try:
            docker('run', '--detach', '--name', name, '--pull=never', '--network=none', '--read-only',
                   '--cap-drop=ALL', '--security-opt=no-new-privileges',
                   '--device=nvidia.com/gpu=all',
                   '--tmpfs', '/tmp:rw,exec,nosuid,nodev', image, 'gnss_enabled:=false')
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                text = docker('logs', name)
                text = text.stdout + text.stderr
                state, = json.loads(docker('inspect', name).stdout)
                self.assertTrue(state['State']['Running'], text)
                started = set(re.findall(r'\[([^\[\]]+)\]: process started with pid', text))
                if len(started) == 68 and text.count('Loaded node ') == 73:
                    break
                time.sleep(0.2)
            else:
                self.fail('Normal entrypoint did not finish component startup: ' + text)
            docker('stop', '--time', '30', name)
            state, = json.loads(docker('inspect', name).stdout)
            text = docker('logs', name)
            text = text.stdout + text.stderr
            (results / 'entrypoint.log').write_text(text)
            self.assertEqual(state['State']['ExitCode'], 0, text)
            self.assertFalse(state['State']['OOMKilled'])
            self.assertNotIn('process has died', text)
            self.assertEqual(started, set(re.findall(r'\[([^\[\]]+)\]: process has finished cleanly', text)))
        finally:
            docker('rm', '--force', name, check=False)

    def ostree(self, root, checks, results):
        from third_party.ostree.tool import extract_sdk, run

        sdk_archive, native = EXTRA
        sdk = extract_sdk(sdk_archive, root / 'sdk')
        distribution = root / 'repository'
        self.extract(SOFTWARE, distribution)
        metadata = json.loads((distribution / 'releases.json').read_text())
        self.assertEqual(metadata['scope'], 'application-only')
        self.assertNotEqual(metadata['revisions']['a'], metadata['revisions']['b'])
        for key, path in [('bundle_sha256', native), ('sdk_sha256', sdk_archive)]:
            with path.open('rb') as stream:
                self.assertEqual(metadata[key], hashlib.file_digest(stream, 'sha256').hexdigest())
        source, local = distribution / 'repo', root / 'local'
        run(sdk, '--repo=' + str(source), 'fsck', timeout=180)
        damaged = next((source / 'objects').rglob('*.filez'))
        original = damaged.read_bytes()
        damaged.chmod(0o644)
        damaged.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
        with self.assertRaises(subprocess.CalledProcessError):
            run(sdk, '--repo=' + str(source), 'fsck', timeout=180)
        damaged.write_bytes(original)
        run(sdk, '--repo=' + str(source), 'fsck', timeout=180)
        run(sdk, '--repo=' + str(local), 'init', '--mode=archive')
        run(sdk, '--repo=' + str(local), 'pull-local', '--untrusted', str(source),
            'modular-replay/a', 'modular-replay/b', timeout=180)
        deployments = root / 'deployments'
        deployments.mkdir()
        active = root / 'active'
        for label, release in [('a', 'a'), ('b', 'b'), ('rollback-a', 'a')]:
            revision = metadata['revisions'][release]
            self.assertEqual(run(sdk, '--repo=' + str(local), 'rev-parse',
                                 'modular-replay/' + release).stdout.strip(), revision)
            destination = deployments / revision
            if not destination.exists():
                run(sdk, '--repo=' + str(local), 'checkout', '--user-mode', '--force-copy',
                    revision, destination, timeout=180)
                expected = set()
                with tarfile.open(native) as archive:
                    for member in archive:
                        path = destination / member.name
                        if member.isdir():
                            self.assertTrue(path.is_dir())
                            continue
                        expected.add(member.name)
                        if member.issym():
                            self.assertEqual(os.readlink(path), member.linkname)
                        else:
                            with archive.extractfile(member) as before, path.open('rb') as after:
                                self.assertEqual(hashlib.file_digest(before, 'sha256').digest(),
                                                 hashlib.file_digest(after, 'sha256').digest(), member.name)
                            self.assertEqual(bool(path.stat().st_mode & 0o111), bool(member.mode & 0o111))
                actual = {str(path.relative_to(destination)) for path in destination.rglob('*')
                          if not path.is_dir() or path.is_symlink()}
                self.assertEqual(actual, expected | {'release.json'})
            self.assertEqual(json.loads((destination / 'release.json').read_text())['release'], release)
            self.assertIn(metadata['bundle_sha256'], run(sdk, '--repo=' + str(local), 'show',
                          '--print-metadata-key=autoware.bundle-sha256', revision).stdout)
            pending = root / 'next'
            pending.symlink_to(Path('deployments') / revision)
            os.replace(pending, active)
            self.assertEqual(active.resolve(), destination)
            self.replay(root / label, checks, active, results / label)


if __name__ == '__main__':
    unittest.main()
