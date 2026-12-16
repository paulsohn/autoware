"""Fail closed on omitted launches, mismatched libraries or unexpected counts."""
import csv
import re
from pathlib import Path
from analyze import read,write

def match(path,pattern):
    result=re.search(pattern,Path(path).read_text())
    assert result, path
    return result.groups()

def contracts():
    path=Path('check.log')
    text=path.read_text()
    assert '100% tests passed, 0 tests failed out of 25' in text
    assert text.count('100% tests passed, 0 tests failed out of 1')==2
    assert 'Mixed and churn passed' in text and '100 rounds:' in text
    assert 'limited=1 ret=0 guard=1 reader=0' in text
    extra=Path('extra.log').read_text()
    assert '16/16' in extra and 'guard while notification is held: ready' in extra
    assert extra.count('callback_on_executor=0')==10
    assert extra.count('burst worker')==12
    rows=re.findall(r'^worker (\w+) (\d+) (\d+)$',extra,re.M)
    assert sum(int(x) for _,x,y in rows)==90 and all(x==y for _,x,y in rows)
    assert Path('fixtures.ok').exists()

def small():
    data=read('small.csv')
    assert len(data)==100
    expected=set()
    for arm in ('native','cyclone','cpp','zenoh','view','loan','cpu'):
        for case in ('straight','branched','branched-tap','path'):
            if case=='path' and arm in ('cpu','view','loan'): continue
            for rate in ('10','50'):
                for trial in ('1','2'):
                    expected.add((arm,case,rate,trial))
    for r in data:
        arm,case,hz,trial=[r[k] for k in ('stack','case','hz','trial')]
        expected.remove((arm,case,hz,trial))
        assert r['verified']=='60'
        if case=='path':
            name='e' if arm=='cpp' else arm
            actual=float(Path(f'paths/{name}-{hz}-{trial}.rate').read_text())
            if arm=='cpp': match(f'paths/e-{hz}-{trial}.log','Verified benchmark libraries')
        elif case.endswith('-tap'): continue
        else:
            p=Path(f'crop/{arm}-{case}-{hz}-{trial}.log')
            actual=float(match(p,r'source_rate_hz=([\d.]+)')[0])
            if arm=='loan':
                assert p.read_text().count('published_loans=60')==(2 if case=='straight' else 3)
        assert abs(actual/int(hz)-1)<.05
    assert not expected

def sync():
    rows=read('sync.csv')
    assert len(rows)==40
    for r in rows:
        if r['case']!='overflow':
            assert r['expected']==r['clouds']==r['metadata']==r['paired']
        if r['case']=='saturation':
            assert r['near']==r['far']=='32'
            path=f"sync/{r['stack']}-saturation-{r['trial']}.log"
            for key in ('second','competitor'):
                assert int(match(path,key+r'_cpu_ns=(\d+)')[0])>=850000000
        if r['stack']=='cpp':
            assert r['copies']=='0' and int(r['views'])>0

def road():
    rows=read('road.csv')
    assert len(rows)==20
    launches=[]
    for r in rows:
        name=r['run'].replace('cpu-','cpp-')
        maps=Path(name+'.maps').read_text()
        arm=name.split('-')[0]
        lib={'native':'native','cpp':'e'}.get(arm,'network')
        for suffix in ('.so','-crop.so'):
            assert str(Path('../broad-629a9d6/universe/'+lib+suffix).stat().st_ino)+' ' in maps
        counts=['','']
        if arm=='cpp':
            assert str(Path('fixed.so').stat().st_ino)+' ' in maps
            counts=list(match(name+'/graph.log',r'sync_input views=(\d+) copies=(\d+)'))
            assert counts==(['0','855'] if 'plain' in name else ['855','0'])
        if r['checked']=='1':
            match(name+'.check','MCAP 285 825 ')
        launches.append([name,r['checked'],*counts])
    write('road-audit.csv','tag passed views copies',launches)
if __name__=='__main__':
    contracts()
    small()
    sync()
    print('Contracts, small and sync audited')
    if Path('road.csv').exists() and len(read('road.csv'))==20:
        road()
        print('Road audited')
