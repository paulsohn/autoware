from pathlib import Path
from collections import defaultdict
import re

root=Path(__file__).parent
def read(name):
    path=root/(name+'.txt')
    if not path.exists(): path=root/(name+'.log')
    text=path.read_text()
    assert not re.search(r'ERROR|FATAL|guard stop|runtime error|^oom\w* [1-9]',text,re.M)
    assert 'Minimum host MemAvailable:' in text
    return text
def samples(text):
    groups=defaultdict(list)
    for line in text.splitlines():
        if line.startswith('sample '):
            _,pid,phase,*vals=line.split()
            groups[pid].append((phase,*map(int,vals)))
    return groups
for run in ['phases','control','separate']:
    text=read(run)
    frames=int(text.splitlines()[0].split()[2])
    n=0 if run=='control' else frames*3//256
    for i in range(4):
        assert f'writer {i} sent {frames} recovered {n}\n' in text
        assert f'fast {i} received {frames} latest {frames} retained 1\n' in text
        assert re.search(rf'slow {i} received \d+ latest {frames} retained \d+',text)
    data=samples(text)
    assert len(data)==(4 if run=='separate' else 1)
    print(run, 'pid phase seq live_MiB blocks backed_MiB free_backed_MiB small_MiB')
    for pid,records in data.items():
        traffic=[r for r in records if r[0] in ('normal','pressure')]
        assert len(traffic)==16
        for phase,seq,used,blocks,free,largest,backed,reusable,small in records:
            assert used+free+64==16<<30
            if phase in ['normal','pressure','closed','reuse','idle']:
                print(pid,phase,seq,round(used/2**20,4),blocks,round(backed/2**20,3),
                      round(reusable/2**20,3),round(small/2**20,3))
        assert len({r[2:4] for r in traffic})==1
        closed=next(r for r in records if r[0]=='closed')
        for r in records:
            if r[0] in ('returned','idle'): assert r[2:6]==closed[2:6]
text=read('churn')
print('path depth retained_MiB extra_blocks deleted received')
runs=re.split(r'^run (\w+) (\d+)\n',text,flags=re.M)
assert len(runs)==37
for i in range(1,len(runs),3):
    mode,depth,block=runs[i:i+3]
    depth=int(depth)
    groups=samples(block)
    assert len(groups)==1
    records=next(iter(groups.values()))
    initial=records[0]
    match=re.search(r'result \w+ depth \d+ deleted (\d+) received (\d+)',block)
    deleted,received=map(int,match.groups())
    assert received==(256 if mode=='take' else 0)
    if mode=='native': assert deleted==256-depth*32
    if mode=='cancel': assert deleted==256
    for row in records[3:]:
        expected=0 if mode=='cancel' else depth*(1 if mode=='steady' else row[1])
        assert expected*2**20<=row[2]-initial[2]<=expected*(2**20+1024)
    assert records[-1][0]=='shutdown'
    print(mode,depth,round((records[-1][2]-initial[2])/2**20,4),
          records[-1][3]-initial[3],deleted,received)
