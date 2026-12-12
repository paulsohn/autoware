"""Compare first 24 groups with the final 32, retaining the intervening data."""
import csv
import math
from pathlib import Path
import re
from statistics import median
import sys

root = Path(sys.argv[1])
frames = []
summary = []
for lib in ('faults', 'baseline'):
    for arm in ('release', 'deep', 'hold'):
        for n in (1, 2):
            path = root / f'{lib}-{arm}-{n}.log'
            log = path.read_text()
            assert f'mapped /ws/build/dispatch/pending/{lib}/librmw_agnocast.so' in log, path
            assert 'sync_input views=260 copies=0' in log, path
            assert 'verified 104 synchronized clouds and metadata, 52 complete and 52 timed out' in log
            (live, unique), = re.findall(r'retention live=(\d+) unique=(\d+)', log)
            assert int(live) == (104 if arm == 'hold' else 0)
            rate, = re.findall(r'fast_source_hz=([\d.]+)', log)
            assert 9.5 <= float(rate) <= 10.5
            memory, = re.findall(r'Minimum host MemAvailable: (\d+) MiB', log)
            samples = re.findall(r'sample,(\d+),(full|partial),(\d+)', log)
            assert len(samples) == 104, path
            copies = re.findall(r'cloud_copy,([0-9,]+)', log)
            assert len(copies) == (104 if lib == 'faults' else 0), path
            run = []
            seen = set()
            for seq, (i, kind, age) in enumerate(samples):
                assert int(i) == seq and kind == ('partial' if seq % 2 else 'full')
                row = dict(lib=lib, arm=arm, run=n, seq=seq, kind=kind)
                if copies:
                    depth, size, slot, minor, major, ns = map(int, copies[seq].split(','))
                    assert depth == (32 if arm == 'deep' else 5)
                    assert size == (524288 if seq % 2 else 786432) and major == 0
                    row.update(slot=slot, repeated=int(slot in seen), minor=minor,
                               copy_us=ns / 1000, age_ms='')
                    seen.add(slot)
                else:
                    row.update(age_ms=int(age) / 1e6)
                run.append(row)
            if copies:
                assert len(seen) == int(unique)
            frames.extend(run)
            for lo, hi in ((0, 24), (24, 72), (72, 104)):
                for kind in ('full', 'partial'):
                    data = [r for r in run[lo:hi] if r['kind'] == kind]
                    metric = 'copy_us' if copies else 'age_ms'
                    values = sorted(r[metric] for r in data)
                    summary.append(dict(lib=lib, arm=arm, run=n, first=lo, stop=hi, kind=kind,
                                        count=len(data), metric=metric, p50=median(values),
                                        p95=values[math.ceil(.95 * len(values)) - 1],
                                        faulting=sum(r['minor'] > 0 for r in data) if copies else '',
                                        unique_in_run=unique, min_mib=memory, hz=rate))
for name, rows in [('history-frames', frames), ('history', summary)]:
    with (root / (name + '.csv')).open('w') as stream:
        writer = csv.DictWriter(stream, rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

# Use the same 16 complete groups per run for the end-to-end comparison.
for arm in ('release', 'deep', 'hold'):
    late = sorted(row['age_ms'] for row in frames if row['lib'] == 'baseline'
                  and row['seq'] >= 72 and row['kind'] == 'full' and row['arm'] == arm)
    print(arm, 'last-window complete age ms', 'n', len(late), 'median', median(late),
          'p95', late[math.ceil(.95 * len(late)) - 1])
