import csv
import json
from pathlib import Path
from statistics import median,quantiles

def load(p,name):
    return json.loads((p/(name+'.json')).read_text())

def read(p,name):
    with (p/(name+'.csv')).open() as f:
        rows=[tuple(map(int,row)) for row in csv.reader(f)]
    result={k:v for k,*v in rows}
    assert len(result)==len(rows)==285
    return result

def stats(xs):
    return [round(median(xs),4),round(quantiles(xs,n=100,method='inclusive')[94],4)]

def write(name,keys,rows):
    with open(name+'.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(keys.split())
        w.writerows(rows)

metrics='publish delivery computation cpu response view send_tracker total'.split()
runs=[]
samples=[]
for marker in sorted(Path('road').glob('*.ok')):
    p=marker.with_suffix('')
    tag=p.name.split('-')[-1]
    assert 'MCAP 285 825' in marker.with_suffix('.check').read_text()
    data=load(p,'result')
    frames={int(k):v for k,v in data['frames'].items()}
    pub={int(k):v for k,v in load(p,'publisher').items()}
    cb=read(p,'callback')
    sent=read(p,'edge-sent')
    rx=read(p,'edge-received')
    assert cb.keys()==frames.keys()==pub.keys()==sent.keys()==rx.keys()
    before,after=load(p,'threads')
    pid,=[t for t,v in before.items() if v[0]==t and v[1]=='replay_cluster']
    pin=load(p,'placement')
    if tag.startswith('pin'):
        assert pin[pid]==[4] and pin['adapter']==[6]
        assert all(v==[5] for k,v in pin.items() if k not in (pid,'adapter'))
    else:
        assert len(pin[pid])==len(pin['adapter'])==32
    thread_ms,delay,_,vol,inv=[a-b for a,b in zip(after[pid][2:],before[pid][2:])]
    stages=[]
    cpus=[]
    freqs=[]
    migrations=0
    for i,k in enumerate(sorted(cb)):
        entry,start,end,posted,cpu,c0,c1,freq,width=cb[k]
        a,b,n,returned=pub[k]
        assert width==n and a<=entry<=start<=end<=posted and end<=returned and freq>0
        if tag.startswith('pin'):
            assert c0==c1==4
        migrations+=int(c0!=c1)
        cpus.append(c1)
        freqs.append(freq/1000)
        times=[(b-a)/1e6,(entry-a)/1e6,(end-start)/1e6,cpu/1e6,(returned-a)/1e6,
               (rx[k][0]-sent[k][1])/1e6,(frames[k][5]-sent[k][1])/1e6,(frames[k][5]-sent[k][0])/1e6]
        stages.append(times)
        samples.append([tag,i,n,c0,c1,freq,*[round(x,6) for x in times]])
    runs.append([tag,data['stats']['objects'],round(data['cpu_us']/1e6,3),round(thread_ms/1e6,2),round(delay/1e6,2),vol,inv,len(set(cpus)),migrations,round(median(freqs)),round(sum(x[3] for x in stages),2),*[q for col in zip(*stages) for q in stats(col)]])
write('runs','tag objects cpu_s main_ms delay_ms voluntary involuntary cores migrations mhz compute_ms '+' '.join(m+x for m in metrics for x in ('50','95')),runs)
write('samples','tag frame points cpu_start cpu_end khz '+' '.join(metrics),samples)
