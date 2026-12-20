"""Validate per-message identities first, then compare matched graph quantiles."""
import csv
import itertools
import json
from pathlib import Path
import sys
import numpy as np

root = Path(sys.argv[1])
smoke = (sys.argv[2:] == ['smoke'])
blocks, frames, skip = (1,12,2) if smoke else (6,60,10)
arms = ['native','cie','single']
cases = [(0,k,hz) for k,hz in itertools.product(['scalar','imu','path','image'],[10,50])]
cases += [(1,'scalar',50),(1,'path',10)]
rows = []
usage = []
runtime = json.loads((root/'runtime.json').read_text())
assert runtime['status']=='ready' and runtime['srcversion']=='A4F95CFDB5923B6F25E2BA4'

def traces(path, kind):
    return [list(map(int,s.split()[1:])) for s in path.read_text().splitlines() if s.startswith(kind+' ')]

def validate(block,pin,kind,hz,traced,arm):
    key=f'{block}-{pin}-{kind}-{hz}-{traced}-{arm}'
    d=root/key
    proc=json.loads((d/'process.json').read_text())
    for stage,paths in proc['maps'].items():
        assert '/ws/install/agnocast_transport/lib/libagnocast.so' in paths
        assert '/ws/libagnocast_heaphook.so' in paths
        assert ('/ws/install/arrival_trace/lib/libarrival.so' in paths)==bool(traced)
        assert ('/ws/install/agnocastlib/lib/libagnocast_client.so' in paths)==(arm=='native')
        assert ('/ws/install/rmw_agnocast/lib/librmw_agnocast.so' in paths)==(arm!='native')
        usage.append([key,stage,*proc['usage'][stage]])
    tx,rx=[np.loadtxt(d/f'bench_{s}',dtype=np.int64) for s in (0,1)]
    assert tx.shape==rx.shape==(frames,9),key
    rate=1e9*(frames-1)/(tx[-1,2]-tx[0,2])
    assert abs(rate/hz-1)<(.15 if smoke else .05),(key,rate)
    if traced:
        pubs=traces(d/'trace0','P')
        received=traces(d/'trace1','R')
        ready=traces(d/'trace1','W')
        assert len(pubs)==len(received)==frames,key
        ids=[p[0] for p in pubs]
        assert ids==[r[0] for r in received] and len(set(ids))==frames,key
    for i in range(skip,frames):
        prep,t0=map(int,tx[i,1:3])
        t5=int(rx[i,0])
        assert prep<=t0<t5,key
        item=dict(graph=key,index=i,callback_cpu=rx[i,8],same_storage=int(tx[i,6]==rx[i,5]),
                  prep_ns=t0-prep,delivery_ns=t5-t0,total_ns=t5-prep)
        if traced:
            entry,t1,return_time,_,_,cpu=pubs[i]
            _,begin,t3,wake,tid,rcpu=received[i]
            assert t0<=t1<=begin<=t3<=t5,(key,i,t0,t1,begin,t3,t5)
            item.update(entry=entry,source_cpu=cpu,receive_cpu=rcpu,
                        path='same' if tid==rx[i,7] else 'handoff',
                        publish_front_ns=t1-t0,publish_ioctl_ns=return_time-t1,
                        to_receive_ns=begin-t1,receive_ioctl_ns=t3-begin,post_receive_ns=t5-t3)
            if t1<=wake<=begin:
                item.update(to_wait_return_ns=wake-t1,wait_to_receive_ns=begin-wake)
            if arm!='native':
                hits=[w[1] for w in ready if t3<=w[1]<=t5 and w[4]==rx[i,7]]
                if len(hits)==1:
                    item.update(to_ready_ns=hits[0]-t3,dispatch_ns=t5-hits[0])
        rows.append(item)
    return np.percentile((rx[skip:,0]-tx[skip:,2])/1000,[50,95])

def write(name,header,data):
    with (root/name).open('w') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(header)
        writer.writerows(data)

summary=[]
for pin,kind,hz in cases:
    a=np.array([[[validate(b,pin,kind,hz,tr,arm) for arm in arms] for tr in [0,1]]
                for b in range(blocks)])
    for i,arm in enumerate(arms):
        raw=a[:,0,i,:]
        summary.append([pin,kind,hz,arm,*np.median(raw,0),*np.median(raw/a[:,0,0,:],0),
                        *np.median(raw-a[:,0,0,:],0),*np.median(a[:,1,i,:]/raw,0)])
write('summary.csv','pinned kind hz arm median_us p95_us ratio50 ratio95 delta50_us delta95_us trace50_ratio trace95_ratio'.split(),summary)
fields=list(dict.fromkeys(k for row in rows for k in row))
write('frames.csv',fields,([r.get(k,'') for k in fields] for r in rows))
write('resources.csv','graph stage cpu_seconds voluntary involuntary'.split(),usage)
stages=[]
for prefix in sorted(set(r['graph'].split('-',1)[1] for r in rows if 'path' in r)):
    selected=[r for r in rows if r['graph'].split('-',1)[1]==prefix]
    for path in ('same','handoff'):
        subset=[r for r in selected if r['path']==path]
        for col in fields:
            if not col.endswith('_ns'):continue
            values=[r[col] for r in subset if col in r]
            if values:
                stages.append([prefix,path,col[:-3],len(values),len(subset),*np.percentile(np.array(values)/1000,[50,95])])
write('stages.csv','case path interval samples eligible median_us p95_us'.split(),stages)
print('Validated',len(usage)//2,'graphs and',len(rows),'post-warmup messages')
# Each block contributes equally to the paired deltas and resource medians.
resources=[]
for pin,kind,hz in cases:
    for arm in arms:
        for stage in ['0','1']:
            keys={f'{b}-{pin}-{kind}-{hz}-0-{arm}' for b in range(blocks)}
            samples=[r[2:] for r in usage if r[0] in keys and r[1]==stage]
            assert len(samples)==blocks
            resources.append([pin,kind,hz,arm,stage,*np.median(samples,axis=0)])
write('resource_medians.csv','pinned kind hz arm stage cpu_seconds voluntary involuntary'.split(),resources)
