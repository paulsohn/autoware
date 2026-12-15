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
    if not path.stem.startswith('native-'):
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


rows = [summarize(p) for p in sorted(Path('crop').glob('*.ok'))]
with open('runs.csv', 'w') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow('run available_mib cpu_s rss_mib tap50_us tap95_us sink50_us sink95_us'.split())
    writer.writerows(rows)
print(len(rows), 'runs', min(r[1] for r in rows), 'MiB minimum available')

by_name = {r[0]:r[2:] for r in rows}
with open('pairs.csv','w') as stream:
    writer = csv.writer(stream,lineterminator='\n')
    writer.writerow('hz reference round cpu_s rss_mib tap50_us tap95_us sink50_us sink95_us'.split())
    for hz in [10,50]:
        print(hz, 'CPU RSS tap50 tap95 sink50 sink95')
        for version in ['candidate','base','native']:
            samples = [r for k,r in by_name.items() if k.startswith(f'{version}-loan-branched-{hz}-')]
            print(version,len(samples),*[round(median(v),3) for v in zip(*samples)])
        for ref in ['base','native']:
            delta = []
            for i in range(1,7):
                keys = [f'{v}-loan-branched-{hz}-{i}' for v in ('candidate',ref)]
                if any(k not in by_name for k in keys):
                    continue
                x,y = [by_name[k] for k in keys]
                row = [round(a-b,4) for a,b in zip(x,y)]
                delta.append(row)
                writer.writerow([hz,ref,i,*row])
            print(ref,'delta',*[round(median(v),3) for v in zip(*delta)])
            print(ref,'wins',*[sum(x<0 for x in v) for v in zip(*delta)])
