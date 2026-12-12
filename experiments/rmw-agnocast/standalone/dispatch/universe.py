"""Summarize the three-LiDAR timing pairs and independent wait diagnostics."""
import csv
import math
from pathlib import Path
import re
from statistics import median
import sys

root = Path(sys.argv[1])
rates = ('nominal', 'double')
roles = ('component_container', 'sync_standalone_cie', 'static_transform_publisher', 'sync_fixture')
fields = ('waits', 'with_events', 'positions', 'pending', 'outside', 'reused')


def read(rate, arm, number):
    trace = arm == 'observed'
    path = root / ('trace' if trace else 'timing') / f'{rate}-{arm}-{number}.log'
    log = path.read_text()
    mapping, = re.findall(r'^mapped (.*)$', log, re.M)
    assert mapping.startswith(f'/ws/build/dispatch/pending/{arm}/librmw_agnocast.so '), path
    assert all(role in mapping for role in roles) and mapping.count('sync_fixture') == 2, path
    assert 'verified 24 synchronized clouds and metadata, 12 complete and 12 timed out' in log, path
    assert 'sync_input views=60 copies=0' in log, path
    samples = re.findall(r'sample,(\d+),(full|partial),(\d+)', log)
    assert [(int(i), kind) for i, kind, _ in samples] == [
        (i, 'partial' if i % 2 else 'full') for i in range(24)], path
    memory, = re.findall(r'Minimum host MemAvailable: (\d+) MiB', log)
    if trace:
        checks = re.findall(r'\[([\w]+)-\d+\] event_check (.+)', log)
        # Unprefixed launcher checks are outside the five graph processes.
        assert len(checks) + len(re.findall(r'^event_check ', log, re.M)) == log.count('event_check '), path
        assert all(name in roles for name, _ in checks), path
        assert all(any(name == role for name, _ in checks) for role in roles), path
        for role in roles:
            values = [dict(part.split('=') for part in line.split())
                      for name, line in checks if name == role]
            stats = {key: sum(int(v[key]) for v in values) for key in fields}
            assert 0 <= stats['outside'] <= stats['pending'] <= stats['with_events'] <= stats['waits']
            assert 0 <= stats['reused'] <= stats['with_events'] <= stats['positions']
            yield dict(rate=rate, round=number, role=role, sets=len(values),
                       min_mib=int(memory), **stats)
    else:
        assert 'event_check ' not in log, path
        cpu, = re.findall(r'^graph_cpu ([\d.]+) ([\d.]+)', log, re.M)
        yield ([int(ns) for _, _, ns in samples[4::2]],
               [int(ns) for _, _, ns in samples[5::2]], sum(map(float, cpu)), int(memory))


def timing(rate, arm, number, runs):
    result = dict(rate=rate, arm=arm, round=number)
    for idx, kind in enumerate(('full', 'partial')):
        ages = sorted(ns for run in runs for ns in run[idx])
        result[kind + '_median_ms'] = median(ages) / 1e6
        result[kind + '_p95_ms'] = ages[math.ceil(.95 * len(ages)) - 1] / 1e6
    return dict(**result, cpu_s=round(median(run[2] for run in runs), 4),
                min_mib=min(run[3] for run in runs))


rows = []
if sys.argv[2] == 'timing':
    for rate in rates:
        pairs = {}
        for arm in ('baseline', 'index'):
            runs = [next(read(rate, arm, n)) for n in range(1, 7)]
            pairs[arm] = [timing(rate, arm, n, [run]) for n, run in enumerate(runs, 1)]
            rows.extend(pairs[arm])
            rows.append(timing(rate, arm, 'all', runs))
        for key in ('full_median_ms', 'full_p95_ms', 'partial_median_ms', 'partial_p95_ms', 'cpu_s'):
            diff = [i[key] - b[key] for i, b in zip(pairs['index'], pairs['baseline'])]
            print(rate, key, 'paired change', round(median(diff), 6),
                  'lower', sum(d < 0 for d in diff), '/ 6', file=sys.stderr)
elif sys.argv[2] == 'trace':
    control = (root / 'control/slots-10hz-1.log').read_text()
    assert 'churn changes=16 matches=16 unread=1' in control
    assert 'churn_rmw=/ws/build/dispatch/pending/observed' in control
    assert 'Verified benchmark libraries: librmw_agnocast.so' in control
    positive = re.findall(r'with_events=(\d+) positions=\d+ pending=(\d+) outside=(\d+)', control)
    assert sum(int(c) for a, b, c in positive) > 0
    assert all(a == b == c for a, b, c in positive)
    for rate in rates:
        for n in (1, 2):
            rows.extend(read(rate, 'observed', n))
else:
    raise ValueError('expected timing or trace')
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
