"""Keep the frame and trial denominators visible in the published summaries."""
import csv,json,re
import numpy as np
from pathlib import Path
q=Path(__file__).resolve().parent
dest=q/'results'
o=Path('build/composition/dec')
u=Path('../autoware-buffer-clean/build/early/generic/dec18')
def write(name,header,rows):
    with (dest/name).open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(header.split())
        w.writerows(rows)
def stats(values):
    return np.round(np.percentile(values,[50,95]),4)

rows=[]
for file in sorted((o/'sweep').glob('*.csv')):
    arm,kind,size,hops,hz,n=file.stem.split('-')
    with file.open() as stream:
        samples=list(csv.DictReader(stream))
    assert len(samples)==60
    rows.append([arm,kind,size,hops,hz,n,len(samples),*stats([int(r['delivery_ns'])/1000 for r in samples[10:]]),
                 *stats([int(r['total_ns'])/1000 for r in samples[10:]]),samples[0]['cpu_s'],
                 sum(int(r['same_storage']) for r in samples) if samples[0]['same_storage'] else ''])
write('payload.csv','stack kind size hops hz trial frames median_us p95_us total_us total95_us cpu_s same_pointer',rows)
rows=[]
for f in sorted(u.glob('*.check')):
    out=f.with_suffix('')
    data=json.loads((out/'result.json').read_text())
    log=(out/'graph.log').read_text()
    check=f.read_text()
    counts=data['frames']
    status='pass' if 'MCAP 285 ' in check and 'CPU seconds ' in check else check.splitlines()[-2]
    rows.append([f.stem,status,len(counts),data.get('peak_bytes',''),next((l.split('sync_input ')[1] for l in log.splitlines() if 'sync_input ' in l),'')])
write('road-checks.csv','trial status frames peak_bytes sync_input',rows)
rows=[]
for file in [o/'host',o/'extended-host',o/'late-host',u/'host']:
    sampled=[list(map(float,line.split())) for line in file.read_text().splitlines()]
    offset=[r[1] for r in sampled]
    rows.append([file.parent.name+'/'+file.name,len(sampled),round(min(r[2] for r in sampled)/1024),round(max(offset)-min(offset),5)])
write('host.csv','log observations min_available_mib suspend_seconds',rows)
rows=[]
for log in sorted((u/'logs').glob('churn-*.log')):
    match=re.search(r'mode=(\w+) raw=(\d+)/(\d+) crop=(\d+) single_first=(\d+).*shutdown_ms=([\d.]+)',log.read_text())
    assert match and (u/(log.stem+'.ok')).exists(),log
    rows.append([log.stem,*match.groups()])
write('churn.csv','tag mode raw sent crop first shutdown_ms',rows)
rows=[]
for key in sorted(u.glob('*.ok')):
    tag=key.stem
    mapped=(u/(tag+'.mapped')).read_text().strip().split()
    assert mapped[0]==tag and mapped[2]=='D4B462B6C139F3CCA296C16'
    rows.append(mapped[:4]+[' '.join(mapped[4:])])
write('mapped.csv','tag stack driver processes libraries',rows)
rows=[]
for tag in sorted(o.glob('[cx]-*/passed')):
    folder=tag.parent
    if folder.name.split('-')[2]=='0':continue
    for output in sorted(folder.glob('*/*.json')):
        for lib,value in json.loads(output.read_text()).items():
            if Path(lib).name in ['libagnocast.so','libagnocast_heaphook.so','librcl.so','librclcpp.so','librmw_agnocast.so','libprobe.so','librmw_cyclonedds_cpp.so','librmw_zenoh_cpp.so']:
                rows.append((lib,value))
write('component-libraries.csv','path sha256',sorted(set(rows)))
