# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run the unchanged mount characterization on real mounts in a private namespace."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_prefix
from python.runfiles import runfiles


def devices():
    result = []
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        if '\\' in line:
            continue
        fields = line.split()
        marker = fields.index('-')
        source = fields[marker + 2]
        if source.startswith('/dev/') and Path(source).exists() and Path(fields[4]).is_dir():
            result.append((fields[4], source, fields[3]))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inside', action='store_true')
    parser.add_argument('binary')
    parser.add_argument('probe')
    args, test_args = parser.parse_known_args()
    lookup = runfiles.Create()
    binary = Path(lookup.Rlocation(args.binary, source_repo="")).resolve()
    sdk = Path(lookup.Rlocation(args.probe, source_repo="")).parent.parent
    if not args.inside:
        command = [str(sdk / 'bin/unshare'), '--user', '--map-root-user', '--mount', '--fork',
                   sys.executable, str(Path(__file__).resolve()), '--inside', args.binary, args.probe, *test_args]
        return subprocess.call(command)
    mounts = devices()
    plain = next((p for p, source, root in mounts if p != '/' and root == '/' and
                  source.startswith(('/dev/nvme', '/dev/sd', '/dev/mmcblk'))), None)
    mapped = next((p for p, source, root in mounts if source.startswith(('/dev/mapper/', '/dev/dm-'))), None)
    if plain is None or mapped is None:
        raise RuntimeError('Full HDD gate requires an existing ATA/NVMe/eMMC partition and a device-mapper-backed mount')
    root = Path(os.environ['TEST_TMPDIR']) / 'mount_view'
    root.mkdir(exist_ok=True)
    mount = str(sdk / 'bin/mount')
    subprocess.run([mount, '--make-rprivate', '/'], check=True)

    def bind(source, destination, recursive=False):
        target = root / destination
        target.mkdir(parents=True, exist_ok=True)
        subprocess.run([mount, '--rbind' if recursive else '--bind', source, str(target)], check=True)
        # Preserve locked proc/sys submounts, then make every cloned mount read-only.
        targets = [target]
        if recursive:
            prefix = str(target.resolve()) + '/'
            targets += [Path(line.split()[4]) for line in Path('/proc/self/mountinfo').read_text().splitlines()
                        if line.split()[4].startswith(prefix)]
        for item in sorted(set(targets), key=lambda p: len(p.parts), reverse=True):
            subprocess.run([mount, '-o', 'remount,bind,ro', str(item)], check=True)

    for directory in ['lib', 'lib64', 'proc', 'sys', 'dev']:
        bind('/' + directory, directory, recursive=directory in ['proc', 'sys', 'dev'])
    bind(plain, 'fixtures/plain/mount', recursive=True)

    def leaf_directory(partition):
        mountpoints = [line.split()[4] for line in Path('/proc/self/mountinfo').read_text().splitlines()]
        device = Path(partition).stat().st_dev
        for child in Path(partition).iterdir():
            if child.is_symlink() or not child.is_dir() or child.stat().st_dev != device:
                continue
            if not any(point == str(child) or point.startswith(str(child) + '/') for point in mountpoints):
                return str(child)
        raise RuntimeError('Partition needs an ordinary directory without nested mounts: ' + partition)

    # Keep real device identities and a non-root filesystem path for the bind case.
    bind(leaf_directory(plain), 'fixtures/subdirectory/mount')
    bind(leaf_directory(mapped), 'fixtures/mapper/mount')
    prefix = Path(get_package_prefix('autoware_system_monitor'))
    staged = root / 'app/prefix'
    for directory in ['lib', 'share/ament_index', 'share/autoware_system_monitor']:
        source = prefix / directory
        if source.exists():
            shutil.copytree(source, staged / directory, symlinks=False, dirs_exist_ok=True)
    shutil.copy2(binary, root / 'app/test')
    (root / 'bin').mkdir(exist_ok=True)
    shutil.copy2(sdk / 'payload/bin/dash', root / 'bin/sh')
    (root / 'tmp').mkdir(exist_ok=True)
    (root / 'tmp').chmod(0o1777)
    (root / 'etc').mkdir(exist_ok=True)
    if not (root / 'etc/mtab').is_symlink():
        (root / 'etc/mtab').symlink_to('/proc/self/mounts')
    env = os.environ.copy()
    env['AMENT_PREFIX_PATH'] = '/app/prefix'
    env['LD_LIBRARY_PATH'] = '/app/prefix/lib'
    env['PATH'] = '/app/prefix/lib/autoware_system_monitor/linux_tools/bin:/bin'
    for key in ['RUNFILES_DIR', 'RUNFILES_MANIFEST_FILE', 'TEST_SRCDIR']:
        env.pop(key, None)
    status = subprocess.call([str(sdk / 'bin/chroot'), str(root), '/app/test', *test_args,
                              '--gtest_output=xml:/tmp/hdd_gate.xml'], env=env)
    report = root / 'tmp/hdd_gate.xml'
    if not report.exists():
        raise RuntimeError('Original HDD gate produced no test report')
    if os.environ.get('XML_OUTPUT_FILE'):
        shutil.copy2(report, os.environ['XML_OUTPUT_FILE'])
    if any(case.find('skipped') is not None for case in ET.parse(report).iter('testcase')):
        raise RuntimeError('Required HDD characterization cases were skipped; inspect namespace prerequisites')
    return status


if __name__ == '__main__':
    raise SystemExit(main())
