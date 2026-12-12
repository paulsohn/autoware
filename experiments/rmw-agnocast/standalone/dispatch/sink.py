"""Compare final subscriber ownership using verified three-LiDAR logs."""
import csv
from math import ceil
from pathlib import Path
import re
from statistics import median
import sys

root = Path(sys.argv[1])
rows = []
retention = sys.argv[2:] == ['--retention']
control, candidate = ('hold', 'release') if retention else ('cpu', 'view')
batches = [('retention-stages', 2), ('retention-pairs', 4)] if retention else [
    ('stages', 4), ('sink-pairs', 4), ('sink-stages', 2)]
for batch, rounds in batches:
    directory = root / batch
    traced = batch.endswith('stages')
    with (directory / 'lidar-o3-ages.csv').open() as stream:
        ages = list(csv.DictReader(stream))
    with (directory / 'lidar-o3-stages.csv').open() as stream:
        stages = list(csv.DictReader(stream))
    for rate in ('nominal', 'double'):
        paired = {}
        for backend in (['original'] if batch == 'stages' else [control, candidate]):
            arm = rate if backend == 'original' else f'{rate}-{backend}'
            runs = []
            for n in range(1, rounds + 1):
                tag = arm + ('-trace' if traced else '')
                log = (directory / f'{tag}-{n}.log').read_text()
                assert 'mapped /ws/build/dispatch/pending/baseline/librmw_agnocast.so' in log
                assert 'sync_input views=60 copies=0' in log
                if backend != 'original':
                    assert f'sink_backend={backend}\n' in log
                unique = None
                if retention:
                    (live, addresses), = re.findall(r'retention live=(\d+) unique=(\d+)', log)
                    assert int(live) == (24 if backend == 'hold' else 0)
                    unique = int(addresses)
                    assert 0 < unique <= 24 and (backend != 'hold' or unique == 24)
                user_sys, = re.findall(r'^graph_cpu ([\d.]+) ([\d.]+)', log, re.M)
                memory, = re.findall(r'Minimum host MemAvailable: (\d+) MiB', log)

                def warm(data):
                    return [x for x in data if x['arm'] == arm and int(x['round']) == n
                            and int(x['seq']) >= 4]

                samples = warm(ages)
                full = [int(x['age_ns']) for x in samples if x['kind'] == 'full']
                partial = [int(x['age_ns']) for x in samples if x['kind'] == 'partial']
                assert len(full) == len(partial) == 10
                metrics = {'full': full, 'partial': partial}
                if traced:
                    marks = warm(stages)
                    assert len(marks) == 10
                    for key, start, end in [
                        ('before_top', 'group_stamp_ns', 'top_pub_start'),
                        ('top_to_crop', 'top_pub_start', 'crop_in'),
                        ('crop_to_last', 'crop_in', 'sync_last'),
                        ('sync_work', 'sync_last', 'out_start'),
                        ('publish', 'out_start', 'out_return'),
                        ('after_return', 'out_return', 'sink'),
                        ('final_hop', 'out_start', 'sink'),
                    ]:
                        metrics[key] = [int(x[end]) - int(x[start]) for x in marks]
                runs.append((metrics, sum(map(float, user_sys)), int(memory), unique))

            def summarize(number, group):
                row = dict(batch=batch, rate=rate, backend=backend, round=number)
                for key in group[0][0]:
                    values = sorted(v for metrics, *_ in group for v in metrics[key])
                    row[key + '_us'] = median(values) / 1000
                    if key in ('full', 'partial', 'final_hop'):
                        row[key + '_p95_us'] = values[ceil(len(values) * .95) - 1] / 1000
                if not traced:
                    row['cpu_s'] = round(median(cpu for _, cpu, *_ in group), 4)
                if retention:
                    row['unique_addresses'] = median(run[3] for run in group)
                row['min_mib'] = min(run[2] for run in group)
                return row

            paired[backend] = [summarize(n, [run]) for n, run in enumerate(runs, 1)]
            rows.extend(paired[backend])
            rows.append(summarize('all', runs))
        if candidate in paired:
            keys = ('final_hop_us', 'publish_us', 'after_return_us') if traced else (
                'full_us', 'full_p95_us', 'partial_us', 'partial_p95_us', 'cpu_s')
            for key in keys:
                delta = [v[key] - c[key] for v, c in zip(paired[candidate], paired[control])]
                print(rate, key, candidate, 'minus', control, round(median(delta), 4),
                      'lower', sum(d < 0 for d in delta), '/', rounds, file=sys.stderr)
writer = csv.DictWriter(sys.stdout, list(rows[0]) + ['cpu_s'], lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
