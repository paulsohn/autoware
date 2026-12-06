# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Replay queried RDC compiler actions under two roots and compare untouched objects."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess


def check(actions_file, execroot, output, nm):
    actions = [a for a in json.loads(actions_file.read_text())['actions']
               if a['mnemonic'] in ('CudaCompile', 'CudaDeviceLink')]
    actions.sort(key=lambda a: (a['mnemonic'] != 'CudaCompile',
                               a['arguments'][a['arguments'].index('-o') + 1]))
    if len(actions) != 6 or sum(a['mnemonic'] == 'CudaCompile' for a in actions) != 4:
        raise ValueError('Query the two-source rdc_test_kernels fixture, including PIC/non-PIC actions.')
    output.mkdir(parents=True, exist_ok=False)
    results = {}
    for mode in ('baseline', 'logical'):
        for suffix in ('a', 'b'):
            work = output / (mode + '-' + suffix)
            work.mkdir()
            (work / 'external').symlink_to(execroot / 'external', target_is_directory=True)
            for config in (execroot / 'bazel-out').iterdir():
                if (config / 'bin/external').is_dir():
                    destination = work / 'bazel-out' / config.name / 'bin/external'
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.symlink_to(config / 'bin/external', target_is_directory=True)
            (work / 'tmp').mkdir()
            rows = []
            for action in actions:
                command = action['arguments'][:]
                if action['mnemonic'] == 'CudaCompile':
                    source = Path(command[command.index('-c') + 1])
                    if source.is_absolute() or '..' in source.parts:
                        raise ValueError('Expected a logical source path: ' + str(source))
                    (work / source).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(execroot / source, work / source)
                    if '--orig_src_path_name=' + str(source) not in command:
                        raise ValueError('Query the fixture with nvcc_logical_source_path enabled.')
                if mode == 'baseline':
                    command = [v for i, v in enumerate(command)
                               if v != '--objdir-as-tempdir'
                               and not v.startswith('--orig_src_path_name=')
                               and not (v == '-Xcudafe' and i + 1 < len(command)
                                        and command[i + 1].startswith('--orig_src_path_name='))]
                name = command[command.index('-o') + 1]
                artifact = work / name
                artifact.parent.mkdir(parents=True, exist_ok=True)
                env = {v['key']: v['value'] for v in action['environmentVariables']}
                env.update(TMPDIR=str(work / 'tmp'), LC_CTYPE='C.UTF-8')
                index = len(rows)
                (work / f'{index}.command.json').write_text(json.dumps({
                    'arguments': command, 'environment': env}, indent=2) + '\n')
                with (work / f'{index}.log').open('w') as log:
                    subprocess.run(command, cwd=work, env=env, stdout=log,
                                   stderr=subprocess.STDOUT, check=True, timeout=120)
                symbols = subprocess.check_output([nm, '-a', str(artifact)], text=True)
                with artifact.open('rb') as stream:
                    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
                rows.append({'mnemonic': action['mnemonic'], 'output': name, 'sha256': digest,
                             'registration_names': sorted(set(re.findall(
                                 r'\b__cudaRegisterLinkedBinary_\w+', symbols)))})
            results[mode + '-' + suffix] = rows
        equality = [a['sha256'] == b['sha256'] for a, b in
                    zip(results[mode + '-a'], results[mode + '-b'])]
        (output / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
        if (mode == 'logical' and not all(equality)) or (mode == 'baseline' and any(equality)):
            raise AssertionError((mode, equality))
        print(mode, 'six-object byte equality:', equality, flush=True)
    for suffix in ('a', 'b'):
        for pic in (False, True):
            rows = [r for r in results['logical-' + suffix] if r['mnemonic'] == 'CudaCompile'
                    and ('.pic.' in r['output']) == pic]
            names = [name for row in rows for name in row['registration_names']]
            if len(rows) != 2 or len(names) != 2 or len(set(names)) != 2:
                raise AssertionError('Same-basename sources must retain distinct registration names.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actions', required=True, type=Path)
    parser.add_argument('--execroot', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--nm', default='nm', help='Symbol reader, e.g. the selected LLVM llvm-nm.')
    args = parser.parse_args()
    check(args.actions.resolve(), args.execroot.resolve(), args.output.resolve(), args.nm)
