# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run a Bazel test and its subprocesses in a disposable AArch64 VM."""

import argparse
import errno
import json
import os
from pathlib import Path
import re
import selectors
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid


def resolve(value):
    if Path(value).is_absolute():
        return Path(value)
    from python.runfiles import runfiles
    return Path(runfiles.Create().Rlocation(value))


def manifest_entries(path):
    def unescape(value):
        return re.sub(r'\\([snb])', lambda match: {'s': ' ', 'n': '\n', 'b': '\\'}[match[1]], value)

    for line in path.read_text().splitlines():
        escaped = line.startswith(' ')
        key, _, value = line[1 if escaped else 0:].partition(' ')
        yield (unescape(key), unescape(value)) if escaped else (key, value)


def stage_inputs(mirror, environment, command, cwd):
    """Mirror only declared inputs, retaining their absolute and runfiles paths."""
    runfiles = Path(environment['TEST_SRCDIR']).absolute()
    manifest = Path(environment.get('RUNFILES_MANIFEST_FILE') or runfiles / 'MANIFEST')
    staged = set()

    def destination(path):
        path = Path(path).absolute()
        if path.parts[1] in {'bin', 'usr', 'sbin', 'lib', 'lib64', 'dev', 'proc', 'sys', 'etc'}:
            raise ValueError(f'Host OS input cannot replace VM userspace: {path}')
        return mirror / str(path).lstrip('/')

    def alias(source, target):
        if source == target or source.exists() or source.is_symlink():
            return
        source.parent.mkdir(parents=True, exist_ok=True)
        source.symlink_to(os.path.relpath(target, source.parent))

    def install(source, logical):
        source = Path(source).absolute()
        physical = source.resolve(strict=True)
        store = destination(physical)
        if physical not in staged:
            staged.add(physical)
            store.parent.mkdir(parents=True, exist_ok=True)
            if physical.is_dir():
                store.mkdir(exist_ok=True)
                for child in physical.iterdir():
                    install(child, physical / child.name)
            else:
                try:
                    os.link(physical, store)
                except OSError as error:
                    if error.errno not in {errno.EXDEV, errno.EPERM}:
                        raise
                    shutil.copy2(physical, store)
        alias(destination(source), store)
        alias(destination(logical), store)

    for key, value in manifest_entries(manifest):
        if Path(key).is_absolute() or '..' in Path(key).parts:
            raise ValueError(f'Invalid runfiles path: {key}')
        if value:
            source = Path(value) if Path(value).is_absolute() else runfiles / key
            install(source, runfiles / key)
        else:
            empty = destination(runfiles / key)
            empty.parent.mkdir(parents=True, exist_ok=True)
            empty.touch(exist_ok=True)
    executable = Path(command[0]).absolute()
    install(executable, executable)
    destination(cwd).mkdir(parents=True, exist_ok=True)


def writable_paths(environment):
    paths = [Path(environment['TEST_TMPDIR']).absolute()]
    for name in ['TEST_UNDECLARED_OUTPUTS_DIR', 'TEST_UNDECLARED_OUTPUTS_ANNOTATIONS_DIR']:
        if environment.get(name):
            paths.append(Path(environment[name]).absolute())
    for name in ['XML_OUTPUT_FILE', 'TEST_WARNINGS_OUTPUT_FILE', 'TEST_PREMATURE_EXIT_FILE',
                 'TEST_INFRASTRUCTURE_FAILURE_FILE', 'TEST_SHARD_STATUS_FILE']:
        if environment.get(name):
            paths.append(Path(environment[name]).absolute().parent)
    result = []
    for path in sorted(set(paths), key=lambda item: len(item.parts)):
        if not any(path.is_relative_to(parent) for parent in result):
            path.mkdir(parents=True, exist_ok=True)
            result.append(path)
    return result


_PROCESS_SNAPSHOT = '''import os
from pathlib import Path
print(" ".join(p.name for p in Path("/proc").iterdir()
               if p.name.isdigit() and int(p.name) != os.getpid() and (p / "exe").exists()))
'''

_PROCESS_AUDIT = '''import os, sys
from pathlib import Path
baseline = set(Path("/tmp/vm-process-baseline").read_text().split())
leaks = [p for p in Path("/proc").iterdir() if p.name.isdigit()
         and int(p.name) != os.getpid() and p.name not in baseline and (p / "exe").exists()]
for p in leaks:
    print("Leaked guest process:", p.name, (p / "cmdline").read_bytes().replace(b"\\0", b" "))
sys.exit(bool(leaks))
'''


def run(config, environment_file, command):
    environment = dict(item.decode(errors='surrogateescape').split('=', 1)
                       for item in environment_file.read_bytes().split(b'\0') if item)
    cwd = Path.cwd()
    tools = {key: resolve(value) for key, value in config.items() if key != 'guest_launcher'}
    if config.get('guest_launcher'):
        command = [str(resolve(config['guest_launcher']).resolve(strict=True)), *command]
    output = Path(environment.get('TEST_UNDECLARED_OUTPUTS_DIR') or environment['TEST_TMPDIR'])
    output.mkdir(parents=True, exist_ok=True)
    token = 'VM_' + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix='autoware-arm-vm-') as temporary:
        temporary = Path(temporary)
        mirror = temporary / 'inputs'
        mirror.mkdir()
        stage_inputs(mirror, environment, command, cwd)
        writable = writable_paths(environment)
        for path in writable:
            (mirror / str(path).lstrip('/')).mkdir(parents=True, exist_ok=True)
        control = temporary / 'control'
        control.mkdir()
        shutil.copyfile(environment_file, control / 'environment')
        overlay = temporary / 'root.qcow2'
        subprocess.run([str(tools['qemu_img']), 'create', '-q', '-f', 'qcow2', '-F', 'qcow2',
                        '-b', str(tools['disk']), str(overlay)], check=True)

        mount_commands = []
        for directory in mirror.iterdir():
            # Keep the guest's /tmp available outside the declared input prefixes.
            children = list(directory.iterdir()) if directory.name == 'tmp' else [directory]
            for child in children:
                target = '/' + str(child.relative_to(mirror))
                mount_commands.extend([f'mkdir -p {shlex.quote(target)}',
                                       f'mount --bind {shlex.quote("/mnt/inputs" + target)} {shlex.quote(target)}'])
        for number, path in enumerate(writable):
            mount_commands.append(f'mount -t 9p -o trans=virtio,version=9p2000.L state{number} {shlex.quote(str(path))}')
        child = ('while IFS= read -r -d "" variable; do export "$variable"; done '
                 '< /mnt/control/environment\ncd ' + shlex.quote(str(cwd)) + '\nexec ' + shlex.join(command))
        script = '\n'.join([
            '#!/bin/bash', 'set -euo pipefail',
            "trap 'code=$?; printf \"\\n" + token + " EXIT %s\\n\" \"$code\"' EXIT",
            'mkdir -p /mnt/inputs',
            'mount -t 9p -o trans=virtio,version=9p2000.L,cache=loose,ro inputs /mnt/inputs',
            *mount_commands,
            'mountpoint -q /proc || mount -t proc proc /proc',
            'mkdir -p /dev/shm', 'mount -t tmpfs tmpfs /dev/shm', 'ip link set lo up',
            '/usr/bin/python3 -c ' + shlex.quote(_PROCESS_SNAPSHOT) + ' > /tmp/vm-process-baseline',
            'set +e',
            f'setpriv --reuid={os.getuid()} --regid={os.getgid()} --clear-groups /bin/bash -c {shlex.quote(child)} </dev/null',
            'status=$?', '/usr/bin/python3 -c ' + shlex.quote(_PROCESS_AUDIT), 'leaks=$?',
            'if [[ "$status" = 0 && "$leaks" != 0 ]]; then status=1; fi', 'exit "$status"',
        ]) + '\n'
        (control / 'run.sh').write_text(script)
        arguments = [str(tools['qemu']), '-L', str(tools['qemu_data']), '-machine', 'virt-11.0',
                     '-accel', 'tcg,thread=multi', '-cpu', 'cortex-a76', '-smp', '2', '-m', '2048',
                     '-kernel', str(tools['kernel']), '-initrd', str(tools['initrd']), '-append',
                     'root=LABEL=cloudimg-rootfs rw console=ttyAMA0 init=/bin/bash quiet panic=-1',
                     '-drive', f'file={overlay},format=qcow2,if=virtio', '-nic', 'none', '-display', 'none',
                     '-monitor', 'none', '-serial', 'stdio', '-no-reboot']
        for tag, path, readonly in [('inputs', mirror, True), ('control', control, True)] + [
                (f'state{number}', path, False) for number, path in enumerate(writable)]:
            arguments.extend(['-fsdev', f'local,id={tag},path={path},security_model=none,readonly={"on" if readonly else "off"}',
                              '-device', f'virtio-9p-pci,fsdev={tag},mount_tag={tag}'])
        process = subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, bufsize=0)
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        buffer = b''
        sent = False
        deadline = time.monotonic() + int(environment.get('TEST_TIMEOUT', '1200'))
        try:
            with (output / 'arm-vm-console.log').open('wb') as log:
                while time.monotonic() < deadline:
                    for key, _ in selector.select(1):
                        data = os.read(key.fileobj.fileno(), 65536)
                        if not data:
                            continue
                        log.write(data)
                        log.flush()
                        buffer = (buffer + data)[-200000:]
                    if not sent and re.search(rb'(?:bash-[0-9.]+|root@[^#\r\n]+)# ', buffer):
                        process.stdin.write(b'stty -echo; mkdir -p /mnt/control; modprobe 9pnet_virtio; '
                                            b'mount -t 9p -o trans=virtio,version=9p2000.L,cache=loose,ro control /mnt/control; '
                                            b'/bin/bash /mnt/control/run.sh\n')
                        process.stdin.flush()
                        sent = True
                    result = re.search(rb'[\r\n]' + token.encode() + rb' EXIT ([0-9]+)[\r\n]', buffer)
                    if result:
                        print(buffer.decode(errors='replace'))
                        return int(result[1])
                    if process.poll() is not None:
                        raise RuntimeError(f'VM exited before test result: {process.returncode}')
                raise TimeoutError('ARM VM did not return a test result')
        except BaseException:
            print(buffer.decode(errors='replace'), file=sys.stderr)
            raise
        finally:
            selector.close()
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--guest-env', type=Path, required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not args.command:
        parser.error('a test command is required')

    def interrupt(signum, _frame):
        raise InterruptedError(f'VM runner interrupted by signal {signum}')

    signal.signal(signal.SIGTERM, interrupt)
    return run(json.loads(args.config.read_text()), args.guest_env, args.command)


if __name__ == '__main__':
    sys.exit(main())
