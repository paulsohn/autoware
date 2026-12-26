"""Summarize transport evidence and launch medians. Run from the evidence directory."""
from collections import Counter
import re
import csv
import statistics as st
from pathlib import Path

def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))

def save(name, rows):
    with open(name,'w') as f:
        w = csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

evidence = []
for label in ('control','events-control','events','cie','dynamic'):
    data = read(Path(label)/'results.csv')
    assert len(data) == (6 if label == 'dynamic' else 7)
    for row in data:
        assert int(row['validated']) == 12
        shared = row['mode']=='iox'
        fixed = row['case']=='scalar'
        assert int(row['raw']) == 12 * (fixed and shared)
        assert int(row['serialized']) == 12 * (not fixed and shared)
        evidence.append(dict(run=label,**row))
save('ingress.csv',evidence)

launches = []
for k in range(1,5):
    for arm in ('stock','udp','iox','pilot'):
        p = Path(f'{k}-{arm}')
        assert (p/'passed').exists()
        network = dict(csv.reader((p/'network.csv').open()))
        cpu = list(csv.reader((p/'cpu.csv').open()))
        assert len(cpu) == 2 + (arm=='pilot')
        for case,user,system in cpu:
            samples = read(p/(case+'.csv'))
            assert len(samples)==60
            row = dict(round=k,arm=arm,case=case,loopback_bytes=int(network[case]),
                       cpu_s=round(float(user)+float(system),6))
            for key in ('delivery','total'):
                times = [int(x[key])/1000 for x in samples[10:]]
                row[key+'50_us']=round(st.median(times),3)
                row[key+'95_us']=round(st.quantiles(times,n=100,method='inclusive')[94],3)
            launches.append(row)
save('launches.csv',launches)
summary=[]
for case in ('path-512-50','image-4194304-50','imageView-4194304-50'):
    for arm in ('stock','udp','iox','pilot'):
        group=[r for r in launches if r['case']==case and r['arm']==arm]
        if not group:
            continue
        assert len(group)==4
        summary.append(dict(arm=arm,case=case,**{k:round(st.median(r[k] for r in group),4)
            for k in list(group[0])[3:]}))
save('summary.csv',summary)

crop = Path('crop')
for field in ('output','output-tap'):
    with (crop/(field+'.csv')).open() as f:
        assert [int(row[0]) for row in csv.reader(f)]==list(range(60))
text=(crop/'proof.log').read_text()
rows = Counter(re.findall(r'^PSMX rt/(input|stage1|output) (\w+) (\d+)', text, re.M))
assert rows == {('input','serialized','524484'):60, ('stage1','serialized','262340'):120,
                ('output','serialized','262340'):60}
assert text.count('crop_input views=0 copies=60') == 2
save('crop.csv',[dict(topic=topic,state=state,size=size,count=n)
                 for (topic,state,size),n in sorted(rows.items())])
probes = []
for arm in ('iox','udp'):
    data = read(Path('faults-'+arm)/'allocator.csv')
    assert len(data)==4
    probes.extend(data)
save('allocator.csv', probes)
