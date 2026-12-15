"""Reconcile comparable uninstrumented coarse trials, preserving block boundaries."""
from pathlib import Path
import csv

def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))

previous=read(Path(__file__).resolve().parent.parent/'qualify-990eb5c/road.csv')
current=read(Path('runs.csv'))
keys=['view95','send_tracker95','total50','total95','cpu_s']
with open('paired.csv','w') as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(['block',*keys])
    for trial in (2,3):
        a,b=[next(row for row in previous if row['run']==f'cpp-coarse-{arm}{trial}') for arm in ('candidate','base')]
        writer.writerow([f'qualification{trial}',*[round(float(a[k])-float(b[k]),4) for k in ('view95','tracker95','total50','total95','cpu_s')]])
    for trial in (1,2):
        a,b=[next(row for row in current if row['tag']==f'{arm}{trial}') for arm in ('full','base')]
        writer.writerow([f'recheck{trial}',*[round(float(a[k])-float(b[k]),4) for k in keys]])
