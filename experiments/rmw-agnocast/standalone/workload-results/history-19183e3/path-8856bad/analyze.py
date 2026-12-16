"""Attribute each sample by the thread entering Reader::admit, never by poll order."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median, quantiles
import sys

root = Path(__file__).resolve().parent
work = Path.home() / 'workspace/autoware-buffer-clean/build/early/generic/path-8856bad/paths'
groups = defaultdict(list)
runs = []
frames = []


def stats(values):
    return [round(median(values),3), round(quantiles(values,n=100,method="inclusive")[94],3)]


def write(name, fields, rows):
    with (root/name).open('w') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(fields.split())
        out.writerows(rows)


def analyze(p):
    arm,kind,trial = p.stem.split('-')
    placement = 'pinned' if int(trial)>8 else 'free'
    log = p.with_suffix('.log').read_text()
    assert "Verified benchmark libraries" in log and "Minimum host" in log
    n,usr,sys_time,_ = list(csv.reader(Path(str(p)+'-resources.csv').open()))[1]
    values = [int(v) for _,v in csv.reader(p.with_suffix('.csv').open())]
    assert int(n)==len(values)==60
    row = [arm,kind,trial,*stats([v/1000 for v in values[10:]]),round(float(usr)+float(sys_time),5)]
    if kind=='plain':
        runs.append(row+['']*7)
        return
    events = []
    for line in p.with_suffix('.trace').read_text().splitlines():
        t,label,tid,cpu = line.split()
        events.append((int(t),label,tid,int(cpu)))
    events.sort()
    clocks = list(csv.reader(p.with_suffix('.clocks').open()))
    assert len(clocks)==60
    steps = []
    for i,(start,end,_) in enumerate(clocks):
        start,end = int(start), int(end)
        assert end-start==values[i]
        if i<10:
            continue
        window = defaultdict(list)
        for t,label,tid,cpu in events:
            if start<=t<start+10_000_000:
                window[label].append((t,tid,cpu))
        for key in ('publish','published','admit','wait','notify'):
            assert len(window[key])==1,(p,i,key,window)
        send,done,admit,wait,notify = [window[k][0] for k in ('publish','published','admit','wait','notify')]
        role = 'executor' if admit[1]==wait[1] else 'worker'
        wake = [e for e in window['poll' if role=='executor' else 'worker'] if e[1]==admit[1] and e[0]<=admit[0]]
        assert wake,(p,i,window)
        wake = wake[-1]
        boundaries = [start,send[0],wake[0],admit[0],notify[0],wait[0],end]
        spans = [(b-a)/1000 for a,b in zip(boundaries,boundaries[1:])]
        assert min(spans)>=0,(p,i,window)
        measures = [*spans,(done[0]-send[0])/1000,(end-start)/1000]
        steps.append(measures)
        groups[placement,arm,role].append(measures)
        groups[placement,arm,'all'].append(measures)
        frames.append([arm,trial,i,role,send[2],admit[2],wait[2],*measures])
    runs.append(row+[sum(f[3]=='executor' for f in frames[-50:]),*[round(median(col),3) for col in zip(*steps)][:6]])


for i in range(1,int(sys.argv[1])+1):
    for arm in ('base','candidate'):
        for kind in ('trace','plain'):
            analyze(work/f'{arm}-{kind}-{i}')

stages = 'pre_publish publish_to_wake acquire admit notify_to_wait dispatch'
write('runs.csv','arm kind trial p50_us p95_us cpu_s executor_wins '+stages,runs)
write('frames.csv','arm trial index winner sender_cpu admit_cpu wait_cpu '+stages+' publish_duration total',frames)
for key,rows in sorted(groups.items()):
    print(*key,len(rows),*[round(median(col),3) for col in zip(*rows)])
for placement in ('free','pinned'):
    for kind in ('plain','trace'):
        cells = {}
        for arm in ('base','candidate'):
            subset = [r[3:6] for r in runs if r[:2]==[arm,kind] and (int(r[2])>8)==(placement=='pinned')]
            if not subset:
                break
            cells[arm] = subset
            print(placement,arm,kind,*[round(median(col),4) for col in zip(*subset)])
        if len(cells)==2:
            delta=[c[0]-b[0] for b,c in zip(cells['base'],cells['candidate'])]
            print('paired p50',round(median(delta),3),sum(x>0 for x in delta),len(delta))
