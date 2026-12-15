"""Sensitivity to the resize outliers observed in the earlier loan experiment."""
from pathlib import Path
from statistics import median, quantiles
import csv


def stats(path, start):
    with path.open() as stream:
        times = [int(ns)/1000 for i, ns in csv.reader(stream) if int(i) >= start]
    return median(times), quantiles(times, method='inclusive', n=100)[94]


with open('windows.csv', 'w') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(['hz','round','endpoint','start','p50_delta_us','p95_delta_us'])
    for hz in (10,50):
        for i in range(1,9):
            for suffix in ('', '-tap'):
                for start in (10,15):
                    paths = [Path(f'crop/{arm}-loan-branched-{hz}-{i}{suffix}.csv')
                             for arm in ('base', 'pipe')]
                    if not all(p.exists() for p in paths):
                        continue
                    a,b = [stats(p,start) for p in paths]
                    writer.writerow([hz,i,suffix[1:] or 'sink',start,
                                     *[round(y-x,3) for x,y in zip(a,b)]])
