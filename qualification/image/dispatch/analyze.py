"""Use the callback thread's ordered markers only. Keep wall and accounting probes distinct."""
import csv
from pathlib import Path
from statistics import median,quantiles
import sys

root=Path(sys.argv[1])
labels='rmw_return rcl_return select selected execute subscription create topic cpp_take rcl_take rmw_take'.split()
def samples(folder):
    callbacks=[list(map(int,line.split())) for line in (folder/'raw1').read_text().splitlines()]
    assert len(callbacks)==60
    last=0
    for i,rx in enumerate(callbacks):
        log,=folder.glob(f'markers-*-{rx[7]}')
        seq=[(row[0],*map(int,row[1:])) for row in map(str.split,log.read_text().splitlines())
             if last<int(row[1])<=rx[0]]
        last=rx[0]
        if i<10: continue
        seq=seq[max(j for j,e in enumerate(seq) if e[0]=='rmw_return'):]
        events=[e for e in seq if e[0] in labels]
        assert [e[0] for e in events]==labels,(folder,i,events)
        d={k:t for k,t,_,_ in seq}
        spans={(a+'-'+b):(d[b]-d[a])/1000 for a,b in zip(labels,labels[1:])}
        spans['wait_to_take']=(d['rmw_take']-d['rmw_return'])/1000
        spans['rcl_to_take']=(d['rmw_take']-d['rcl_return'])/1000
        if events[0][2]:
            spans['thread_cpu']=(events[-1][2]-events[0][2])/1000
            spans['switches']=events[-1][3]-events[0][3]
            spans['wall_minus_cpu']=spans['wait_to_take']-spans['thread_cpu']
        for a,b in [('rcl_return','notify'),('notify','checked'),('checked','worked'),
                    ('worked','select'),('rcl_return','release'),('release','released'),('released','notify'),('rcl_take','logging'),('logging','logged'),('logged','rmw_take')]:
            if a in d and b in d: spans[a+'-'+b]=(d[b]-d[a])/1000
        yield spans, rx[8]!=callbacks[i-1][8]

writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow('hz mode stage n median_us p95_us frames_with_switch'.split())
for hz in [10,50]:
    for mode in ['wall','cpu','detail']:
        folders=sorted(root.glob(f'*-{hz}-{mode}'))
        if not folders: continue
        entries=[pair for folder in folders for pair in samples(folder)]
        data=[row for row,_ in entries]
        for changed in (False,True):
            values=[row["wait_to_take"] for row,moved in entries if moved==changed]
            if values:
                writer.writerow([hz,mode,"changed_cpu" if changed else "same_cpu",len(values),round(median(values),3),"",""])
        assert len(data)==150
        for k in data[0]:
            if k=='switches': continue
            values=[r[k] for r in data]
            writer.writerow([hz,mode,k,len(data),round(median(values),3),
                             round(quantiles(values,n=100,method='inclusive')[94],3),
                             sum(r['switches']>0 for r in data) if k=='thread_cpu' else ''])
