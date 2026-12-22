"""Run matched Pilot 5 qualification blocks on the frozen Lyrical fixture."""
import csv
import fcntl
import hashlib
import itertools
import json
import re
import shutil
import statistics as st
import subprocess
import sys
import time
from pathlib import Path

from monitor import Monitor, read

ARMS = ('p4', 'p5', 'native', 'cyclone', 'zenoh')
# Each consecutive pair reverses the full order. Rotate the primary arms
# across pairs so each occupies each position among the three twice.
ORDERS = [
    ('p4', 'p5', 'native', 'cyclone', 'zenoh'),
    ('zenoh', 'cyclone', 'native', 'p5', 'p4'),
    ('cyclone', 'p5', 'native', 'p4', 'zenoh'),
    ('zenoh', 'p4', 'native', 'p5', 'cyclone'),
    ('native', 'zenoh', 'p4', 'cyclone', 'p5'),
    ('p5', 'cyclone', 'p4', 'zenoh', 'native'),
]
CASES = [
    'micro-scalar-10-8', 'micro-scalar-50-8', 'micro-path-50-64', 'micro-path-50-512',
    'micro-image-50-65536', 'micro-image-10-4194304',
    *[f'cloud-{executor}-{hz}-{mode}' for executor, hz, mode in
      itertools.product(('single', 'cie'), (10, 50), ('plain', 'group'))],
    'cloud-cie-10-view', 'cloud-cie-50-view', 'cloud-cie-10-loan', 'cloud-cie-50-loan',
    'crop-straight-10', 'crop-straight-50', 'crop-branched-10', 'crop-branched-50',
    'sync-nominal', 'sync-regions', 'sync-fast', 'sync-pressure', 'road-fine', 'road-coarse',
]
SMOKE = ['micro-path-50-64', 'cloud-cie-50-group', 'cloud-single-10-plain',
         'cloud-cie-50-loan', 'cloud-cie-10-view', 'crop-branched-50', 'sync-fast', 'sync-pressure', 'road-coarse', 'micro-scalar-10-8', 'micro-image-50-65536']


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def metrics(folder, arm, case, frames):
    usage = json.loads((folder / 'usage.json').read_text())
    libs = usage['hashes']
    prefix = Path(arm if arm in ('p4', 'p5', 'native') else 'p4')
    for path, sha in libs.items():
        if path.startswith('/ws/'):
            require(digest(prefix / path[4:]) == sha, path)
    required = {'native': 'libagnocast_client.so', 'cyclone': 'librmw_cyclonedds_cpp.so',
                'zenoh': 'librmw_zenoh_cpp.so'}.get(arm, 'librmw_agnocast.so')
    names = {Path(path).name for path in libs}
    require(required in names, (folder, names))
    if arm in ('p4', 'p5', 'native'):
        require({'libagnocast_heaphook.so', 'libagnocast.so'} <= names, (folder, names))
    if arm in ('p4', 'p5'):
        require(not {'librmw_cyclonedds_cpp.so', 'librmw_zenoh_cpp.so'} & names, names)
    result = {}
    def add(key, ns):
        require(ns and min(ns) >= 0, key)
        result[key] = [len(ns), st.median(ns)/1000, st.quantiles(ns, n=100, method='inclusive')[94]/1000]
    if case.startswith('cloud'):
        for layout in (['ipc','fanout','mixed'] if case.endswith('group') else ['separate']):
            root = folder / 'cloud' / layout
            source = rows(root / 'source.csv')
            require(len(source) == frames, root)
            hz = int(case.split('-')[2])
            if frames == 60:
                rate = 49e9 / (int(source[-1]['ready_ns']) - int(source[10]['ready_ns']))
                require(abs(rate/hz - 1) < .05, (folder, rate))
            readers = ['reader'] + {'fanout':['second'], 'mixed':['recorder']}.get(layout, [])
            for reader in readers:
                data = rows(root / (reader + '.csv'))
                require(len(data) == frames, root)
                for stamp in ('ready','copy'):
                    values = [int(r[stamp+'_ns'])-int(s['ready_ns']) for r,s in zip(data,source)]
                    add(f'{layout}/{reader}/{stamp}', values[10 if frames == 60 else 1:])
    elif case.startswith('micro'):
        path, = (folder / 'sweep').glob('*.csv')
        data = rows(path)
        require([int(r['frame']) for r in data] == list(range(60)), folder)
        if arm in ('p4', 'p5') and 'image' not in case:
            expected = '1' if 'scalar' in case else '0'
            require(all(r['same_storage'] == expected for r in data), (case, expected))
        for field in ('delivery_ns','total_ns'):
            add(field, [int(r[field]) for r in data[10:]])
    elif case.startswith('road'):
        path = folder/'road'
        road = json.loads((path/'result.json').read_text())
        with (path/'sent.csv').open() as f:
            sent = {stamp:int(start) for kind,stamp,start,_ in csv.reader(f) if kind == 'lidar'}
        require(len(sent) == len(road['frames']) == (120 if frames == 60 else 20), folder)
        for stage,column in [('cloud',0),('cluster',3),('tracker',5)]:
            add(stage, [row[column]-sent[t] for t,row in road['frames'].items()])
    elif case.startswith('crop'):
        for suffix in (['','-tap'] if 'branched' in case else ['']):
            with (folder / ('output'+suffix+'.csv')).open() as f:
                data = list(csv.reader(f))
            require([int(r[0]) for r in data] == list(range(60)), folder)
            add(suffix or 'delivery', [int(r[1]) for r in data[10:]])
    else:
        log = folder.with_suffix('.log').read_text()
        data = re.findall(r'\bsample,(\d+),(\w+),(\d+)', log)
        require([int(r[0]) for r in data] == list(range(24)) and
                'verified 24 synchronized clouds' in log, folder)
        if case == 'sync-pressure':
            require(int(data[-1][2]) > 300_000_000, 'missing slow sink backlog')
        for group in ('all','full','partial'):
            add(group, [int(v) for i,g,v in data if int(i)>=2 and group in ('all',g)])
    return dict(metrics=result, cpu_s=usage['cpu_s'], peak_child_kib=usage['peak_child_kib'])


def summarize(root):
    collected = {}
    for p in sorted(root.glob('*/validated.json')):
        item = json.loads(p.read_text())
        for arm, record in item['results'].items():
            for key,(count,median,p95) in record['metrics'].items():
                collected.setdefault((item['case'], key), {}).setdefault(arm, {})[item['round']] = (
                    median, p95, record['cpu_s'], record['peak_child_kib'])
    with (root/'summary.csv').open('w') as f:
        writer = csv.writer(f)
        writer.writerow(['case','endpoint','arm','reference','pairs','p50_us','p95_us','cpu_s',
                         'peak_child_kib','ratio50','ratio95','cpu_ratio','rss_ratio'])
        for (case, key), arms in sorted(collected.items()):
            for arm, values in arms.items():
                for ref in ('p4','native'):
                    if ref not in arms or ref == arm:
                        continue
                    require(values.keys() == arms[ref].keys(), case)
                    ratios = [[v[i]/arms[ref][r][i] for r,v in values.items()] for i in range(4)]
                    writer.writerow([case,key,arm,ref,len(values),*map(st.median,zip(*values.values())),
                                     *map(st.median,ratios)])


def verify():
    subprocess.run(['sha256sum','--quiet','-c','inputs.sha256'],check=True)
    require(read('/sys/module/agnocast/refcnt') == '0', 'Driver busy')
    require(shutil.disk_usage('.').free > 6*1024**3, 'Need 6 GiB free')


def run(root, timed):
    monitor = Monitor(timed)
    cases = CASES if timed else SMOKE
    frames = 60 if timed else 6
    manifest = root/'inputs.sha256'
    require(manifest.read_bytes()==Path('inputs.sha256').read_bytes(), 'Fixture changed')
    verify()
    failures = []
    with (root/'host').open('a') as host:
        # Extend the rate with the uncertain Stage 4 tail independently.
        for i in range(24 if timed else 1):
            if i >= 6:
                cases = ['cloud-cie-50-loan']
            for case in cases if i%2==0 else reversed(cases):
                folder = root / f'{i}-{case}'
                checkpoint = folder/'validated.json'
                if checkpoint.exists():
                    continue
                if folder.exists():
                    folder.rename(root / ('partial-'+folder.name+'-'+str(time.time_ns())))
                folder.mkdir()
                block = {}
                for arm in ORDERS[i % 6]:
                    if case.startswith('road') and arm == 'native':
                        continue
                    if case.endswith(('view','loan')) and arm not in ('p4','p5'):
                        continue
                    if (root/'STOP').exists():
                        raise InterruptedError
                    monitor.check(host)
                    print(time.strftime('%FT%T'),i,case,arm,flush=True)
                    with (folder/(arm+'.log')).open('w') as log:
                        child = subprocess.Popen(['bash','container',arm,case,str(folder/arm),str(frames)],
                                                 stdout=log, stderr=subprocess.STDOUT)
                        try:
                            while child.poll() is None:
                                try:
                                    child.wait(3)
                                except subprocess.TimeoutExpired:
                                    monitor.check(host)
                        finally:
                            child.wait()
                    monitor.check(host)
                    require(read('/sys/module/agnocast/refcnt') == '0', 'Driver busy')
                    try:
                        require(child.returncode == 0, f'See {log.name}')
                        block[arm] = metrics(folder/arm, arm, case, frames)
                    except (RuntimeError, ValueError, IndexError, KeyError, OSError) as error:
                        # Keep the raw failure and withhold the entire matched block.
                        # Host guard failures remain fatal outside this handler.
                        print('FAILED', log.name, error, flush=True)
                        (folder/'failure').write_text(f'{arm}: {error}\n')
                        failures.append(folder.name)
                        break
                    # Both recording probes verify payloads before successful exit.
                    for bag in (folder/arm/'road/bag').glob('*.mcap'):
                        bag.unlink()
                    for bag in (folder/arm/'cloud/mixed/bag').glob('*.mcap'):
                        bag.unlink()
                if (folder/'failure').exists():
                    continue
                temp = folder/'pending'
                temp.write_text(json.dumps(dict(case=case,round=i,results=block),allow_nan=False))
                temp.replace(checkpoint)
    verify()
    summarize(root)
    require(not failures, f'Failed blocks: {failures}')
    checks = list(root.glob('*/validated.json'))
    require(len(checks) == (6*len(CASES)+18 if timed else len(SMOKE)), 'incomplete matrix')
    print('Validated',len(checks),'blocks',flush=True)


if __name__ == '__main__':
    action = sys.argv[1]
    lock = open('../qualification.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if action == 'check':
        verify()
        Monitor(True).check(sys.stdout)
        sys.exit(0)
    root = Path(sys.argv[2])
    status = root/'status'
    require(action in ('run','rehearse'), action)
    status.write_text('RUNNING\n')
    try:
        run(root, action == 'run')
    except BaseException:
        status.write_text('INCOMPLETE\n')
        raise
    status.write_text('COMPLETE\n')
