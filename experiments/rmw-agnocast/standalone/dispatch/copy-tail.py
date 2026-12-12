"""Locate each launch's slowest late full-cloud copy and check paired faults."""
import csv
from pathlib import Path
import re
import sys

reuse = sys.argv[2:] == ['--reuse']
rows = []
for probe, rounds in ((False, 6), (True, 2)):
    folder = 'native-dual-history' + ('-reuse' if reuse else '') + ('-faults' if probe else '')
    for rate in ('nominal', 'double'):
        for arm in ('native', 'standalone'):
            for n in range(1, rounds + 1):
                path = Path(sys.argv[1]) / folder / 'results' / f'{rate}-{arm}-{n}.log'
                log = path.read_text()
                assert 'verified 104 synchronized clouds and metadata, 52 complete and 52 timed out' in log
                assert 'sync_input views=260 copies=0' in log and 'retention live=0 ' in log
                if reuse:
                    assert 'stable_private_buffer=104' in log, path
                if arm == 'standalone':
                    assert 'mapped /ws/build/dispatch/pending/baseline/librmw_agnocast.so' in log
                else:
                    assert 'native_route /output writers=1 readers=1' in log

                def series(pattern):
                    values = re.findall(pattern, log)
                    assert [int(i) for i, _ in values] == list(range(104)), path
                    return [int(v) for _, v in values]

                view = series(r'sample,(\d+),\w+,(\d+)')
                ready = series(r'copied,(\d+),(\d+)')
                faults = series(r'faults,(\d+),(\d+)') if probe else None
                elapsed = [(end - start) / 1000 for start, end in zip(view, ready)]
                assert min(elapsed) > 0
                late = range(72, 104, 2)
                worst = max(late, key=elapsed.__getitem__)
                rows.append(dict(probe=int(probe), rate=rate, arm=arm, round=n,
                                 worst_seq=worst, copy_us=elapsed[worst],
                                 over_300_us=sum(elapsed[i] > 300 for i in late),
                                 worst_minor=faults[worst] if probe else '',
                                 other_minor=sum(faults[i] for i in late if i != worst) if probe else ''))
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
