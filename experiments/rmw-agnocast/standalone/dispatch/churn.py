"""Validate the churn matrix and summarize independent reader processes."""
import csv
import math
from pathlib import Path
import re
from statistics import median
import sys

root = Path(sys.argv[1])
arms = {'stock': 'baseline', 'counter': 'pending', 'slots': 'index'}
batches = {'churn': 6, 'churn-counted': 3, 'churn-unread': 3}


def read_run(batch, arm, number):
    prefix = root / batch / f'{arm}-10hz-{number}'
    log = prefix.with_suffix('.log').read_text()
    assert f'churn_rmw=/ws/build/dispatch/pending/{arms[arm]}\n' in log, prefix
    assert 'Verified benchmark libraries: librmw_agnocast.so' in log, prefix
    assert 'librclcpp.so => /ws/build/dispatch/control/' in log, prefix
    with prefix.with_name(prefix.name + '-resources.csv').open() as stream:
        row, = csv.DictReader(stream)
        assert row['verified_frames'] == '60', prefix
    rate = float(prefix.with_suffix('.rate').read_text())
    assert 9.5 <= rate <= 10.5, prefix
    with prefix.with_suffix('.csv').open() as stream:
        frames = [(int(seq), int(ns)) for seq, ns in csv.reader(stream)]
    assert [seq for seq, ns in frames] == list(range(60)), prefix
    assert all(ns > 0 for seq, ns in frames), prefix
    line, = re.findall(r'^churn (.+)$', log, re.M)
    stats = {k: int(v) for k, v in (item.split('=') for item in line.split())}
    assert stats['changes'] == stats['matches'] == 16, prefix
    assert stats['unread'] == int(batch == 'churn-unread'), prefix
    assert 0 < stats['worker_ns'] < stats['cpu_ns'], prefix
    if batch == 'churn-counted':
        assert 0 < stats['worker_calls'] < stats['calls'] and stats['bytes'] > 0, prefix
    else:
        assert stats['worker_calls'] == stats['calls'] == stats['bytes'] == 0, prefix
    memory, = re.findall(r'Minimum host MemAvailable: (\d+) MiB', log)
    return [ns for seq, ns in frames[10:]], stats, int(memory), rate


def summary(batch, arm, number, runs):
    samples = sorted(ns for frames, *_ in runs for ns in frames)
    counted = batch == 'churn-counted'

    def typical(key):
        return median(stats[key] for _, stats, *_ in runs)

    return dict(batch=batch, arm=arm, round=number, frames=len(samples),
                p50_us='' if counted else median(samples) / 1000,
                p95_us='' if counted else samples[math.ceil(.95 * len(samples)) - 1] / 1000,
                reader_ms='' if counted else typical('cpu_ns') / 1e6,
                worker_ms='' if counted else typical('worker_ns') / 1e6,
                calls=typical('calls') if counted else '',
                worker_calls=typical('worker_calls') if counted else '',
                requested_bytes=typical('bytes') if counted else '',
                min_available_mib=min(run[2] for run in runs),
                hz=round(median(run[3] for run in runs), 5))


rows = []
for batch, count in batches.items():
    paired = {}
    for arm in arms:
        runs = [read_run(batch, arm, i + 1) for i in range(count)]
        paired[arm] = [summary(batch, arm, i, [run]) for i, run in enumerate(runs, 1)]
        rows.extend(paired[arm])
        rows.append(summary(batch, arm, 'all', runs))
    if batch != 'churn-counted':
        for other in ('stock', 'counter'):
            for key in ('p50_us', 'p95_us', 'reader_ms', 'worker_ms'):
                delta = [a[key] - b[key] for a, b in zip(paired['slots'], paired[other])]
                print(batch, 'slots minus', other, key, round(median(delta), 4),
                      'lower', sum(x < 0 for x in delta), '/', count, file=sys.stderr)
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
