import csv
import json
from pathlib import Path
from statistics import quantiles,median

def read(path):
    with path.open() as stream:
        return list(csv.reader(stream))

def percentiles(values):
    return [round(x/1e6,3) for x in (median(values), quantiles(values,n=100,method='inclusive')[94])]

def write(name,header,rows):
    with open(name+'.csv','w') as stream:
        w=csv.writer(stream,lineterminator='\n')
        w.writerow(header.split())
        w.writerows(rows)

threads, subscriptions, runs = [],[],[]
for marker in sorted(Path('road').glob('*.ok')):
    p=marker.with_suffix('')
    tag=p.name.split('-')[-1]
    before,after=json.loads((p/'threads.json').read_text())
    readers=read(p/'readers.csv') if (p/'readers.csv').exists() else []
    workers={r[1]:r[4] for r in readers}
    for tid,values in after.items():
        if tid not in before or before[tid][0]!=values[0]:
            continue
        ns,delay,switches,vol,invol=[a-b for a,b in zip(values[2:],before[tid][2:])]
        threads.append([tag,values[0],tid,values[1],workers.get(tid,''),round(ns/1e6,3),round(delay/1e6,3),vol,invol])
    for row in readers:
        if int(row[5])+int(row[7])>0:
            subscriptions.append([tag,*row])
    first={int(k):int(t) for k,t,*_ in read(p/"edge-sent.csv")}
    sent={int(k):int(t) for k,_,t,*_ in read(p/'edge-sent.csv')}
    rx={int(k):int(t) for k,t,*_ in read(p/'edge-received.csv')}
    data=json.loads((p/'result.json').read_text())
    frames={int(k):v for k,v in data['frames'].items()}
    assert len(sent)==285 and sent.keys()==rx.keys()==frames.keys()
    assert 'MCAP 285 825' in marker.with_suffix('.check').read_text()
    times=[]
    for series in ([rx[k]-sent[k] for k in sent],[v[3]-v[0] for v in frames.values()],[frames[k][5]-sent[k] for k in sent],[frames[k][5]-first[k] for k in sent]):
        times.extend(percentiles(series))
    runs.append([tag,round(data['cpu_us']/1e6,3),*times])
write('runs','tag cpu_s view50 view95 cloud_cluster50 cloud_cluster95 send_tracker50 send_tracker95 total50 total95',runs)
write('threads','tag pid tid name worker_topic cpu_ms delay_ms voluntary involuntary',threads)
write('subscriptions','tag pid worker last_executor node topic worker_attempts worker_samples executor_attempts executor_samples busy',subscriptions)
