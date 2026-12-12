"""Join the two callbacks by group before comparing ages and sink CPU."""
import csv
from math import ceil
from pathlib import Path
import re
from statistics import median
import sys


def read(path, arm, traced):
    log = path.read_text()
    assert 'stable_private_buffer=104' in log and 'retention live=0 ' in log
    assert 'verified 104 synchronized clouds and metadata, 52 complete and 52 timed out' in log
    assert 'sync_input views=260 copies=0' in log
    assert 'mapped /ws/build/dispatch/pending/baseline/librmw_agnocast.so' in log
    assert ('receiver_events' in log) == traced
    if paired:
        assert f'defer_points={int(path.parent.name == "deferred")}' in log
    else:
        assert 'defer_points=' not in log
    hz, = re.findall(r'fast_source_hz=([\d.]+)', log)
    assert 19 < float(hz) < 21

    def series(pattern):
        values = re.findall(pattern, log)
        assert [int(i) for i, _ in values] == list(range(104)), path
        return [int(v) for _, v in values]

    view = series(r'sample,(\d+),\w+,(\d+)')
    ready = series(r'copied,(\d+),(\d+)')
    info = series(r'metadata,(\d+),(\d+)')
    assert all(0 < a < b and c > 0 and not a <= c <= b for a, b, c in zip(view, ready, info))
    (main, spin, process), = re.findall(r'receiver_cpu,(\d+),(\d+),(\d+)', log)
    assert 0 < int(spin) < int(process)
    cpu = dict(spin=int(spin), process=int(process), background=int(process) - int(spin))
    if traced:
        # Check ordering independently against successful cloud takes.
        takes = re.findall(r'^(take_out|cloud_take),', log, re.M)
        assert len(takes) == 312
        for i in range(104):
            first = info[i] < view[i]
            expected = ['take_out', 'take_out', 'cloud_take'] if first else [
                'take_out', 'cloud_take', 'take_out']
            assert takes[3*i:3*i+3] == expected, (path, i)
        runtimes = dict(re.findall(r'thread_cpu,(\d+),(\d+)', log))
        def worker(name):
            tids = re.findall(rf'^{name},\d+,-?\d+,(\d+)$', log, re.M)
            assert len(tids) == 104 and len(set(tids)) == 1, path
            return tids[0]
        cloud, meta = worker('cloud'), worker('other')
        assert worker('cloud_take') == main and (cloud == main) == (arm == 'fast')
        assert meta not in (main, cloud)
        cpu['cloud_worker'] = 0 if cloud == main else int(runtimes[cloud])
        cpu['metadata_worker'] = int(runtimes[meta])
    return list(zip(view, ready, info)), cpu


rows = []
paired = '--paired' in sys.argv
for mode in ('control', 'deferred' if paired else 'buffered'):
    for arm in ('standalone', 'fast'):
        runs = [read(Path(sys.argv[1]) / mode / f'double-{arm}-{n}.log', arm, mode == 'buffered')
                for n in range(1, 7)]
        for number, batch in [*[(i + 1, [run]) for i, run in enumerate(runs)], ('all', runs)]:
            for window, lo in [('late', 72), ('after_four', 4)]:
                for i, kind in enumerate(('full', 'partial')):
                    group = [sample for frames, _ in batch for sample in frames[lo+i::2]]
                    row = dict(mode=mode, arm=arm, round=number, window=window, kind=kind,
                               count=len(group), metadata_first=sum(c < a for a, _, c in group))
                    for key, values in [
                        ('view', [a for a, _, _ in group]), ('copy', [b for _, b, _ in group]),
                        ('info', [c for _, _, c in group]),
                        ('both', [max(b, c) for _, b, c in group]),
                        ('wait_info', [max(0, c-b) for _, b, c in group]),
                    ]:
                        row[key + '_median_us'] = round(median(values) / 1000, 3)
                        row[key + '_p95_us'] = sorted(values)[ceil(.95 * len(values))-1] / 1000
                    for first, label in enumerate(('cloud', 'metadata')):
                        subset = [(b, c) for a, b, c in group if (c < a) == first]
                        row[label + '_first_both_us'] = (
                            round(median(max(b, c) for b, c in subset) / 1000, 3) if subset else '')
                    lag = [c-b for _, b, c in group if c > b]
                    row['cloud_first_wait_us'] = round(median(lag) / 1000, 3) if lag else ''
                    for key in batch[0][1]:
                        row[key + '_ms'] = round(median(cpu[key] for _, cpu in batch) / 1e6, 3)
                    rows.append(row)
writer = csv.DictWriter(sys.stdout, rows[-1].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
