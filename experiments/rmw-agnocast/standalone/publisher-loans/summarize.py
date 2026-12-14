import csv
from math import ceil
from statistics import median

with open('frames.csv') as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 3840
for stream in ('fixed', 'variable'):
    for mode in ('copy', 'loan'):
        arm = [r for r in rows if r['stream'] == stream and r['mode'] == mode]
        warm = [r for r in arm if int(r['frame']) >= 18]
        assert len(warm) == 888
        print(stream, mode, 'transfers', sum(int(r['transfer']) for r in warm))
        for metric in ('prepare_ns', 'publish_call_ns', 'delivery_ns', 'total_ns'):
            values = sorted(int(r[metric]) / 1000 for r in warm)
            print(metric, round(median(values), 1), round(values[ceil(.95 * len(values))-1], 1))
        print('round medians', [round(median(int(r['total_ns']) for r in warm
                                            if int(r['round']) == i) / 1000, 1) for i in range(1, 5)])
