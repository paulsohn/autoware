"""Adapt successful runs to the historical per-frame analyzer without altering raw evidence."""
from pathlib import Path
import csv,json,re,subprocess,sys,tempfile
q=Path(__file__).resolve().parent
u=Path('../autoware-buffer-clean/build/early/generic/dec18').resolve()
o=Path('build/composition/dec')
dest=q/'results'
dest.mkdir(exist_ok=True)
with (dest/'composition.csv').open('w') as f:
    subprocess.run([sys.executable,q/'composition.py'],stdout=f,check=True)
road=[]
with tempfile.TemporaryDirectory() as tmp:
    for completed in u.glob('*.ok'):
        tag=completed.stem
        case,arm,n=tag.rsplit('-',2)
        detail=next((mode for mode in ('loan','cpu','view') if n.startswith(mode)),None)
        group=arm+'_'+detail if detail else arm
        log=u/'logs'/(tag+'.log')
        if case in ('fine','coarse'):
            base=('cpp' if arm=='candidate' else arm)+'-'+case+'-'+n
            check=(u/(base+'.check')).read_text()
            assert 'MCAP 285 ' in check
            cpu=re.search(r'CPU seconds ([\d.]+)',check)[1]
            for kind,data in re.findall(r'(\w+) ms median/p95/max \[([^\]]+)\]',check):
                road.append([case,group,n,kind,*data.split(),cpu])
            continue
        if case=='churn':
            assert 'single_first=0' in log.read_text()
            continue
        name=case.replace('straight','crop').replace('saturation','pressure')
        key=group+'-'+n
        if case.startswith('path'):
            name='path'
            key=arm+'-'+case[4:]+'-'+n
        d=Path(tmp)/name
        d.mkdir(exist_ok=True)
        if name=='path':
            for item in (u/'paths').glob(key+'.*'):
                (d/item.name).symlink_to(item)
            (d/(key+'-resources.csv')).symlink_to(u/'paths'/(key+'-resources.csv'))
        else:
            (d/(key+'.log')).symlink_to(log)
            if case=='sustained':
                (d/key).symlink_to(u/tag)
            if case.startswith(('straight','branched')):
                for item in (u/'crop').glob('*-'+tag+'*.csv'):
                    (d/(key+item.name.split(tag)[1])).symlink_to(item)
    subprocess.run([sys.executable,q.parent/'standalone/analyze-final.py',tmp,dest],check=True)
with (dest/'road.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow('case arm trial stage median_ms p95_ms max_ms cpu_s'.split())
    w.writerows(sorted(road))
with (dest/'gateway.csv').open('w') as f:
    import numpy as np
    w=csv.writer(f,lineterminator='\n')
    w.writerow('network direction hz record trial delivered median_ms p95_ms cpu_s'.split())
    for result in sorted(o.glob('g-*/passed')):
        p=result.parent
        if p.name.endswith('-0'):continue
        data=json.loads((p/'ns.json').read_text())
        assert len(data)==110
        w.writerow([*p.name.split('-')[1:],len(data),*np.round(np.percentile(data[10:],[50,95])/1e6,5),(p/'cpu').read_text()])
# The historical analyzer cannot see road failures, whose check is a separate process.
with (dest/'failures.csv').open('a') as f:
    w=csv.writer(f,lineterminator='\n')
    for check in sorted(u.glob('*.check')):
        arm,kind,n=check.stem.split('-')
        data=check.read_text()
        if 'CPU seconds ' not in data:
            w.writerow([kind,arm,n,data.splitlines()[-2]])
