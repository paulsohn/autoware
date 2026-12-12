"""Validate a complete dispatch batch and write per-launch CSV to stdout."""
import csv
import math
from pathlib import Path
from statistics import median
import sys


def stats(values):
    return [round(median(values) / 1000, 3),
            round(sorted(values)[math.ceil(.95 * len(values)) - 1] / 1000, 3)]


writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['batch', 'arm', 'round', 'frames', 'hz', 'metric', 'p50_us', 'p95_us',
                 'child_cpu_s', 'min_available_mib'])
validate_rcl = sys.argv[1] == '--rcl'
if sys.argv[1] == '--direct':
    batches = [('direct', sys.argv[2], ['control', 'direct'], 8)]
elif sys.argv[1] == '--self':
    batches = [('self', sys.argv[2], ['base', 'skip'], 8)]
elif validate_rcl:
    batches = [
        ('validation', sys.argv[2], ['baseline', 'inline'], 6),
        ('timed', sys.argv[3], ['baseline-timed', 'inline-timed'], 4)]
    if len(sys.argv) == 5:
        batches.append(('reverse', sys.argv[4], ['baseline', 'inline'], 6))
else:
    batches = [
        ('loan', sys.argv[1], ['control', 'candidate'], 6),
        ('lookup', sys.argv[2], ['control', 'lean'], 6),
        ('timed', sys.argv[3], ['control-timed', 'candidate-timed', 'lean-timed'], 3)]
for batch, directory, arms, rounds in batches:
    timed = batch == 'timed'
    for arm in arms:
        pooled = {}
        for trial in range(1, rounds + 1):
            base = Path(directory) / f'{arm}-10hz-{trial}'
            log = base.with_suffix('.log').read_text().splitlines()
            cpp = arm
            if batch == 'self':
                cpp = 'control'
                if 'Verified benchmark libraries: librmw_agnocast.so' not in log:
                    raise ValueError(f'Unverified RMW mapping in {base}')
            if validate_rcl:
                cpp = 'control-timed' if timed else 'control'
                rcl = arm.removesuffix('-timed')
                if not any(f'librcl.so => /ws/build/dispatch/rcl/{rcl}/' in line for line in log):
                    raise ValueError(f'Wrong RCL in {base}')
            if not any(f'librclcpp.so => /ws/build/dispatch/{cpp}/' in line for line in log):
                raise ValueError(f'Wrong library in {base}')
            available, = [int(line.split()[-2]) for line in log if line.startswith('Minimum host')]
            count, user, system, _ = Path(f'{base}-resources.csv').read_text().splitlines()[1].split(',')
            hz = float(base.with_suffix('.rate').read_text())
            rows = list(csv.reader(base.with_suffix('.csv').read_text().splitlines()))
            if int(count) != 60 or [int(row[0]) for row in rows] != list(range(60)) or abs(hz - 10) > .5:
                raise ValueError(f'Invalid Path run {base}')
            metrics = {'publish_callback': [int(row[1]) for row in rows[10:]]}
            if timed:
                clocks = [list(map(int, line.split()[1:])) for line in log if line.startswith('dispatch ')]
                if len(clocks) != 60 or any(len(c) != 6 or c != sorted(c) for c in clocks):
                    raise ValueError(f'Invalid dispatch clocks in {base}')
                metrics = {key: [c[end] - c[start] for c in clocks[10:]]
                           for key, start, end in [('wait_take', 0, 3), ('wait_taken', 0, 4),
                                                   ('wait_ready', 0, 1),
                                                   ('selection', 1, 2), ('prepare', 2, 3),
                                                   ('take', 3, 4), ('owner', 4, 5)]}
            for metric, values in metrics.items():
                pooled.setdefault(metric, []).extend(values)
                writer.writerow([batch, arm, trial, count, round(hz, 4), metric, *stats(values),
                                 round(float(user) + float(system), 6), available])
        for metric, values in pooled.items():
            print(batch, arm, metric, *stats(values), file=sys.stderr)
