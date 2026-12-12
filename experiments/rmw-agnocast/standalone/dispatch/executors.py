"""Check callback assignment and timestamp ordering before comparing executors."""
import csv
from math import ceil
from pathlib import Path
import re
from statistics import median
import sys


def read(path, arm, deferred, variant="baseline"):
    log = path.read_text()
    assert f'receiver_executor={arm}' in log and f'defer_points={int(deferred)}' in log
    assert log.count('CIE benchmark announcement KeepLast(16)') == 1 + (arm == 'cie')
    assert f'mapped /ws/build/dispatch/pending/{variant}/librmw_agnocast.so' in log
    assert 'stable_private_buffer=104' in log and 'retention live=0 ' in log
    assert 'verified 104 synchronized clouds and metadata, 52 complete and 52 timed out' in log
    assert 'sync_input views=260 copies=0' in log and 'receiver_events' not in log
    hz, = re.findall(r'fast_source_hz=([\d.]+)', log)
    assert 19 < float(hz) < 21
    minimum, = re.findall(r'Minimum host MemAvailable: (\d+) MiB', log)

    def series(pattern):
        samples = re.findall(pattern, log)
        assert [int(v[0]) for v in samples] == list(range(104)), path
        return [list(map(int, v[1:])) for v in samples]

    view = series(r'sample,(\d+),\w+,(\d+)')
    copy = series(r'copied,(\d+),(\d+)')
    info = series(r'metadata,(\d+),(\d+)')
    work = series(r'work,(\d+),(\d+),(\d+),(\d+),(\d+)')
    cloud_threads = {r[2] for r in work}
    info_threads = {r[3] for r in work}
    workers = cloud_threads | info_threads
    if arm == 'single':
        assert len(workers) == 1
    elif arm == 'cie':
        assert len(workers) == 2 and cloud_threads.isdisjoint(info_threads)
    else:
        assert len(workers) <= 2
    (main, _, process), = re.findall(r'receiver_cpu,(\d+),(\d+),(\d+)', log)
    runtimes = {int(t): int(ns) for t, ns in re.findall(r'thread_cpu,(\d+),(\d+)', log)}
    assert int(main) not in workers and workers <= runtimes.keys()
    cpu = dict(process_ms=int(process) / 1e6, callbacks_ms=sum(runtimes[t] for t in workers) / 1e6)
    frames = []
    for (a,), (b,), (c,), (points, stored, cloud_tid, info_tid) in zip(view, copy, info, work):
        assert 0 < a < b < points and 0 < c <= stored
        if deferred:
            assert stored <= points
        if arm == 'single':
            assert c < a or (b if deferred else points) <= c
        both, done = max(b, c), max(points, stored)
        frames.append(dict(view=a, copy=b, metadata=c, both=both, done=done,
                           remaining=done-both, same_thread=cloud_tid == info_tid,
                           metadata_first=c < a, metadata_during_copy=a <= c < b,
                           metadata_before_points_done=a <= c < points))
    return frames, cpu, int(minimum)


candidate = next((name for name in ('bounded', 'watch', 'owned') if '--' + name in sys.argv), None)
rows = []
for mode in (('control',) if candidate else ('control', 'deferred')):
    matrix = [(a, 'baseline', a) for a in ('single', 'two', 'cie')]
    if '--selective' in sys.argv:
        matrix = [('cie' if mode == 'control' else 'single', v, v) for v in ('baseline', 'selective')]
    if candidate:
        matrix = [('cie', v, v) for v in ('baseline', candidate)]
    directory = Path(sys.argv[1]) / ('' if candidate else mode)
    for arm, variant, label in matrix:
        runs = [read(directory / f'double-{label}-{n}.log', arm, mode == 'deferred', variant)
                for n in range(1, 7)]
        for n, batch in [*[(i+1, [r]) for i, r in enumerate(runs)], ('all', runs)]:
            for window, lo in [('late', 72), ('after_four', 4)]:
                for i, kind in enumerate(('full', 'partial')):
                    group = [f for frames, _, _ in batch for f in frames[lo+i::2]]
                    row = dict(mode=mode, arm=arm, round=n, window=window, kind=kind, count=len(group))
                    if candidate or '--selective' in sys.argv:
                        row['variant'] = variant
                    for key in group[0]:
                        values = [f[key] for f in group]
                        if isinstance(values[0], bool):
                            row[key] = sum(values)
                        else:
                            row[key + '_median_us'] = round(median(values) / 1000, 3)
                            row[key + '_p95_us'] = sorted(values)[ceil(.95 * len(values))-1] / 1000
                    for key in batch[0][1]:
                        row[key] = round(median(cpu[key] for _, cpu, _ in batch), 3)
                    row['min_mib'] = min(m for _, _, m in batch)
                    rows.append(row)
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
