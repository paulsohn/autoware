# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Compare six rotated fresh-process groups per transport without hiding spread."""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics

from bazel.tests.scoped_pointcloud_loans.run_case import input_path, run_group


def percentile(values, fraction):
    return sorted(values)[math.ceil(fraction * len(values)) - 1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args, case_args = parser.parse_known_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    case = input_path(args.case)
    orders = [('agnocast', 'scope', 'loan'), ('scope', 'loan', 'agnocast'),
              ('loan', 'agnocast', 'scope')]
    samples = {mode: [] for mode in orders[0]}
    resources = {mode: [] for mode in orders[0]}
    rounds = {mode: [] for mode in orders[0]}
    by_direction = {direction: {mode: [] for mode in orders[0]} for direction in ['forward', 'reverse']}
    for direction in ['forward', 'reverse']:
        for number, order in enumerate(orders, 1):
            for mode in order if direction == 'forward' else reversed(order):
                filename = output / f'{direction}-{number}-{mode}.csv'
                run_group([str(case), mode, str(filename), *case_args])
                with filename.open() as stream:
                    rows = list(csv.reader(stream))
                if len(rows) != 60 or [int(row[0]) for row in rows] != list(range(60)):
                    raise RuntimeError('Benchmark case did not preserve all 60 verified frames')
                latency = [int(row[1]) / 1e6 for row in rows[10:]]
                samples[mode].extend(latency)
                by_direction[direction][mode].extend(latency)
                resources[mode].append(json.loads(filename.with_suffix('.resources.json').read_text()))
                rounds[mode].append({'direction': direction, 'round': number,
                                     'median_ms': statistics.median(latency),
                                     'p95_ms': percentile(latency, 0.95)})
    result = {}
    for mode in samples:
        result[mode] = {
            'verified_frames': 360, 'steady_state_frames': len(samples[mode]),
            'median_ms': statistics.median(samples[mode]), 'p95_ms': percentile(samples[mode], 0.95),
            'median_child_cpu_s': statistics.median(r['child_user_s'] + r['child_system_s'] for r in resources[mode]),
            'median_largest_child_peak_mib': statistics.median(r['largest_child_maxrss_kib'] / 1024 for r in resources[mode]),
            'rounds': rounds[mode],
            'directions': {
                direction: {'median_ms': statistics.median(data[mode]),
                            'p95_ms': percentile(data[mode], 0.95)}
                for direction, data in by_direction.items()
            },
        }
    for mode in ['scope', 'loan']:
        row = result[mode]
        row['median_over_native'] = row['median_ms'] / result['agnocast']['median_ms']
        row['p95_over_native'] = row['p95_ms'] / result['agnocast']['p95_ms']
        row['meets_pooled_1_20_milestone'] = max(row['median_over_native'], row['p95_over_native']) <= 1.20
        row['paired_ratios'] = [
            {'direction': measured['direction'], 'round': measured['round'],
             'median_over_native': measured['median_ms'] / native['median_ms'],
             'p95_over_native': measured['p95_ms'] / native['p95_ms']}
            for measured, native in zip(rounds[mode], rounds['agnocast'], strict=True)
        ]
    (output / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
