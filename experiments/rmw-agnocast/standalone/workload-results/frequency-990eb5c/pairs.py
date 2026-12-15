from collections import defaultdict
import csv
from statistics import median
from analyze import write

with open('runs.csv') as stream:
    runs={r['tag']:r for r in csv.DictReader(stream)}
samples=defaultdict(dict)
with open('samples.csv') as stream:
    for row in csv.DictReader(stream):
        samples[row['tag']][row['frame']]=row
keys='cpu_s main_ms compute_ms voluntary delivery50 delivery95 computation50 computation95 send_tracker95 total50 total95'.split()
rows=[]
for mode in ('pinAuto','pinFixed'):
    for i in ('1','2'):
        a,b=[mode+arm+i for arm in ('Base','Full')]
        if a not in runs or b not in runs:
            continue
        assert samples[a].keys()==samples[b].keys()
        same=[k for k in samples[a] if samples[a][k]['points']==samples[b][k]['points']]
        delta=[round(float(runs[b][k])-float(runs[a][k]),4) for k in keys]
        rows.append([mode+i,*delta,round(delta[1]-delta[2],3),len(same)])
write('pairs','block '+' '.join(keys)+' residual_main_ms equal_point_counts',rows)
freq=[]
for tag,frames in samples.items():
    groups=defaultdict(list)
    for r in frames.values():
        groups['below4' if int(r['khz']) < 4000000 else 'above4'].append(float(r['cpu']))
    def mid(group):
        return round(median(group),4) if group else ''
    low,high=groups['below4'],groups['above4']
    freq.append([tag,len(low),mid(low),len(high),mid(high)])
write('frequency','tag below4_frames below4_cpu50 at_least4_frames at_least4_cpu50',freq)
matched=[]
for mode in ('pinAuto','pinFixed'):
    for i in ('1','2'):
        a,b=[mode+arm+i for arm in ('Base','Full')]
        if a not in runs or b not in runs:
            continue
        groups=defaultdict(list)
        for k,x in samples[a].items():
            y=samples[b][k]
            if x['points']!=y['points']:
                continue
            ratio=int(y['khz'])/int(x['khz'])
            key='within5' if 0.95<=ratio<=1.05 else ('lower' if ratio<.95 else 'higher')
            groups[key].append(float(y['cpu'])-float(x['cpu']))
        for key,vals in groups.items():
            matched.append([mode+i,key,len(vals),round(median(vals),4),round(sum(vals),3)])
write('matched','block candidate_frequency frames median_cpu_delta_ms sum_cpu_delta_ms',matched)
for mode in ('pinAuto','pinFixed'):
    by_clock=defaultdict(list)
    for i in ('1','2'):
        a,b=[mode+arm+i for arm in ('Base','Full')]
        if a not in runs or b not in runs:
            continue
        for k,x in samples[a].items():
            y=samples[b][k]
            if x['points']!=y['points'] or any(r['cpu_start']!=r['cpu_end'] for r in (x,y)):
                continue
            ratio=int(y['khz'])/int(x['khz'])
            by_clock['similar' if .95<=ratio<=1.05 else ('lower' if ratio<.95 else 'higher')].append(float(y['cpu'])-float(x['cpu']))
    for key,vals in by_clock.items():
        print(mode,key,len(vals),round(median(vals),4))
