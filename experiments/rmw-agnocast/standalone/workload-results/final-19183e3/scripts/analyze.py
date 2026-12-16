"""Summarize all attempts. Keep failed comparisons visible without ranking incomplete frames."""
import csv
from pathlib import Path
from statistics import median, quantiles
from collections import defaultdict
import re
import sys

def read(name):
    with Path(name).open() as f:
        return list(csv.DictReader(f))

def write(name,fields,rows):
    with open(name,'w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(fields.split())
        w.writerows(rows)

def pct(rows,key,p):
    return quantiles([float(x[key]) for x in rows], n=100, method='inclusive')[p-1]

def sweep():
    results=[]
    for p in sorted(Path('sweep').glob('*.log')):
        arm,kind,size,hops,hz,trial=p.stem.split('-')
        head=[arm,kind,size,hops,hz,trial]
        src=p.with_suffix('.csv')
        if not src.exists():
            results.append(head+['failed']+['']*13)
            continue
        rows=read(src)
        assert [int(r['frame']) for r in rows]==list(range(60))
        test=rows[10:]
        stats=[round(pct(test,key,p)/1000,3) for key in ('delivery_ns','total_ns','prep_ns') for p in (50,95,99)]
        addresses=[int(r['same_storage']) for r in rows if r['same_storage']]
        results.append(head+['pass',60,rows[0]['hz'],rows[0]['cpu_s'],sum(addresses) if addresses else '',*stats])
    write('payload.csv','stack kind size hops hz trial status frames observed_hz cpu_s same_storage delivery50 delivery95 delivery99 total50 total95 total99 prep50 prep95 prep99',results)

def grouped(rows,cols,stack,metric):
    groups=defaultdict(lambda:defaultdict(list))
    for r in rows:
        groups[tuple(r[k] for k in cols)][r[stack]].append(r)
    for case,g in sorted(groups.items()):
        def value(arm,field):
            return median(float(x[field]) for x in g[arm]) if g[arm] else None
        for m in metric:
            vals=[value(a,m) for a in ['native','cpp','cyclone','zenoh']]
            n,c,*nets=vals
            if not n or not c: continue
            yield [*case,m,*[round(x,4) if x else '' for x in vals],round(c/n,4),round(c-n,4),
                   *[round((x-c)/(x-n)*100,2) if x and x>n else '' for x in nets]]

def compare():
    end='stat native cpp cyclone zenoh ratio extra retained_cyclone_pct retained_zenoh_pct'
    if Path('payload.csv').exists():
        write('payload-comparison.csv','kind size hops hz '+end,
              grouped([r for r in read('payload.csv') if r['status']=='pass'],['kind','size','hops','hz'],'stack',['delivery50','delivery95','delivery99','total50','total95','cpu_s']))
    if Path('small.csv').exists():
        write('small-comparison.csv','case hz '+end,grouped(read('small.csv'),['case','hz'],'stack',['p50_us','p95_us','cpu_s']))
    if Path('road.csv').exists():
        rows=[]
        for r in read('road.csv'):
            if r['checked']=='1':
                r['arm'],r['grid'],_=r['run'].split('-')
                assert all(int(r[k])==285 for k in ['sent','received','tracked','recorded'])
                rows.append(r)
        write('road-comparison.csv','grid '+end,grouped(rows,['grid'],'arm',[s+'_p'+p+'_ms' for s in ('view','copy','tracker','total') for p in ('50','95')]+['cpu_s','peak_mib']))

def images():
    results=[]
    for arm in ('base','fixed'):
        samples=read(arm+'-images.csv')
        assert len(samples)==960
        for stream in ('fixed','variable'):
            for mode in ('copy','loan'):
                group=[s for s in samples if s['stream']==stream and s['mode']==mode]
                assert len(group)==240
                same=sum(int(s['transfer']) for s in group)
                assert same==(0 if mode=='copy' else 236 if stream=='fixed' else 120)
                results.append([arm,stream,mode,240,same,*[round(pct(group,k,p)/1000,3) for k in ('delivery_ns','total_ns') for p in (50,95)]])
    write('images.csv','arm stream mode frames same_storage delivery50_us delivery95_us total50_us total95_us',results)

if __name__=='__main__':
    for task in sys.argv[1:]:
        globals()[task]()
