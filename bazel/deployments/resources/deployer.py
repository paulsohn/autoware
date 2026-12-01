# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Example local deployer for a software product and unified injected resources."""

import argparse
import contextlib
import difflib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import tarfile
import tempfile


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


def sha256(path):
    with Path(path).open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def identity(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def content_inventory(root, links=False):
    """Ignore read-only mount permission differences, retaining executable roles."""
    files = inventory(root, links=links)
    for metadata in files.values():
        if 'mode' in metadata:
            metadata['mode'] = 0o755 if metadata['mode'] & 0o111 else 0o644
    return files


def inventory(root, links=False):
    result = {}
    for path in sorted(root.rglob('*')):
        name = path.relative_to(root).as_posix()
        if path.is_symlink():
            if not links or not path.resolve().is_relative_to(root.resolve()) or not path.exists():
                raise ValueError('Invalid resource/link: ' + name)
            result[name] = {'link': os.readlink(path)}
        elif path.is_file():
            result[name] = {'sha256': sha256(path), 'mode': path.stat().st_mode & 0o777}
        elif not path.is_dir():
            raise ValueError('Unsupported file type: ' + name)
    return result


def resource_inventory(root):
    files = inventory(root)
    for name, metadata in files.items():
        if metadata['mode'] & 0o111:
            raise ValueError('Executable files do not belong in resource prefixes: ' + name)
    return files


def pack(prefix, output):
    prefix = Path(prefix).resolve()
    if Path(output).resolve().is_relative_to(prefix):
        raise ValueError('Archive output must be outside its input prefix')
    resource_inventory(prefix)
    with tarfile.open(output, 'w') as archive:
        for name in inventory(prefix):
            info = archive.gettarinfo(str(prefix / name), arcname=name)
            info.uid = info.gid = info.mtime = 0
            info.uname = info.gname = ''
            with (prefix / name).open('rb') as source:
                archive.addfile(info, source)


def unpack(archive, destination):
    destination.mkdir()
    with tarfile.open(archive) as source:
        for member in source.getmembers():
            if member.mode & 0o7000:
                raise ValueError('Special permissions in archive: ' + member.name)
        source.extractall(destination, filter='data')


@contextlib.contextmanager
def locked(state):
    state.mkdir(parents=True, exist_ok=True)
    with (state / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def prepare(state, software, resources):
    software, resources = Path(software).resolve(), Path(resources).resolve()
    if not software.is_dir() or not resources.is_dir():
        raise ValueError('Expected installed software and resource directories, not archives')
    if any(prefix.is_relative_to(state) or state.is_relative_to(prefix) for prefix in (software, resources)):
        raise ValueError('Installed input prefixes must be outside writable deployment state')
    resource_inventory(resources)
    baseline = content_inventory(resources)
    selection = {'schema': 3, 'software_sha256': identity(content_inventory(software, links=True)),
                 'resources_sha256': identity(baseline)}
    selection_id = identity(selection)
    if not (software / 'run').is_file() or not os.access(software / 'run', os.X_OK):
        raise ValueError('Software product requires an executable run entrypoint')
    if any((state / name).exists() or (state / name).is_symlink()
           for name in ('deployments', 'resources', 'active', 'vehicle.json', 'software')):
        raise ValueError('Previous prototype state requires explicit migration; use fresh state')
    working = state / 'working'
    if working.is_symlink():
        raise ValueError('Working set must be a real directory')
    metadata = state / 'selection.json'
    if metadata.exists():
        previous = json.loads(metadata.read_text())
        if previous.get('schema') != 3:
            raise ValueError('Unsupported deployment state schema')
        if previous['resources_sha256'] != selection['resources_sha256']:
            raise ValueError('Resource baseline is fixed for existing state; resource redeployment is not implemented')
        if not working.is_dir():
            raise ValueError('Initialized working set is missing; explicit recovery is required')
    elif working.exists():
        raise ValueError('Working set exists without baseline metadata; explicit recovery is required')
    if not working.exists():
        with tempfile.TemporaryDirectory(dir=state, prefix='.staging-') as temporary:
            staged = Path(temporary) / 'working'
            shutil.copytree(resources, staged)
            staged.chmod(0o755)
            for path in staged.rglob('*'):
                path.chmod(0o755 if path.is_dir() else 0o644)
            if inventory(staged) != baseline:
                raise ValueError('Resource baseline changed during preparation')
            os.rename(staged, working)
    if working.is_symlink() or not working.is_dir():
        raise ValueError('Working set must be a real directory')
    resource_inventory(working)
    # Location is a runtime binding, not part of the portable content identity.
    selection.update(id=selection_id, software_path=str(software), baseline_path=str(resources), baseline=baseline)
    temporary = state / 'selection.json.next'
    temporary.write_bytes(encoded(selection))
    os.replace(temporary, metadata)
    descriptor = os.open(state, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return selection_id


def selected(state):
    manifest = json.loads((state / 'selection.json').read_text())
    if manifest.get('schema') != 3:
        raise ValueError('Unsupported deployment state schema; previous prototype state is not migrated automatically')
    if (state / 'working').is_symlink() or not (state / 'working').is_dir():
        raise ValueError('Working set must be a real directory')
    baseline = Path(manifest['baseline_path'])
    if not baseline.is_dir() or manifest['baseline'] != content_inventory(baseline):
        raise ValueError('Deployed baseline was modified')
    return state, manifest


def changes(state):
    root, manifest = selected(state)
    current = resource_inventory(root / 'working')
    baseline = manifest['baseline']
    difference = {}
    for path in sorted(baseline.keys() | current.keys()):
        if baseline.get(path) == current.get(path):
            continue
        record = {'deployed': baseline.get(path), 'current': current.get(path)}
        if path in baseline and path in current:
            before = (Path(manifest['baseline_path']) / path).read_bytes()
            after = (root / 'working' / path).read_bytes()
            if len(before) + len(after) <= 1024 * 1024:
                try:
                    record['patch'] = ''.join(difflib.unified_diff(
                        before.decode().splitlines(keepends=True), after.decode().splitlines(keepends=True),
                        fromfile='deployed/' + path, tofile='working/' + path))
                except UnicodeDecodeError:
                    pass
        difference[path] = record
    return {'selection': manifest['id'], 'software_sha256': manifest['software_sha256'],
            'resources_sha256': manifest['resources_sha256'],
            'working_sha256': identity(current), 'changes': difference}


def checkpoint(state, output):
    root, _ = selected(state)
    report = changes(state)
    with tempfile.TemporaryDirectory(dir=state, prefix='.checkpoint-') as temporary:
        snapshot = Path(temporary) / 'working'
        shutil.copytree(root / 'working', snapshot)
        if identity(inventory(snapshot)) != report['working_sha256']:
            raise ValueError('Resources changed during checkpoint; stop resource writers and retry')
        report_path = Path(temporary) / 'changes.json'
        report_path.write_bytes(encoded(report))
        with tarfile.open(output, 'w') as archive:
            archive.add(snapshot, arcname='working')
            archive.add(report_path, arcname='changes.json')
    return report


def execute(state, extra):
    root, manifest = selected(state)
    resource_inventory(root / 'working')
    software = Path(manifest['software_path'])
    if identity(content_inventory(software, links=True)) != manifest['software_sha256']:
        raise ValueError('Software content changed after preparation')
    generated = state / 'generated'
    generated.mkdir(exist_ok=True)
    environment = dict(os.environ, AUTOWARE_RESOURCE_PREFIX=str(root / 'working'),
                       AUTOWARE_GENERATED_DIR=str(generated))
    os.execve(software / 'run', [str(software / 'run'), *extra], environment)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    package = commands.add_parser('pack', help='Package a unified resource directory for transport')
    package.add_argument('--prefix', type=Path, required=True)
    package.add_argument('--output', type=Path, required=True)
    for name in ('prepare', 'start', 'status', 'checkpoint', 'run'):
        command = commands.add_parser(name)
        command.add_argument('--state', type=Path, required=True)
        if name in ('prepare', 'start'):
            command.add_argument('--software', type=Path, required=True)
            command.add_argument('--resources', type=Path, required=True)
        if name == 'checkpoint':
            command.add_argument('--output', type=Path, required=True)
        if name in ('start', 'run'):
            command.add_argument('arguments', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        if args.command == 'pack':
            pack(args.prefix, args.output)
            return
        state = args.state.resolve()
        with locked(state):
            if args.command in ('prepare', 'start'):
                selection = prepare(state, args.software, args.resources)
                if args.command == 'prepare':
                    print(selection)
            elif args.command == 'status':
                print(encoded(changes(state)).decode(), end='')
            elif args.command == 'checkpoint':
                print(encoded(checkpoint(state, args.output)).decode(), end='')
        if args.command in ('start', 'run'):
            extra = args.arguments[1:] if args.arguments[:1] == ['--'] else args.arguments
            execute(state, extra)
    except (ValueError, KeyError, OSError, tarfile.TarError) as error:
        parser.exit(2, str(error) + '\n')


if __name__ == '__main__':
    main()
