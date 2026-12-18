"""Reconcile run-level results, separating timing from delivery checks."""
import csv
import hashlib
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path
import numpy as np

out=Path(__file__).resolve().parent
f=Path('../autoware-buffer-clean/build/early/generic/compose18')
trials=[]
checks=[]
failures=[]
def read(path):
    return path.read_text(errors='replace') if path.exists() else ''
def row(stage,n,median,p95):
    trials.append([case,arm,layout,ownership,trial,stage,n,round(median,6),round(p95,6),round(cpu,5)])
def samples(stage,values):
    assert values and min(values)>0
    row(stage,len(values),*np.percentile(np.asarray(values)/1e6,[50,95]))
def write(name,header,data):
    with (out/(name+'.csv')).open('w') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(header.split())
        writer.writerows(sorted(data))

for path in sorted(f.glob('*.ok')):
    tag=path.stem
    case,arm,layout,ownership,trial=tag.split('-')
    directory=f/tag
    mapped=(f/(tag+'.mapped')).read_text().split()
    assert mapped[:3]==[tag,arm,'D4B462B6C139F3CCA296C16']
    bag=''
    if case in ('fine','coarse','sustained'):
        key,count,bag=path.read_text().split()
        directory=f/key
        count=int(count)
        log=read(directory/'graph.log')
        if case=='sustained':
            info=read(f/(tag+'.log'))
            assert 'bag=600/600' in info
            cpu=sum(map(float,re.search(r'cpu_driver_stream_s=([\d.]+) cpu_children_s=([\d.]+)',info).groups()))
            with (directory/'samples.csv').open() as s:
                data=list(csv.DictReader(s))
            assert [int(x['seq']) for x in data]==list(range(600))
            for parity,stage in enumerate(['full','partial']):
                samples(stage,[int(x['tracked_ns']) for x in data[20+parity::2]])
        else:
            info=read(f/(key+'.check'))
            assert 'MCAP 285 ' in info
            cpu=float(re.search('CPU seconds ([0-9.]+)',info)[1])
            metrics=re.findall(r'(\w+) ms median/p95/max \[([^\]]+)\]',info)
            assert len(metrics)==5
            for stage,data in metrics: row(stage,285,*map(float,data.split()[:2]))
    else:
        info=json.loads((directory/'result.json').read_text())
        count,cpu=info['ipc'],info['cpu']
        log=''.join(read(p) for p in directory.glob('host*.log'))
        if case.startswith(('straight','branch')):
            for stage in ['sink']+(['tap'] if case.startswith('branch') else []):
                data=[list(map(int,r.split(','))) for r in read(directory/(stage+'.csv')).splitlines()]
                assert [r[0] for r in data]==list(range(60))
                samples(stage,[r[1] for r in data[10:]])
        else:
            data=re.findall(r'sample,(\d+),(\w+),(\d+)',read(directory/'sink.log'))
            assert len(data)==24
            for stage in ['full','partial']:
                samples(stage,[int(age) for seq,kind,age in data if int(seq)>=4 and kind==stage])
            if case=='record':
                assert 'MCAP verified 24' in read(f/(tag+'.log'))
                with next((directory/'bag').glob('*.mcap')).open('rb') as s:
                    bag=hashlib.file_digest(s,'sha256').hexdigest()
    assert (count>0)==(layout=='ipc')
    hosts=re.findall(r'HOST ready nodes=(\d+)',log)
    assert len(hosts)==(1 if layout!='sep' else sum(map(int,hosts))) and hosts,tag
    audit=re.search(r'sync_input views=(\d+) copies=(\d+)',log)
    checks.append([tag,mapped[3],len(hosts),count,*(audit.groups() if audit else ('','')),bag])
write('trials','case arm layout ownership trial stage frames median_ms p95_ms cpu_s',trials)
write('checks','tag matched_processes hosts ipc_calls sync_views sync_copies bag_sha256',checks)
groups=defaultdict(list)
for case,arm,layout,ownership,trial,stage,n,median,p95,cpu in trials:
    groups[case,arm,layout,ownership,stage].append((median,p95,cpu))
write('summary','case arm layout ownership stage runs median_ms p95_ms cpu_s',
      [[*key,len(data),*(round(statistics.median(v),6) for v in zip(*data))] for key,data in groups.items()])
print(len(checks),'validated launches')

# Enumerate planned cells independently of the pass markers.
cases = 'straight10 straight50 branch10 branch50 nominal double record sustained fine coarse'.split()
arms = ['native', 'candidate', 'cyclone', 'zenoh']
layouts = ['sep','off','ipc']
cells = [(a,l,'cpu') for a in arms for l in layouts if (a,l)!=('native','ipc')]
cells += [('candidate',l,'view') for l in layouts[:2]]
expected = {f'{c}-{a}-{l}-{o}-{n}' for c in cases for a,l,o in cells for n in [1,2]}
assert {r[0] for r in checks} <= expected
for tag in sorted(expected - {r[0] for r in checks}):
    case,arm,layout,own,n=tag.split('-')
    key = tag
    if case in ('fine','coarse'):
        key = '-'.join(['cpp' if arm=='candidate' else arm,case,layout+own+n])
    directory = f/key
    info = read(f/(tag+'.log'))
    log = read(directory/'graph.log')
    def stamps(name):
        return [r.split(',')[0] for r in read(directory/name).splitlines()]
    sent = stamps('edge-sent.csv')
    received = stamps('edge-received.csv')
    missing = ' '.join(str(i) for i,v in enumerate(sent,1) if v not in set(received))
    reasons = [r for r in info.splitlines() if 'Error:' in r or 'Exception:' in r]
    ipc=sum(map(int,re.findall(r'HOST ipc=(\d+)',log)))
    failures.append([tag,len(sent),len(received),missing,ipc,reasons[-1] if reasons else 'inspect log'])
write('failures','tag sent received missing_one_based ipc_calls diagnostic',failures)
print(len(failures),'without pass markers')
assert len(checks)+len(failures)==260
labels = {'native':'Native Agnocast','candidate':'rmw_agnocast','cyclone':'Cyclone DDS','zenoh':'Zenoh'}
lines = ['# Composition results', '',
         'Each cell shows median / p95 latency in milliseconds, aggregated across two runs by taking the median of each statistic. A single pass is marked 1/2. Failed runs contribute no timing. See [delivery checks](checks.csv) and [failures](failures.csv).','']
for case in cases:
    stages = ['tracker','cloud','cluster','view','copy'] if case in ('fine','coarse') else (
        ['sink','tap'] if case.startswith('branch') else ['sink'] if case.startswith('straight') else ['full','partial'])
    lines += ['## '+case,'','Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on',
              '---|---|---:|---:|---:']
    for stage in stages:
        for a,o in [('native','cpu'),('candidate','cpu'),('candidate','view'),('cyclone','cpu'),('zenoh','cpu')]:
            line=[stage,labels[a]+(' with views' if o=='view' else '')]
            for layout in layouts:
                if (a,layout,o) not in cells:
                    line.append('—')
                    continue
                values=groups.get((case,a,layout,o,stage),[])
                if not values:
                    line.append('Failed 2/2')
                    continue
                line.append(' / '.join(f'{statistics.median(v):.3f}' for v in list(zip(*values))[:2])+(' (1/2)' if len(values)==1 else ''))
            lines.append(' | '.join(line))
    lines.append('')
if all((f/(tag+'.log')).exists() for tag in expected):
    (out/'RESULTS.md').write_text('\n'.join(lines))
