"""Verify a completed host baseline and report medians of per-graph quantiles."""

import csv
from pathlib import Path
from statistics import median
import sys


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def report(root):
    require((root / 'status').read_text().strip() == 'COMPLETE', 'unfinished baseline')
    host = [line.split() for line in (root / 'host').read_text().splitlines()]
    require(all(row[4:] == ['True', 'True', 'A4F95CFDB5923B6F25E2BA4'] for row in host),
            'display, power or driver changed')
    print('Elapsed seconds', int(host[-1][0]) - int(host[0][0]))
    print('Minimum available MiB', min(int(row[1]) for row in host))
    print('Swap pages in/out', *(int(host[-1][i]) - int(host[0][i]) for i in (2, 3)))
    if (root / 'candidate').is_dir():
        print('Pilot 4')
        reference = report_arm(root / 'reference')
        print('Pilot 5')
        candidate = report_arm(root / 'candidate')
        print('Median of six paired Pilot 5 / Pilot 4 ratios')
        print(HEADER)
        for key in reference:
            ratios = paired_ratios(reference[key], candidate[key])
            print('|', key[0], '|', key[1], '|', ' | '.join(f'{v:.3f}' for v in ratios), '|')
    else:
        report_arm(root)


FIELDS = ('ready50_us', 'ready95_us', 'copy50_us', 'copy95_us', 'cpu_s')
HEADER = ('| Hz | Mode | Ready p50 | Ready p95 | Copy p50 | Copy p95 | CPU s |\n'
          '|---|---|---|---|---|---|---|')


def paired_ratios(reference, candidate):
    require(reference.keys() == candidate.keys(), 'unpaired rounds')
    return [median(float(candidate[i][key]) / float(reference[i][key]) for i in reference)
            for key in FIELDS]


def report_arm(root):
    with (root / 'rounds.csv').open() as stream:
        data = list(csv.DictReader(stream))
    require(len(data) == 48, 'expected six rounds of eight graphs')
    print(HEADER)
    rounds = {}
    for rate in ('10', '50'):
        for mode in ('plain', 'view', 'loan', 'ipc'):
            rows = [r for r in data if r['mode'] == mode and r['hz'] == rate]
            require(sorted(int(r['round']) for r in rows) == list(range(6)), (mode, rate))
            for row in rows:
                directory = root / f"{row['round']}-{mode}-{rate}"
                case = directory / ('ipc' if mode == 'ipc' else 'separate')
                require(int(row['samples']) == 50 and (directory / 'passed').exists(), case)
                for role in ('source', 'reader'):
                    with (case / f'{role}.csv').open() as stream:
                        frames = list(csv.DictReader(stream))
                    require([int(f['seq']) for f in frames] == list(range(1, 61)), (case, role))
                    if role == 'reader':
                        backend = 'cpu' if mode in ('plain', 'ipc') else 'agnocast'
                        require(all(f['backend'] == backend for f in frames), case)
            rounds[rate, mode] = {int(r['round']): r for r in rows}
            values = [median(float(row[k]) for row in rows) for k in FIELDS]
            print('|', rate, '|', mode, '|', ' | '.join(f'{v:.2f}' for v in values), '|')
    return rounds


if __name__ == '__main__':
    report(Path(sys.argv[1]))
