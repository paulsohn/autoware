"""Compare matched launches and preserve frame-level resize evidence."""
import csv
from pathlib import Path
from statistics import median, quantiles


def steady(name):
    with open('crop/' + name + '.csv') as stream:
        samples = [int(t) / 1000 for i, t in csv.reader(stream) if int(i) >= 15]
    return [median(samples), quantiles(samples, n=100, method='inclusive')[94]]


with open('runs.csv') as stream:
    rows = {r['run']: r for r in csv.DictReader(stream)}
assert len(rows) == 60
stats = ['sink50_us', 'sink95_us', 'tap50_us', 'tap95_us', 'cpu_s', 'rss_mib']
with open('pairs.csv', 'w') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(['control', 'candidate', 'hz', 'round', *stats, 'after15_p50_us', 'after15_p95_us'])
    for a, b, start in [('base', 'cap', 1), ('cap', 'meta', 5), ('base', 'only', 9)]:
        for hz in [10, 50]:
            pairs = []
            for i in range(start, start + 4):
                keys = [f'{v}-loan-branched-{hz}-{i}' for v in (a, b)]
                x, y = [[float(rows[k][col]) for col in stats] + steady(k) for k in keys]
                delta = [round(v - u, 4) for u, v in zip(x, y)]
                writer.writerow([a, b, hz, i, *delta])
                pairs.append((x, y, delta))
            print(a, b, hz, len(pairs))
            for sample in zip(*pairs):
                print([round(median(v), 3) for v in zip(*sample)])
            print('wins', [sum(v < 0 for v in vs) for vs in zip(*(pair[2] for pair in pairs))])

with open('resize.csv', 'w') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(['run', 'seq', 'resize_to_loop_us', 'sink_us'])
    for path in sorted(Path('traces').glob('*-loan-*.ok')):
        with path.with_suffix('.filter').open() as trace:
            events = list(csv.reader(trace))
        starts = [int(t) for t, k, *_ in events if k == 'resize']
        ends = [int(t) for t, k, *_ in events if k == 'loop']
        assert len(starts) == len(ends) == 60
        with path.with_suffix('.csv').open() as sink:
            for i, n in csv.reader(sink):
                elapsed = ends[int(i)] - starts[int(i)]
                writer.writerow([path.stem, i, elapsed / 1000, int(n) / 1000])
