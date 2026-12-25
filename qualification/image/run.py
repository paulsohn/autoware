import csv, fcntl, json, os, statistics as st, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from stage9 import Monitor, digest, require, rows

def validate(folder, arm, mode, hz):
    usage = json.loads((folder/'usage.json').read_text())
    for path, sha in usage['hashes'].items():
        if path.startswith('/ws/'):
            require(digest(Path(arm)/path[4:]) == sha, path)
    libs = {Path(p).name for p in usage['hashes']}
    native = arm == 'native'
    require({'libagnocast_heaphook.so', 'libagnocast.so',
             'libagnocast_client.so' if native else 'librmw_agnocast.so'} <= libs, libs)
    if not native:
        require(not {'librmw_cyclonedds_cpp.so','librmw_zenoh_cpp.so'} & libs, libs)
    path, = (folder/'sweep').glob('*.csv')
    data = rows(path)
    require([int(r['frame']) for r in data] == list(range(60)), folder)
    storage = [int(r['same_storage']) for r in data]
    require(storage == ([1]*60 if native else [0]+[int(mode=='view')]*59), storage)
    require(abs(float(data[0]['hz'])/hz - 1)<.05, data[0])
    metrics = {}
    for field in ('prep','delivery','total'):
        values = [int(r[field+'_ns'])/1000 for r in data[10:]]
        require(min(values)>=0, field)
        metrics[field+'50'] = st.median(values)
        metrics[field+'95'] = st.quantiles(values,n=100,method='inclusive')[94]
    return dict(metrics,cpu=usage['cpu_s'])

def run(root):
    lock = open(Path('p5').resolve().parent.parent/'qualification.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    monitor = Monitor(True)
    root.mkdir()
    order = ['native-image','p5-image','B-view','C-image','p5-view','B-image','C-view']
    if sys.argv[2:] == ["EF"]:
        order = ["native-image","C-view","E-view","F-view","C-image","F-image"]
    with (root/'host').open('w') as host, (root/'results.csv').open('w') as out:
        writer = None
        for i in range(6):
            j = i//2*2
            arms = order[j:]+order[:j]
            sizes = [(10,4194304),(50,65536)]
            if i%2:
                arms.reverse()
                sizes.reverse()
            for hz,size in sizes:
                for name in arms:
                    arm,mode = name.split('-')
                    folder = root/f'{i}-{hz}-{name}'
                    require(not (root/'STOP').exists(),'Stopped')
                    monitor.check(host)
                    print(time.strftime('%T'), folder, flush=True)
                    with folder.with_suffix('.log').open('w') as log:
                        with subprocess.Popen(['bash','image-container',arm,f'micro-{mode}-{hz}-{size}',str(folder),'60'],
                                              env=dict(os.environ,STACK='native' if arm=='native' else 'p5'),
                                              stdout=log, stderr=subprocess.STDOUT) as child:
                            while child.poll() is None:
                                try:
                                    child.wait(3)
                                except subprocess.TimeoutExpired:
                                    monitor.check(host)
                            require(child.returncode == 0, folder)
                    monitor.check(host)
                    row = dict(round=i,hz=hz,arm=name,**validate(folder,arm,mode,hz))
                    if writer is None:
                        writer = csv.DictWriter(out,fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    out.flush()
    print('Validated', 12 * len(order), 'launches')

if __name__ == '__main__':
    run(Path(sys.argv[1]))
