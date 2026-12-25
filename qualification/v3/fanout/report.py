"""Validate paired fanout or direct-reader comparisons and report per-launch statistics."""
import csv
from pathlib import Path
import re
from statistics import median
import sys

mode, path = sys.argv[1:]
root = Path(path)
assert (root/'status').read_text().strip() == 'passed'
assert mode in ('fanout','direct')
values = {}
for i in range(1,5):
    for variant in (['base','packed'] if mode=='fanout' else ['base','direct']):
        for scenario in (['dual','cyclone','zenoh'] if mode=='fanout' else ['']):
            d=root/f'{i}-{variant}' if not scenario else root/f'{i}-{variant}-{scenario}'
            assert (d/'passed').exists()
            if scenario and scenario!='dual':
                text=(d/'output').read_text()
                assert all(f'{name} 60 MCAP frames verified' in text for name in ('local','network'))
                stats=(d/'gateway.log').read_text()
                assert 'export overwritten=0' in stats
                for role in ('source','destination'):
                    m=re.search(rf'stats role={role} samples=60 bytes=251661120 cpu_s=([0-9.]+)',stats)
                    assert m,d
                    values.setdefault((variant,scenario,role,'cpu_s','sum'),[]).append(float(m[1]))
            files=sorted(d.glob('*.csv'))
            assert len(files)==(2 if scenario else 5)
            for f in files:
                with f.open() as stream:
                    rows=list(csv.DictReader(stream))
                assert len(rows)==60
                if not scenario:
                    expected=int(variant=='direct')
                    assert f'verified direct={expected} topic=/payload_0' in f.with_suffix('.log').read_text()
                for metric in ('delivery','total','publish','admission','dispatch'):
                    measured=sorted(int(row[metric])/1000 for row in rows[10:])
                    assert measured[0] >= 0
                    for q,v in [('median',median(measured)),('p95',measured[47])]:
                        values.setdefault((variant,scenario,f.stem,metric,q),[]).append(v)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['arm','scenario','reader','metric','stat','value','paired_ratio','wins','r1','r2','r3','r4'])
for (variant,s,role,metric,q),xs in sorted(values.items()):
    assert len(xs)==4
    control=values['base',s,role,metric,q]
    ratio=median(x/y for x,y in zip(xs,control))
    w.writerow([variant,s,role,metric,q,round(median(xs),4),round(ratio,4),
                sum(x<y for x,y in zip(xs,control)),*(round(x,4) for x in xs)])
