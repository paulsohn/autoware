"""Pair unprofiled production and watcher launches by round within each replay."""
import csv
from pathlib import Path
import re
from statistics import median
import sys

writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['replay', 'window', 'metric', 'baseline', 'watch' if len(sys.argv) == 2 else 'candidate', 'paired_delta', 'lower_of_six'])
for replay in (sys.argv[2:] or ('watch', 'watch-repeat')):
    candidate = 'bounded' if replay == 'bounded' else 'watch'
    path = Path(sys.argv[1]) / replay
    report = 'watch-executors.csv' if replay == 'watch' else replay + '.csv'
    with Path(__file__).with_name(report).open() as f:
        rows = list(csv.DictReader(f))
    for window in ('after_four', 'late'):
        metrics = {}
        for arm in ('baseline', candidate):
            for n in range(1, 7):
                log = (path / f'double-{arm}-{n}.log').read_text()
                assert 'graph update failed' not in log and 'observer_cpu,' not in log
                row, = [r for r in rows if r['kind'] == 'full' and r['round'] == str(n)
                        and r['window'] == window and r['variant'] == arm]
                assert int(row['count']) == (50 if window == 'after_four' else 16)
                if window == 'after_four':
                    cpu, = re.findall(r'^graph_cpu ([\d.]+) ([\d.]+)$', log, re.M)
                    metrics.setdefault('launch_cpu_s', {}).setdefault(arm, []).append(sum(map(float, cpu)))
                for stage in ('view', 'copy', 'done'):
                    for statistic in ('median', 'p95'):
                        key = f'{stage}_{statistic}_us'
                        metrics.setdefault(key, {}).setdefault(arm, []).append(float(row[key]))
        for metric, runs in metrics.items():
            a, b = runs['baseline'], runs[candidate]
            delta = [y-x for x, y in zip(a, b)]
            writer.writerow([replay, window, metric, round(median(a), 4), round(median(b), 4),
                             round(median(delta), 4), sum(d < 0 for d in delta)])
