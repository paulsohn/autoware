"""Compare matched active windows. Total process CPU includes short-lived workers."""
import csv
from pathlib import Path
import re
from statistics import median
import sys

root = Path(sys.argv[1])
roles = ['tf', 'source', 'crop', 'sync', 'sink']
rows = []
for arm in ('native', 'baseline', 'watch'):
    runs = []
    for n in range(1, 7):
        path = root / f'double-{arm}-{n}.log'
        log = path.read_text()
        assert 'verified 104 synchronized clouds and metadata, 52 complete and 52 timed out' in log
        assert 'graph update failed' not in log
        if arm != 'native':
            assert f'mapped /ws/build/dispatch/pending/{arm}/librmw_agnocast.so' in log
        processes = re.findall(r'^process_cpu,(\w+),(\d+),(\d+),(\d+),(\d+)$', log, re.M)
        assert sorted(p[0] for p in processes) == sorted(roles), path
        tasks = re.findall(r'^task_cpu,(\w+),(\d+),([^,\n]+),(\d+),(\d+)$', log, re.M)
        run = {}
        for role, before, active, tail, span in processes:
            seconds = int(span) / 1e9
            assert 4.59 < seconds < 5.01, path
            workers = [(name, int(a), int(b)) for r, tid, name, a, b in tasks if r == role]
            main, = [w for w in workers if w[0] == 'main']
            others = [w for w in workers if w[0] != 'main']
            # Rank threads separately in each phase, without assuming thread
            # IDs or kernel names correspond to callbacks across launches.
            run[role] = dict(before_ms=int(before)/1e6, active_ms=int(active)/1e6,
                             active_ms_per_s=int(active)/1e6/seconds, observed_tail_ms=int(tail)/1e6,
                             main_before_ms=main[1]/1e6, main_active_ms=main[2]/1e6,
                             workers_before_ms=sum(w[1] for w in others)/1e6,
                             workers_active_ms=sum(w[2] for w in others)/1e6,
                             max_worker_before_ms=max(w[1] for w in others)/1e6,
                             max_worker_active_ms=max(w[2] for w in others)/1e6,
                             persistent_threads=len(workers))
        run['total'] = {k: sum(r[k] for r in run.values()) for k in run['tf'] if not k.startswith('max_')}
        runs.append(run)
        for role, metrics in run.items():
            rows.append(dict(arm=arm, round=n, role=role, **metrics))
    for role in [*roles, 'total']:
        rows.append(dict(arm=arm, round='median', role=role,
                         **{key: median(run[role][key] for run in runs) for key in runs[0][role]}))
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
for row in rows:
    writer.writerow({k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()})
