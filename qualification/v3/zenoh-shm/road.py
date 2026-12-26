"""Reuse the qualified Autoware road graph, including Buffer view audits."""
from collections import Counter
import csv
import json
import os
from pathlib import Path
import re
import shutil
import sys

from results import save, summarize

fixture = Path(os.environ['FIXTURE']).resolve()/'graph'
# Keep the original 0A diagnostic independent of the expanded matrix.
runner = fixture.parent/'before-zenoh-shm/graph'
if not runner.exists():
    runner = fixture
sys.path.insert(0,str(runner))
from graph import launch

out = Path(os.environ['OUT']).resolve()
road = out/'road'
road.mkdir(exist_ok=True)
os.chdir(road)
arms = {'pilot':'p5', 'default':'zenoh', 'shm':'zenoh'}
orders = [('pilot','default','shm'), ('shm','pilot','default'), ('default','shm','pilot')]


def prepare():
    for f in ('rootfs','road-prefix','image'):
        shutil.copyfile(fixture/f, f)
    for f in ('p5','scripts'):
        Path(f).symlink_to(fixture/f)
    shutil.copytree(fixture/'bench','bench')
    # Record traffic between container startup and child shutdown, outside callbacks.
    p = Path('bench/measure.py')
    s = (runner/'bench/measure.py').read_text().replace('process = subprocess.Popen',"""loopback = Path('/sys/class/net/lo/statistics/tx_bytes')
start_bytes = int(loopback.read_text())
process = subprocess.Popen""")
    p.write_text(s.replace('sys.exit(process.returncode)',"""Path('/logs/loopback').write_text(str(int(loopback.read_text()) - start_bytes))
sys.exit(process.returncode)"""))
    # The loader must run after sourcing Lyrical so that libzenohc is resolved.
    p = Path('bench/work')
    p.write_text(p.read_text().replace('source install/local_setup.bash','''source install/local_setup.bash
if [[ $TRACE == yes ]];then export LD_PRELOAD=/trace.so;fi'''))
    script = (runner/'container').read_text()
    assert script.count('--shm-size 1g')==1
    Path('container').write_text(script.replace('--shm-size 1g',
      '--shm-size 1g --ulimit memlock=536870912:536870912 -e ZENOH_CONFIG_OVERRIDE -e TRACE -v "$OUT/install/zenoh_shm_trace/lib/libtrace.so:/trace.so:ro"'))


def proof(dest):
    counts = Counter()
    for f in (dest/'road').glob('*.log'):
        for line in f.read_text(errors='replace').splitlines():
            m=re.search(r'PROOF (publish|receive) (\d+) ([01]) (\d+) (\S+)',line)
            if not m or 'PointCloud2' not in m[5]:
                continue
            direction,size,shared,length,key=m.groups()
            assert length == ('0' if shared=='0' else size)
            counts[direction,key.split('/sensor_msgs')[0],int(shared)]+=1
    print(dest,counts,flush=True)
    return counts


def run(smoke):
    failures = []
    for k,order in enumerate(orders[:1] if smoke else orders,1):
        for grid in (['coarse'] if smoke else (['fine','coarse'] if k%2 else ['coarse','fine'])):
            for a in (order if grid=='fine' else reversed(order)):
                label='smoke' if smoke else 'measure'
                os.environ['TRACE']='yes' if smoke and a!='pilot' else 'no'
                if a=='shm':
                    os.environ['ZENOH_CONFIG_OVERRIDE']='transport/shared_memory/enabled=true'
                else:
                    os.environ.pop('ZENOH_CONFIG_OVERRIDE',None)
                if smoke:
                    os.environ['SYNC_AUDIT']='1'
                else:
                    os.environ.pop('SYNC_AUDIT',None)
                folder=Path(label)/a
                if (out/'STOP').exists():
                    raise RuntimeError('stopped')
                print(label,k,grid,a,flush=True)
                if not launch(folder,k,'road-'+grid,arms[a],6 if smoke else 60):
                    failures.append([a,grid,k])
                    continue
                dest=folder/f'{k}-road-{grid}'/arms[a]
                if smoke and a!='pilot':
                    counts=proof(dest)
                    assert counts
                    for (role,topic,flag),count in counts.items():
                        if a=='default':
                            assert flag==0
                    if a=='shm':
                        assert sum(n for (role,topic,flag),n in counts.items() if role=='receive' and flag)>0
    assert not failures, failures
    if smoke:
        Path('smoke/passed').touch()


def report():
    blocks={}
    rows=[]
    for k in range(1,4):
        for grid in ('fine','coarse'):
            for arm,stack in arms.items():
                dest=Path('measure')/arm/f'{k}-road-{grid}'/stack
                result=json.loads((dest/'result.json').read_text())
                stats={'cpu_s':result['cpu_s'],'loopback_bytes':int((dest/'loopback').read_text())}
                for name,(n,mid,tail) in result['metrics'].items():
                    assert n==120
                    stats[name+'50_ms']=mid/1000
                    stats[name+'95_ms']=tail/1000
                for log in (dest/'road').glob('*.log'):
                    content=log.read_text(errors='replace')
                    assert 'PROOF ' not in content and 'Error creating' not in content
                blocks[k,grid,arm]=stats
                rows.append(dict(block=k,case=grid,arm=arm,**stats))
    save('road-rounds.csv',rows)
    save('road-paired.csv',summarize(blocks,range(1,4),arms))


if sys.argv[1]=='smoke':
    if not Path('container').exists():
        prepare()
    run(True)
elif sys.argv[1]=='measure':
    assert Path('smoke/passed').exists()
    run(False)
    report()
else:
    report()
