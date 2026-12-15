"""Verify launches before computing one row per launch."""
import csv
import re
from pathlib import Path
from statistics import median, quantiles


def summarize(path):
    log = path.with_suffix('.log').read_text()
    hz = int(path.stem.split('-')[-2])
    rate = float(re.search(r'source_rate_hz=([0-9.]+)', log)[1])
    assert abs(rate / hz - 1) < 0.05, path
    if '-loan-' in path.name:
        assert log.count('published_loans=60') == 3, path
    memory = int(re.search(r'Minimum host MemAvailable: ([0-9]+)', log)[1])
    with path.with_name(path.stem + '-resources.csv').open() as stream:
        resources, = csv.DictReader(stream)
    assert resources['verified_frames'] == '60', path
    cpu = float(resources['child_user_s']) + float(resources['child_system_s'])
    rss = int(resources['largest_child_maxrss_kib']) / 1024
    data = [path.stem, memory, round(cpu, 4), round(rss, 2)]
    for suffix in ['-tap', '']:
        with path.with_name(path.stem + suffix + '.csv').open() as stream:
            rows = list(csv.reader(stream))
        assert [int(r[0]) for r in rows] == list(range(60)), path
        assert min(int(r[1]) for r in rows) > 0, path
        times = [int(r[1]) / 1000 for r in rows[10:]]
        p95 = quantiles(times, n=100, method='inclusive')[94]
        data.extend([round(median(times), 2), round(p95, 2)])
    return data


rows = [summarize(p) for p in sorted(Path('.').glob('*/*.ok'))]
with open('runs.csv', 'w') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow('run available_mib cpu_s rss_mib tap50_us tap95_us sink50_us sink95_us'.split())
    writer.writerows(rows)
print(len(rows), 'runs', min(r[1] for r in rows), 'MiB minimum available')

metrics = 'cpu_s rss_mib tap50_us tap95_us sink50_us sink95_us'.split()
by_run = {row[0]:row[2:] for row in rows}
with open('paired.csv', 'w') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(['version', 'hz', 'round', *metrics])
    for version, start in [('race', 1), ('guarded', 5)]:
        for hz in (10, 50):
            pairs = []
            for i in range(start, start+4):
                keys = [f'{v}-loan-branched-{hz}-{i}' for v in ('base', version)]
                if any(key not in by_run for key in keys):
                    continue
                a, b = [by_run[k] for k in keys]
                delta = [round(y-x, 4) for x, y in zip(a, b)]
                pairs.append((a, b, delta))
                writer.writerow([version, hz, i, *delta])
            print(hz, len(pairs), metrics)
            for label, values in zip(('worker', version, 'delta'), zip(*pairs)):
                print(label, [round(median(v), 3) for v in zip(*values)])
            print('wins', [sum(v < 0 for v in values) for values in zip(*(p[2] for p in pairs))])
