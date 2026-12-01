# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Example local deployer for indexed, writable deployment resources."""

import argparse
import contextlib
import difflib
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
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


def relative(value):
    path = PurePosixPath(value)
    if not value or path.is_absolute() or '..' in path.parts or ':' in value or str(path) != value:
        raise ValueError('Expected a normalized relative path: ' + value)
    return value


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


def asset_packages(root):
    files = inventory(root)
    marker = 'share/ament_index/resource_index/packages/'
    packages = sorted(name[len(marker):] for name in files if name.startswith(marker))
    if not packages or any(not name.endswith('_asset') or '/' in name for name in packages):
        raise ValueError('Resources require complete indexed _asset packages')
    for package in packages:
        if not (root / 'share' / package / 'package.xml').is_file():
            raise ValueError('Missing asset package.xml: ' + package)
    for name, metadata in files.items():
        if not (name in [marker + package for package in packages] or
                any(name.startswith('share/' + package + '/') for package in packages)):
            raise ValueError('Non-asset file in resource prefix: ' + name)
        if metadata['mode'] & 0o111:
            raise ValueError('Executable files do not belong in resource prefixes: ' + name)
    return packages


def pack(prefix, output):
    prefix = Path(prefix).resolve()
    if Path(output).resolve().is_relative_to(prefix):
        raise ValueError('Archive output must be outside its input prefix')
    asset_packages(prefix)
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
    if ':' in str(state):
        raise ValueError('State path cannot contain the ament prefix delimiter')
    with (state / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def profile_from(path):
    profile = json.loads(Path(path).read_text())
    if profile.get('schema') != 1:
        raise ValueError('Unsupported launch profile schema')
    for key in ('setup', 'entrypoint', 'launch'):
        relative(profile[key])
    if not all(isinstance(arg, str) for arg in profile['arguments']):
        raise ValueError('Launch arguments must be strings')
    for argument in profile.get('asset_arguments', []):
        relative(argument['path'])
        if argument['package'] not in profile['asset_packages']:
            raise ValueError('Argument uses an undeclared asset package')
    return profile


def install(state, software, resources, profile_path, vehicle):
    software, resources = Path(software).resolve(), Path(resources).resolve()
    if not software.is_dir() or not resources.is_dir():
        raise ValueError('Expected installed software and resource directories, not archives')
    if any(prefix.is_relative_to(state) or state.is_relative_to(prefix) for prefix in (software, resources)):
        raise ValueError('Installed input prefixes must be outside writable deployment state')
    profile = profile_from(profile_path)
    packages = asset_packages(resources)
    if packages != sorted(profile['asset_packages']):
        raise ValueError('Resource packages do not match the required profile')
    baseline = content_inventory(resources)
    selection = {'schema': 2, 'software_sha256': identity(content_inventory(software, links=True)),
                 'resources_sha256': identity(baseline), 'profile': profile, 'vehicle': vehicle}
    deployment = identity(selection)
    vehicle_file = state / 'vehicle.json'
    if vehicle_file.exists() and json.loads(vehicle_file.read_text()) != vehicle:
        raise ValueError('State belongs to another vehicle')
    if not vehicle_file.exists():
        vehicle_file.write_bytes(encoded(vehicle))
    software_prefix = software / (profile['entrypoint'] + '.runfiles/_main')
    for path in (software / profile['setup'], software / profile['entrypoint'],
                 software_prefix / profile['launch']):
        if not path.is_file():
            raise ValueError('Missing software entrypoint/setup/launch: ' + str(path))
    resource_states = state / 'resources'
    resource_states.mkdir(exist_ok=True)
    resource_state = resource_states / selection['resources_sha256']
    if not resource_state.exists():
        with tempfile.TemporaryDirectory(dir=resource_states, prefix='.staging-') as temporary:
            staged = Path(temporary) / 'resources'
            staged.mkdir()
            shutil.copytree(resources, staged / 'baseline')
            for path in (staged / 'baseline').rglob('*'):
                path.chmod(0o755 if path.is_dir() else 0o644)
            if inventory(staged / 'baseline') != baseline:
                raise ValueError('Resource baseline changed during installation')
            shutil.copytree(staged / 'baseline', staged / 'working')
            os.rename(staged, resource_state)
    if baseline != inventory(resource_state / 'baseline'):
        raise ValueError('Deployed baseline was modified')
    if asset_packages(resource_state / 'baseline') != sorted(profile['asset_packages']):
        raise ValueError('Resource packages do not match the required profile')
    deployments = state / 'deployments'
    deployments.mkdir(exist_ok=True)
    destination = deployments / deployment
    if not destination.exists():
        with tempfile.TemporaryDirectory(dir=deployments, prefix='.staging-') as temporary:
            staged = Path(temporary) / 'deployment'
            staged.mkdir()
            for name in ('baseline', 'working'):
                (staged / name).symlink_to('../../resources/' + selection['resources_sha256'] + '/' + name)
            os.rename(staged, destination)
    # Location is a runtime binding, not part of the portable content identity.
    selection.update(software_path=str(software), baseline=baseline)
    temporary = destination / 'deployment.json.next'
    temporary.write_bytes(encoded(selection))
    os.replace(temporary, destination / 'deployment.json')
    return deployment


def selected(state, deployment=None):
    if deployment is not None:
        if len(deployment) != 64 or any(c not in '0123456789abcdef' for c in deployment):
            raise ValueError('Expected deployment SHA256')
        root = state / 'deployments' / deployment
    else:
        root = (state / 'active').resolve(strict=True)
        if root.parent != state / 'deployments':
            raise ValueError('Active selection escapes deployment state')
    manifest = json.loads((root / 'deployment.json').read_text())
    if manifest.get('schema') != 2:
        raise ValueError('Unsupported deployment state schema; archive-based state is not migrated automatically')
    resource_state = state / 'resources' / manifest['resources_sha256']
    for name in ('baseline', 'working'):
        if (root / name).resolve() != resource_state / name:
            raise ValueError('Resource selection escapes its baseline state')
    if manifest['baseline'] != inventory(root / 'baseline'):
        raise ValueError('Deployed baseline was modified')
    return root, manifest


def changes(state, deployment=None):
    root, manifest = selected(state, deployment)
    current = inventory(root / 'working')
    baseline = manifest['baseline']
    difference = {}
    for path in sorted(baseline.keys() | current.keys()):
        if baseline.get(path) == current.get(path):
            continue
        record = {'deployed': baseline.get(path), 'current': current.get(path)}
        if path in baseline and path in current:
            before, after = ((root / directory / path).read_bytes() for directory in ('baseline', 'working'))
            if len(before) + len(after) <= 1024 * 1024:
                try:
                    record['patch'] = ''.join(difflib.unified_diff(
                        before.decode().splitlines(keepends=True), after.decode().splitlines(keepends=True),
                        fromfile='deployed/' + path, tofile='working/' + path))
                except UnicodeDecodeError:
                    pass
        difference[path] = record
    return {'deployment': root.name, 'software_sha256': manifest['software_sha256'],
            'resources_sha256': manifest['resources_sha256'], 'vehicle': manifest['vehicle'],
            'working_sha256': identity(current), 'changes': difference}


def validate_working(root, manifest):
    if asset_packages(root / 'working') != sorted(manifest['profile']['asset_packages']):
        raise ValueError('Working resource package selection changed')


def activate(state, deployment, preserve_dirty=False):
    root, manifest = selected(state, deployment)
    validate_working(root, manifest)
    active = state / 'active'
    if active.is_symlink():
        if active.resolve() == root:
            return
        if changes(state)['changes'] and not preserve_dirty:
            raise ValueError('Active resources are modified; checkpoint them and use --preserve-dirty to switch')
    temporary = state / 'active.next'
    temporary.unlink(missing_ok=True)
    temporary.symlink_to('deployments/' + deployment)
    os.replace(temporary, active)
    descriptor = os.open(state, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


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
    validate_working(root, manifest)
    profile = manifest['profile']
    software = Path(manifest['software_path'])
    if identity(content_inventory(software, links=True)) != manifest['software_sha256']:
        raise ValueError('Software content changed after installation')
    prefix = software / (profile['entrypoint'] + '.runfiles/_main')
    working = root / 'working'
    arguments = list(profile['arguments'])
    for argument in profile.get('asset_arguments', []):
        path = working / 'share' / argument['package'] / argument['path']
        if not path.is_file():
            raise ValueError('Missing selected asset argument file: ' + str(path))
        arguments.append(argument['argument'] + ':=' + str(path))
    script = ('source "$1"; export PYTHONDONTWRITEBYTECODE=1; '
              'export SOFTWARE_PREFIX="$2"; export AMENT_PREFIX_PATH="$3:$2"; '
              'export LD_LIBRARY_PATH="$2/lib"; export RUNFILES_DIR="$4"; shift 4; exec "$@"')
    os.execv('/bin/bash', ['/bin/bash', '-eu', '-c', script, 'deployment',
                         str(software / profile['setup']), str(prefix), str(working),
                         str(software / (profile['entrypoint'] + '.runfiles')),
                         str(software / profile['entrypoint']), str(prefix / profile['launch']),
                         *arguments, *extra])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    package = commands.add_parser('pack', help='Package an external indexed _asset prefix')
    package.add_argument('--prefix', type=Path, required=True)
    package.add_argument('--output', type=Path, required=True)
    for name in ('install', 'start', 'activate', 'status', 'checkpoint', 'run'):
        command = commands.add_parser(name)
        command.add_argument('--state', type=Path, required=True)
        if name in ('install', 'start'):
            command.add_argument('--software', type=Path, required=True)
            command.add_argument('--resources', type=Path, required=True)
            command.add_argument('--profile', type=Path, required=True)
            command.add_argument('--vehicle', required=True)
        if name == 'activate':
            command.add_argument('--deployment', required=True)
            command.add_argument('--preserve-dirty', action='store_true')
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
            if args.command in ('install', 'start'):
                deployment = install(state, args.software, args.resources, args.profile, args.vehicle)
                if args.command == 'install':
                    print(deployment)
                else:
                    if (state / 'active').is_symlink() and (state / 'active').resolve().name != deployment:
                        raise ValueError('Image selection changed; install and activate it explicitly')
                    activate(state, deployment)
            elif args.command == 'activate':
                activate(state, args.deployment, args.preserve_dirty)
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
