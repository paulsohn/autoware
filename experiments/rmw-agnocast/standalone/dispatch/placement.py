"""Summarize the 10 Hz placement runs. Report each stage per frame before pooling."""
import csv
import math
import os
from pathlib import Path
from statistics import median
import sys


def quantiles(values):
    return round(median(values) / 1000, 3), round(sorted(values)[math.ceil(.95 * len(values))-1] / 1000, 3)


def read_run(base, timed):
    lines = base.with_suffix('.log').read_text().splitlines()
    lib = 'control-timed' if timed else 'control'
    assert any(f'librclcpp.so => /ws/build/dispatch/{lib}/' in line for line in lines)
    available, = [int(line.split()[-2]) for line in lines if line.startswith('Minimum host')]
    count, user, system, _ = Path(f'{base}-resources.csv').read_text().splitlines()[1].split(',')
    assert int(count) == 60 and abs(float(base.with_suffix('.rate').read_text()) - 10) < .5
    frames = list(csv.reader(base.with_suffix('.csv').read_text().splitlines()))
    assert [int(row[0]) for row in frames] == list(range(60))
    metrics = {'total': [int(row[1]) for row in frames[10:]]}
    if timed:
        expected_cpu = {
            'nearby': int(os.getenv('SEPARATE_CPU', 5)),
            'remote': int(os.getenv('SEPARATE_CPU', 5)),
            'same': int(os.getenv('WRITER_CPU', 4)),
            'separate': int(os.getenv('SEPARATE_CPU', 5)),
            'sibling': int(os.getenv('SIBLING_CPU', 20)),
        }.get(base.name.split('-')[0])
        endpoints = [list(map(int, row.split(','))) for row in base.with_suffix('.endpoints').read_text().splitlines()]
        waits = [list(map(int, row.split()[1:])) for row in lines if row.startswith('wakeup ')]
        dispatch = [list(map(int, row.split()[1:])) for row in lines if row.startswith('dispatch ')]
        assert len(endpoints) == len(dispatch) == 60
        # A wakeup is flushed by the next ppoll. The last frame has no next wait.
        for i in range(10, 59):
            tx, rx = endpoints[i]
            assert rx - tx == metrics['total'][i-10]
            wake, = [w for w in waits if tx <= w[2] <= dispatch[i][0]]
            tid, start, end, before, after = wake
            assert start < tx and before >= 0 and after >= 0
            if expected_cpu is not None:
                assert before == after == expected_cpu
            assert [end, *dispatch[i], rx] == sorted([end, *dispatch[i], rx])
            for key, value in [('publish_poll', end-tx), ('poll_wait', dispatch[i][0]-end),
                               ('wait_take', dispatch[i][3]-dispatch[i][0]), ('poll_callback', rx-end),
                               ('moved' if before != after else 'stayed', rx-tx)]:
                metrics.setdefault(key, []).append(value)
    return metrics, round(float(user) + float(system), 6), available


def compare_rounds(results):
    """Positive savings mean lower latency with the timer on the reader sibling."""
    for index, label in enumerate(('p50', 'p95')):
        def savings(prefix):
            remote = results[prefix + 'remote']
            nearby = results[prefix + 'nearby']
            return [a[index] - b[index] for a, b in zip(remote, nearby)]

        native = savings('native_')
        standalone = savings('')
        narrowing = [r - n for r, n in zip(standalone, native)]
        for name, values in [('native', native), ('standalone', standalone), ('gap', narrowing)]:
            print(label, name, 'median savings (us)', round(median(values), 3),
                  'positive rounds', sum(x > 0 for x in values), '/', len(values), file=sys.stderr)


writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['batch', 'arm', 'round', 'metric', 'samples', 'p50_us', 'p95_us', 'cpu_s', 'available_mib'])
for arg in sys.argv[1:]:
    directory = Path(arg)
    timed = directory.name in ('trace', 'idle_trace')
    arms = sorted({p.name.split('-')[0] for p in directory.glob('*.rate')})
    expected = {
        'trace': {'free', 'separate', 'sibling', 'same'},
        'matched': {'remote', 'nearby', 'native_remote', 'native_nearby'},
        'verify': {'free', 'sibling', 'native_free', 'native_sibling'},
        'idle': {'remote', 'nearby'},
        'idle_trace': {'remote', 'nearby'},
    }[directory.name]
    assert set(arms) == expected
    rounds = 8 if directory.name == 'matched' else 4
    results = {}
    for arm in arms:
        results[arm] = []
        pooled = {}
        idle_stats = []
        for trial in range(1, rounds + 1):
            base = directory / f'{arm}-10hz-{trial}'
            metrics, cpu, available = read_run(base, timed)
            results[arm].append(quantiles(metrics['total']))
            if directory.name in ('idle', 'idle_trace', 'matched'):
                timer = list(map(float, base.with_suffix('.idle').read_text().split()))
                expected_cpu = (os.getenv('NEARBY_CPU', 21) if arm.endswith('nearby')
                                else os.getenv('REMOTE_CPU', 23))
                if len(timer) != 6 or timer[0] != int(expected_cpu) or timer[1] <= 0:
                    raise ValueError(f'Unexpected timer settings: {base}')
                idle_stats.append(timer)
            for key, values in metrics.items():
                pooled.setdefault(key, []).extend(values)
                writer.writerow([directory.name, arm, trial, key, len(values), *quantiles(values), cpu, available])
        if idle_stats:
            print(arm, 'timer_cpu ticks wall_s cpu_s reader_C3 sibling_C3',
                  *(round(median(column), 5) for column in zip(*idle_stats)), file=sys.stderr)
        for key, values in pooled.items():
            print(directory.name, arm, key, len(values), *quantiles(values), file=sys.stderr)
    if directory.name == 'matched':
        compare_rounds(results)
