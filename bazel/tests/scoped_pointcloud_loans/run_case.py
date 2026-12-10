# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run one fresh three-process crop group, preserving all frames and resources."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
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


def run_group(command, timeout=45):
    """Bound one owned process group, including cleanup on timeout or interruption."""
    child = subprocess.Popen(command, start_new_session=True)
    try:
        status = child.wait(timeout=timeout)
        if status:
            raise subprocess.CalledProcessError(status, command)
        try:
            os.killpg(child.pid, 0)
        except ProcessLookupError:
            pass
        else:
            raise RuntimeError('Case exited with live processes in its owned group')
    finally:
        for signum, grace in [(signal.SIGINT, 10), (signal.SIGKILL, 5)]:
            try:
                os.killpg(child.pid, signum)
            except ProcessLookupError:
                break
            try:
                child.wait(timeout=grace)
            except subprocess.TimeoutExpired:
                continue
            if signum == signal.SIGKILL:
                break


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['agnocast', 'loan', 'scope'])
    parser.add_argument('csv', type=Path)
    for name in ['endpoint', 'crop', 'runner', 'endpoint-component', 'crop-component', 'params', 'hook']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    for name in ['endpoint', 'crop', 'runner', 'endpoint_component', 'crop_component', 'params', 'hook']:
        setattr(args, name, input_path(getattr(args, name)))
    output = args.csv.resolve()
    if output.exists():
        raise FileExistsError(output)
    prefix = Path(os.environ['RUNFILES_DIR']) / '_main'
    environment = dict(os.environ)
    for name in ['BENCH_PAYLOAD_SCOPE', 'BENCH_TYPED_INPUT', 'AGNOCAST_RMW_HOST_VIEW',
                 'AGNOCAST_RMW_HOST_LOAN', 'AGNOCAST_RMW_HOST_CLOUD', 'AGNOCAST_RMW_BUFFER_CDR',
                 'AGNOCAST_RMW_DIRECT_WAIT', 'AGNOCAST_RMW_PROBE_NATIVE_ONLY', 'AGNOCAST_FIXED_PROBE']:
        environment.pop(name, None)
    environment.update(
        AMENT_PREFIX_PATH=str(prefix), LD_LIBRARY_PATH=str(prefix / 'lib'),
        LD_PRELOAD=str(args.hook), AGNOCAST_BRIDGE_MODE='OFF', AGNOCAST_NO_DISCOVERY_AGENT='1',
        BENCH_BUFFER='cpu', ENABLE_AGNOCAST=str(int(args.mode == 'agnocast')),
        RMW_IMPLEMENTATION='rmw_cyclonedds_cpp' if args.mode == 'agnocast' else 'rmw_agnocast',
        CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces>'
        '<NetworkInterface name="lo"/></Interfaces><AllowMulticast>false</AllowMulticast>'
        '</General><Discovery><ParticipantIndex>auto</ParticipantIndex>'
        '<Peers><Peer Address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>',
    )
    if args.mode != 'agnocast':
        environment.update(AGNOCAST_RMW_TOPIC='/input:/output', AGNOCAST_RMW_HOST_CLOUD='1',
                           AGNOCAST_RMW_DIRECT_WAIT='1')
    children = []
    with tempfile.TemporaryDirectory() as temporary:
        samples = Path(temporary) / 'samples.csv'
        logs = {}

        def start(arguments, role):
            child_environment = dict(environment, BENCH_ROLE=role, BENCH_CSV=str(samples))
            if args.mode != 'agnocast':
                if role in ['sub', 'filter']:
                    child_environment.update(BENCH_TYPED_INPUT='1', AGNOCAST_RMW_HOST_VIEW='1',
                                             AGNOCAST_FIXED_PROBE='1')
                    component, plugin = (
                        (args.crop_component, 'autoware::pointcloud_preprocessor::CropBoxFilterComponent')
                        if role == 'filter' else (args.endpoint_component, 'benchmark::Endpoint'))
                    arguments = [args.runner, component, plugin, *arguments[1:]]
                if role in ['pub', 'filter']:
                    child_environment['AGNOCAST_RMW_HOST_LOAN'] = '1'
                    if args.mode == 'scope':
                        child_environment['BENCH_PAYLOAD_SCOPE'] = '1'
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
        if args.mode != 'agnocast':
            for role in ['pub', 'filter']:
                logs[role].seek(0)
                counts = re.findall(r'host-cloud publisher loans=(\d+) private_copies=(\d+)', logs[role].read())
                expected = '60' if args.mode == 'scope' else '59'
                if counts != [(expected, '0')]:
                    raise RuntimeError(f'{role}: expected {expected} loans/zero private copies, got {counts}')
            for role in ['sub', 'filter']:
                logs[role].seek(0)
                counts = re.findall(r'fixed_wait arms=\d+ completions=\d+ native=(\d+) both=\d+ '
                                    r'native_interrupts=(\d+) stop_interrupts=(\d+)', logs[role].read())
                if len(counts) != 1 or counts[0][1:] != ('0', '1') or not 51 <= int(counts[0][0]) <= 59:
                    raise RuntimeError(f'{role}: unexpected fixed-wait counts {counts}')
        for log in logs.values():
            log.close()
        with output.open('xb') as stream:
            stream.write(samples.read_bytes())
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {'mode': args.mode, 'verified_frames': 60, 'drops': 0,
              'child_user_s': usage.ru_utime, 'child_system_s': usage.ru_stime,
              'largest_child_maxrss_kib': usage.ru_maxrss}
    output.with_suffix('.resources.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record), flush=True)


if __name__ == '__main__':
    main()
