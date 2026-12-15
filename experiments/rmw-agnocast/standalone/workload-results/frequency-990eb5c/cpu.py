"""Attribute graph CPU deltas to surviving processes. Times in milliseconds."""
import csv
import json
from pathlib import Path
from collections import Counter
from statistics import median

def cpu(path):
    first,last=json.loads((path/'threads.json').read_text())
    groups=Counter()
    for tid,old in first.items():
        if tid not in last or last[tid][0]!=old[0]:
            continue
        name=first[old[0]][1]
        groups[name]+=(last[tid][2]-old[2])/1e6
    graph=json.loads((path/'result.json').read_text())['cpu_us']/1000
    groups['unattributed']=graph-sum(groups.values())
    groups['graph']=graph
    return groups

here=Path('road').resolve()
deltas={}
for root,mode in [(here.parents[1]/'placement-990eb5c/road','pin'),(here,'pinAuto'),(here,'pinFixed')]:
    for i in ('1','2'):
        a,b=[root/f'cpp-coarse-{mode}{arm}{i}' for arm in ('Base','Full')]
        if not (a.with_suffix('.ok').exists() and b.with_suffix('.ok').exists()):
            continue
        delta=cpu(b)
        delta.subtract(cpu(a))
        deltas[mode+i]=delta
with open('process.csv','w') as stream:
    writer=csv.writer(stream,lineterminator='\n')
    writer.writerow(['group',*deltas,'median_auto'])
    for name in sorted(set().union(*deltas.values())):
        values=[r[name] for r in deltas.values()]
        writer.writerow([name,*[round(x,2) for x in values],round(median(values[:4]),2)])
