"""Compare output construction faults and address reuse in the retention probe."""
import csv
from pathlib import Path
import re
import sys

rows = []
for arm in ('hold', 'release', 'deep'):
    for n in (1, 2):
        path = Path(sys.argv[1]) / f'nominal-faults-{arm}-{n}.log'
        log = path.read_text()
        assert 'mapped /ws/build/dispatch/pending/faults/librmw_agnocast.so' in log
        assert 'verified 24 synchronized clouds and metadata, 12 complete and 12 timed out' in log
        (live, unique), = re.findall(r'retention live=(\d+) unique=(\d+)', log)
        assert int(live) == (24 if arm == 'hold' else 0)
        data = re.findall(r'cloud_copy,([0-9,]+)', log)
        assert len(data) == 24, path
        seen = set()
        for seq, line in enumerate(data):
            depth, size, slot, minor, major, ns = map(int, line.split(','))
            assert depth == (32 if arm == 'deep' else 5)
            if seq == 0:
                full = size
            assert size == (full * 2 // 3 if seq % 2 else full)
            rows.append(dict(arm=arm, round=n, seq=seq, depth=depth, size=size, slot=slot,
                             reused=int(slot in seen), minor=minor, major=major, copy_us=ns / 1000))
            seen.add(slot)
        assert len(seen) == int(unique), path
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
