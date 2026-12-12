"""Compare launch medians within each round, preserving the two launch orders."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])


def read(name):
    with (root / name).open() as data:
        return {(r['rate'], r['window'], r['round'], r['arm']): r
                for r in csv.DictReader(data) if r['round'] != 'all'}


def report(mode, metric, values):
    assert len(values) == 6
    writer.writerow([rate, window, mode, metric, sum(x > 0 for x in values),
                     *[round(median(v), 3) for v in (values, values[::2], values[1::2])],
                     *[round(x, 3) for x in values]])


control = read('paired-control.csv')
buffered = read('paired-buffered.csv')
stages = read('paired-markers.csv')
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['rate', 'window', 'comparison', 'metric', 'positive_rounds',
                 'median_us', 'native_first_us', 'standalone_first_us',
                 *[f'r{i}_us' for i in range(1, 7)]])
for rate in ('nominal', 'double'):
    for window in ('early', 'late'):
        def series(data, arm, key):
            return [float(data[rate, window, str(n), arm][key]) for n in range(1, 7)]

        def difference(a, b, scale=1):
            return [(x - y) * scale for x, y in zip(a, b)]

        # Positive values mean standalone was slower, or tracing increased age.
        for key in ('full_median_ms', 'full_ready_median_ms', 'full_copy_median_ms'):
            for name, data in [('control', control), ('buffered', buffered)]:
                report(name, key[:-3], difference(series(data, 'standalone', key),
                                                  series(data, 'native', key), 1000))
            for arm in ('native', 'standalone'):
                report('trace_effect_' + arm, key[:-3], difference(series(buffered, arm, key),
                                                                 series(control, arm, key), 1000))
        for key in next(iter(stages.values())):
            if key.endswith('_us'):
                report('stages', key[:-3], difference(series(stages, 'standalone', key),
                                                      series(stages, 'native', key)))
