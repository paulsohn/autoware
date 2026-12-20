import sys, csv, re, statistics
from pathlib import Path
import numpy as np
root=Path(sys.argv[1])
def extract(base,n):
    results={}
    def add(name,x):
        assert len(x) and min(x)>0,(name,x)
        results[name]=np.percentile(x,[50,95])/1000
    def rows(f):
        with f.open() as stream:return list(csv.DictReader(stream))
    files=list((base/'sweep').glob(f'native-*-{n}.csv'))
    assert len(files)==(15 if n else 2), files
    for f in files:
        r=rows(f)
        assert len(r)==60
        for col in ('delivery_ns','total_ns'):
            add(f.stem.rsplit('-',1)[0]+'/'+col[:-3],[int(v[col]) for v in r[10:]])
    for name in ['service','bridge','export8','import8','export131072','import131072']:
        r=re.findall(r'\bsample,(\d+),(\d+)',(base/f'{name}-{n}.log').read_text())
        assert [int(i) for i,v in r]==list(range(1,221 if name in ['service','bridge'] else 121)),name
        add(name,[int(v) for i,v in r[20:]])
    for rate in ([50,10] if n else [50]):
        for case in ('straight','branched'):
            for suffix in (['','-tap'] if case=='branched' else ['']):
                r=list(csv.reader((base/f'{case}{rate}-{n}{suffix}.csv').read_text().splitlines()))
                assert [int(v[0]) for v in r]==list(range(60))
                add(f'{case}{rate}{suffix}',[int(v[1]) for v in r[10:]])
        for ex in ['single','cie']:
            d=base/f'{ex}{rate}-{n}'
            assert (d/'passed').exists(),d
            for case in ['separate','ipc','mixed','fanout']:
                tx=rows(d/case/'source.csv')
                for reader in ['reader']+{'mixed':['recorder'],'fanout':['second']}.get(case,[]):
                    rx=rows(d/case/(reader+'.csv'))
                    assert len(tx)==len(rx)==(60 if n else 14)
                    for col in ['ready_ns','copy_ns']:
                        add(f'{ex}{rate}/{case}/{reader}/{col[:-3]}',[int(r[col])-int(t['ready_ns']) for t,r in zip(tx,rx)][10:])
    for case in ['nominal','double','regions','jitter','fast']:
        log=(base/f'{case}-{n}.log').read_text()
        r=re.findall(r'\bsample,(\d+),(\w+),(\d+)',log)
        assert len(r)==(30 if case=='jitter' else 24) and f'verified {len(r)} synchronized clouds' in log,(case,len(r))
        for group in ('all','full','partial'):
            add(case+'/'+group,[int(v) for i,g,v in r if int(i)>=2 and group in ('all',g)])
    assert len(results)==(105 if n else 52),len(results)
    return results

def read(n):
    a,b=[extract(root/str(n)/arm,n) for arm in 'AB']
    assert a.keys()==b.keys()
    return a,b
if __name__=='__main__':
    if len(sys.argv)>2:
        print('validated',len(read(int(sys.argv[2]))[0]),'paired metrics')
    else:
        pairs=[read(i) for i in range(1,9)]
        passed=0
        with (root/'comparison.csv').open('w') as stream:
            out=csv.writer(stream)
            out.writerow('metric A50_us B50_us A95_us B95_us median_ratio p95_ratio within_105'.split())
            for key in sorted(pairs[0][0]):
                data=np.array([[a[key],b[key]] for a,b in pairs])
                ratios=np.median(data[:,1,:]/data[:,0,:],axis=0)
                ok=max(ratios)<=1.05
                passed+=int(ok)
                out.writerow([key,*np.median(data,axis=0).T.flatten().round(4),*ratios.round(5),ok])
                if not ok:print(key,*ratios.round(4))
        print(f'{passed}/105 within 1.05 on both quantiles')
