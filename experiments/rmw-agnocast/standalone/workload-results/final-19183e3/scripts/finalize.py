from pathlib import Path
import csv, re, os, json, statistics, collections
from analyze import read,write
import sys
sys.path.insert(0,'../broad-629a9d6')
from road import summarize

rows=[]
changes=[]
signatures={}
for log in ('series.log','repeat-fine.log'):
    for tag in re.findall(r'^20\S+ (\S+)',Path(log).read_text(),re.M):
        d=Path(tag)
        arm,grid,trial=tag.split('-')
        maps=d.with_suffix('.maps').read_text()
        so={'native':'native','cpp':'e'}.get(arm,'network')
        for suffix in ('.so','-crop.so'):
            inode=Path('../broad-629a9d6/universe/'+so+suffix).stat().st_ino
            assert f'{inode} ' in maps
        if arm=='cpp':
            assert f"{os.stat('fixed.so').st_ino} " in maps
            expected='views=0 copies=855' if 'plain' in tag else 'views=855 copies=0'
            assert 'sync_input '+expected in (d/'graph.log').read_text()
        result=summarize(d)
        if 'plain' in tag:
            result['run']=tag.replace('cpp-','cpu-')
        rows.append(result)
        if result['checked']:
            assert 'MCAP 285 825 ' in d.with_suffix('.check').read_text()
            shift=int((d/'shift').read_text())
            frames=json.loads((d/'result.json').read_text())['frames']
            sig={int(k)-shift:(v[1],v[4],v[6]) for k,v in frames.items()}
            assert len(sig)==285
            ref=signatures.setdefault(grid,sig)
            diff=sum(ref.get(k)!=v for k,v in sig.items())
            changes.append([tag,diff])
assert len(rows)==24
write('all-road.csv',' '.join(rows[0]),[x.values() for x in rows])
write('counts.csv','run changed_signatures',changes)
print('Valid road launches',len(changes),'changed signatures',sum(x[1] for x in changes))
for logfile in ['monitor.log','sweep.vmstat','repeat.vmstat']:
    idle=[int(l.split()[14]) for l in Path(logfile).read_text().splitlines() if l.split() and l.split()[0].isdigit()][1:]
    print(logfile,len(idle),min(idle),statistics.median(idle))
mem=[int(n) for glob in ['*.log','*.check','paths/*.log','sync/*.log','crop/*.log'] for path in Path().glob(glob)
     for n in re.findall(r'Minimum host MemAvailable: (\d+)',path.read_text())]
print('Minimum sampled available MiB',min(mem))
