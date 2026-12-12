"""Validate paired native and standalone launches and compare equal age windows."""
import csv
from math import ceil
from pathlib import Path
import re
from statistics import median
import sys

root = Path(sys.argv[1])
dual = '--dual' in sys.argv[2:]
rates = ('double',) if '--double' in sys.argv[2:] else ('nominal', 'double')
windows = {'startup': (0, 4), 'early': (4, 24), 'middle': (24, 72),
           'late': (72, 104), 'after_four': (4, 104)}
candidate = next((name for name in ('watch', 'owned') if '--' + name in sys.argv), None)
arms = ('native', 'standalone')
if candidate:
    assert dual and rates == ('double',)
    arms = ('native', 'baseline', candidate)
elif '--direct' in sys.argv:
    arms += ('direct',)
elif '--fast' in sys.argv:
    arms = ('standalone', 'fast')


def read(rate, arm, number):
    path = root / f'{rate}-{arm}-{number}.log'
    log = path.read_text()
    if arm == 'native':
        routes = re.findall(r'native_route (\S+) writers=1 readers=1', log)
        assert sorted(routes) == sorted(['/output'] + [
            f'{prefix}/sync/{sensor}' for sensor in ('left', 'right', 'top')
            for prefix in ('', '/raw')]), path
        assert 'native_crop_container' in log
    else:
        library = arm if candidate else 'baseline'
        assert f'mapped /ws/build/dispatch/pending/{library}/librmw_agnocast.so' in log, path
        assert 'CIE benchmark announcement KeepLast(16)' in log
        assert '/universe_crop_benchmark/lib/libuniverse_crop.so' in log
    assert 'retention live=0 ' in log and 'sync_input views=260 copies=0' in log, path
    assert 'verified 104 synchronized clouds and metadata, 52 complete and 52 timed out' in log
    if candidate:
        assert 'stable_private_buffer=104' in log
        if arm != 'native':
            assert 'receiver_executor=cie' in log and 'defer_points=0' in log
            assert log.count('CIE benchmark announcement KeepLast(16)') == 2
    hz, = re.findall(r'fast_source_hz=([\d.]+)', log)
    assert abs(float(hz) / (10 if rate == 'nominal' else 20) - 1) < .05
    memory, = re.findall(r'Minimum host MemAvailable: (\d+) MiB', log)
    cpu, = re.findall(r'^graph_cpu ([\d.]+) ([\d.]+)', log, re.M)
    samples = re.findall(r'sample,(\d+),(full|partial),(\d+)', log)
    assert [(int(i), kind) for i, kind, _ in samples] == [
        (i, 'partial' if i % 2 else 'full') for i in range(104)], path
    top = re.findall(r'top_release_ns,(\d+),(\d+)', log)
    assert [int(i) for i, _ in top] == list(range(0, 104, 2))
    ages = [int(ns) for _, _, ns in samples]
    copies = re.findall(r'copied,(\d+),(\d+)', log)
    if dual:
        assert [int(i) for i, _ in copies] == list(range(104)), path
    else:
        assert not copies, 'Use --dual for paired timestamps'
    ready = [int(ns) for _, ns in copies]
    assert all(end > start for start, end in zip(ages, ready)), path
    return ages, [int(ns) for _, ns in top], sum(map(float, cpu)), int(memory), float(hz), ready


def summarize(rate, arm, number, runs, window):
    lo, hi = windows[window]
    full, partial, top = [], [], []
    for ages, release, *_ in runs:
        full.extend(ages[lo:hi:2])
        partial.extend(ages[lo + 1:hi:2])
        top.extend(release[lo // 2:hi // 2])
    row = dict(rate=rate, arm=arm, round=number, window=window, full_count=len(full))
    for key, values in [('full', full), ('partial', partial), ('to_top', top),
                        ('from_top', [a - b for a, b in zip(full, top)])]:
        assert min(values) > 0
        row[key + '_median_ms'] = median(values) / 1e6
        row[key + '_p95_ms'] = sorted(values)[ceil(.95 * len(values)) - 1] / 1e6
    if dual:
        # Subtract within a sample before computing any quantile.
        for i, (kind, readable) in enumerate((('full', full), ('partial', partial))):
            ready = [ns for run in runs for ns in run[5][lo + i:hi:2]]
            assert len(ready) == len(readable)
            cost = [end - start for start, end in zip(readable, ready)]
            for stage, values in (('ready', ready), ('copy', cost)):
                prefix = f'{kind}_{stage}'
                row[prefix + '_median_ms'] = median(values) / 1e6
                row[prefix + '_p95_ms'] = sorted(values)[ceil(.95 * len(values)) - 1] / 1e6
    return dict(**row, launch_cpu_s=round(median(r[2] for r in runs), 4),
                min_mib=min(r[3] for r in runs), hz=median(r[4] for r in runs))


rows = []
for rate in rates:
    runs = {arm: [read(rate, arm, n) for n in range(1, 7)] for arm in arms}
    for window in windows:
        paired, pooled = {}, {}
        for arm in arms:
            paired[arm] = [summarize(rate, arm, n, [run], window)
                           for n, run in enumerate(runs[arm], 1)]
            pooled[arm] = summarize(rate, arm, 'all', runs[arm], window)
            rows.extend([*paired[arm], pooled[arm]])
        keys = ['full_median_ms', 'full_p95_ms']
        if dual:
            keys.extend(['full_ready_median_ms', 'full_ready_p95_ms', 'full_copy_median_ms'])
        for key in keys:
            for arm in arms[1:]:
                ratios = [r[key] / n[key] for n, r in zip(paired[arms[0]], paired[arm])]
                print(rate, window, arm, key, 'pooled', round(pooled[arm][key] /
                      pooled[arms[0]][key], 3), 'paired', round(median(ratios), 3),
                      'within 1.2', sum(x <= 1.2 for x in ratios), '/6', file=sys.stderr)
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
