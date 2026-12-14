# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run one fresh three-process crop group, preserving all frames and resources."""
import argparse
import csv
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import tempfile
import time


def input_path(value):
    path = Path(value)
    if not path.is_absolute():
        path = Path(os.environ['RUNFILES_DIR']) / '_main' / path
    return path.resolve(strict=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    for name in ['endpoint', 'crop', 'params', 'hook']:
        parser.add_argument('--' + name, type=input_path, required=True)
    args = parser.parse_args()
    output = args.csv.resolve()
    if output.exists():
        raise FileExistsError(output)
    prefix = Path(os.environ['RUNFILES_DIR']) / '_main'
    environment = dict(os.environ)
    environment.update(AMENT_PREFIX_PATH=str(prefix), LD_LIBRARY_PATH=str(prefix / 'lib'),
                       LD_PRELOAD=str(args.hook), RMW_IMPLEMENTATION='rmw_agnocast')
    children = []
    with tempfile.TemporaryDirectory() as temporary:
        samples = Path(temporary) / 'samples.csv'
        logs = {}

        def start(arguments, role):
            child_environment = dict(environment, BENCH_ROLE=role, BENCH_CSV=str(samples))
            log = output.with_name(output.stem + '-' + role + '.log').open('x+')
            logs[role] = log
            child = subprocess.Popen(arguments, env=child_environment, stdout=log,
                                     stderr=subprocess.STDOUT)
            children.append(child)

        try:
            start([args.endpoint], 'sub')
            start([args.crop, '--ros-args', '--params-file', args.params,
                   '-p', 'input_frame:=base_link', '-p', 'output_frame:=base_link'], 'filter')
            # Preserve the pinned fixture's startup protocol; publication also waits for a match.
            time.sleep(2)
            start([args.endpoint], 'pub')
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                for child in children:
                    if child.poll() is not None:
                        raise RuntimeError(f'{child.args} exited {child.returncode}')
                if samples.exists():
                    with samples.open() as stream:
                        rows = list(csv.reader(stream))
                    if len(rows) == 60 and [int(row[0]) for row in rows] == list(range(60)):
                        break
                time.sleep(0.1)
            else:
                raise TimeoutError('Missing one or more verified frames')
        finally:
            for child in reversed(children):
                if child.poll() is None:
                    child.send_signal(signal.SIGINT)
            for child in children:
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=5)
            for log in logs.values():
                log.flush()

        for child in children:
            if child.returncode not in [0, -signal.SIGINT]:
                raise RuntimeError(f'{child.args} exited {child.returncode} during shutdown')
        for log in logs.values():
            log.close()
        with output.open('xb') as stream:
            stream.write(samples.read_bytes())
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {'mode': 'standalone', 'verified_frames': 60, 'drops': 0,
              'child_user_s': usage.ru_utime, 'child_system_s': usage.ru_stime,
              'largest_child_maxrss_kib': usage.ru_maxrss}
    output.with_suffix('.resources.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record), flush=True)


if __name__ == '__main__':
    main()
