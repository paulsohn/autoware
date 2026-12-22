"""Record the frozen Pilot 4 cloud baseline with the experiment's composition probe."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys


def validate(directory, mode, hz, warmup):
    runtime = json.loads((directory / 'runtime.json').read_text())
    if not (runtime['status'] == 'ready' and runtime['deferred_history']
            and runtime['srcversion'] == os.environ['EXPECTED_DRIVER_ID']):
        raise RuntimeError(runtime)
    case = directory / ('ipc' if mode == 'ipc' else 'separate')
    for name in (['shared'] if mode == 'ipc' else ['source', 'reader']):
        loaded = json.loads((case / f'{name}.json').read_text())
        for package, library in [('rcl', 'rcl'), ('rclcpp', 'rclcpp'),
                                 ('rmw_agnocast', 'rmw_agnocast'),
                                 ('agnocast_transport', 'agnocast'), ('composition_probe', 'probe')]:
            path = Path(f'/ws/install/{package}/lib/lib{library}.so')
            if loaded[str(path)] != hashlib.sha256(path.read_bytes()).hexdigest():
                raise RuntimeError(f'Unexpected library {path}')
        hook = Path('/ws/libagnocast_heaphook.so')
        if loaded[str(hook)] != hashlib.sha256(hook.read_bytes()).hexdigest():
            raise RuntimeError('Unexpected heap hook')

    def rows(name):
        with (case / f'{name}.csv').open() as stream:
            return list(csv.DictReader(stream))[warmup:]

    source, reader = rows('source'), rows('reader')
    rate = 1e9 * (len(source) - 1) / (int(source[-1]['ready_ns']) - int(source[0]['ready_ns']))
    if warmup and abs(rate / hz - 1) > 0.05:
        raise RuntimeError(f'Off-rate run at {rate} Hz')
    result = [len(reader), rate]
    for field in ('ready_ns', 'copy_ns'):
        samples = [(int(r[field]) - int(s['ready_ns'])) / 1000
                   for s, r in zip(source, reader, strict=True)]
        result.extend([statistics.median(samples),
                       statistics.quantiles(samples, n=100, method='inclusive')[94]])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    modes = {'plain': [], 'view': ['--view'], 'loan': ['--loan', '--view'], 'ipc': []}
    cases = [(mode, hz) for hz in (10, 50) for mode in modes]
    root = Path('/logs')
    with (root / 'rounds.csv').open('x') as stream:
        writer = csv.writer(stream)
        writer.writerow(['round', 'mode', 'hz', 'cpu_s', 'samples', 'actual_hz',
                         'ready50_us', 'ready95_us', 'copy50_us', 'copy95_us'])
        for block in range(1 if args.smoke else 6):
            for mode, hz in (cases if block % 2 == 0 else reversed(cases)):
                if (root / 'STOP').exists():
                    sys.exit('Host conditions changed')
                directory = root / f'{block}-{mode}-{hz}'
                env = dict(os.environ, RESULT=str(directory), PERIOD=str(1000 // hz),
                           LD_PRELOAD='/ws/libagnocast_heaphook.so',
                           ROS_DISABLE_LOANED_MESSAGES='0' if mode == 'loan' else '1',
                           EXPECTED='libagnocast.so:libagnocast_heaphook.so')
                before = resource.getrusage(resource.RUSAGE_CHILDREN)
                subprocess.run([sys.executable, '-u', '/ws/compose.py', 'agnocast',
                                '--executor', 'cie', '--frames', '6' if args.smoke else '60',
                                '--cases', 'ipc' if mode == 'ipc' else 'separate',
                                *modes[mode]], check=True, env=env, timeout=60)
                after = resource.getrusage(resource.RUSAGE_CHILDREN)
                cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
                writer.writerow([block, mode, hz, cpu, *validate(
                    directory, mode, hz, 0 if args.smoke else 10)])
                stream.flush()


if __name__ == '__main__':
    main()
