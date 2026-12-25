import csv,sys
from statistics import median, quantiles
from pathlib import Path

root=Path(sys.argv[1])
def rows(name):
    with (root/name).open() as f:
        return list(csv.DictReader(f))
data=rows('frames.csv')
pulses=sorted(set(int(r['pulse']) for r in data))
trials=6 if pulses==[0] else 3
assert len(data)==trials*len(pulses)*3*50
key=lambda r: tuple(r[k] for k in ('trial','label','pulse','frame'))
assert len(set(map(key,data)))==len(data)
idle={}
if (root/'idle.csv').exists():
    idle={key(r):r for r in rows('idle.csv')}
    assert idle.keys()==set(map(key,data))
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow('pulse gap arm frames delivery50 delivery95 total50 total95 prewait50 dispatch50 posttake50 C3_exit_pct C3_us50'.split())
for pulse in pulses:
    for gap in [20,50,100,130,200]:
        for label in ['native','C','diag']:
            block=[r for r in data if (int(r['pulse']),int(r['gap']),r['label'])==(pulse,gap,label)]
            assert len(block)==10*trials
            def stats(k):
                v=[float(r[k]) for r in block]
                return [round(median(v),2),round(quantiles(v,n=100,method='inclusive')[94],2)]
            out.writerow([pulse,gap,label,len(block),*stats('delivery'),*stats('total'),
                          *([stats(k)[0] for k in ['prewait','dispatch','posttake']] if label=='diag' else ['']*3),
                          *([round(100*sum(int(idle[key(r)]['C3_exits'])>0 for r in block)/len(block),1),
                            median(int(idle[key(r)]['C3_us']) for r in block)] if idle else ['',''])])
