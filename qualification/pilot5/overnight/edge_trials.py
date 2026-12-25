"""Paired Stage 9 extension. Run from stage9 with a new relative output directory."""
from pathlib import Path
import sys
import itertools
import statistics
sys.path.insert(0, str(Path.cwd()))
import stage9 as s

cases = ['image-10-4194304','image-50-65536','path-50-64','path-50-512','road-fine','road-coarse']


def summarize(ns):
    return [len(ns), statistics.median(ns)/1000,
            statistics.quantiles(ns,n=100,method='inclusive')[94]/1000]


def trial(case, label, folder):
    road = case.startswith('road')
    arm = 'native' if label == 'native' else 'p5'
    command = '../paired-road/container' if road else 'container'
    workload = case if road else 'micro-'+case.replace('image','view' if label=='view' else 'image')
    target = folder/label
    monitor.check(host)
    print(s.time.strftime('%FT%T'),folder,label,flush=True)
    with target.with_suffix('.log').open('w') as log:
        with s.subprocess.Popen(['bash',command,arm,workload,str(target),'60'],
                                stdout=log,stderr=s.subprocess.STDOUT) as process:
            while process.poll() is None:
                try:
                    process.wait(3)
                except s.subprocess.TimeoutExpired:
                    monitor.check(host)
    monitor.check(host)
    s.require(s.read('/sys/module/agnocast/refcnt')=='0','busy')
    s.require(process.returncode==0, log.name)
    if not road:
        return payload(target, arm, case, label)
    usage = s.json.loads((target/'usage.json').read_text())
    for path, digest in usage['hashes'].items():
        if path.startswith('/ws/'):
            s.require(s.digest(Path(arm)/path[4:])==digest,path)
    names = {Path(x).name for x in usage['hashes']}
    required = 'libagnocast_client.so' if arm=='native' else 'librmw_agnocast.so'
    s.require({required,'libagnocast_heaphook.so','libagnocast.so'} <= names,names)
    d = target/'road'
    def stamps(file):
        with (d/file).open() as f:
            return {t:list(map(int,v)) for t,*v in s.csv.reader(f)}
    tx,rx = stamps('edge-sent.csv'),stamps('edge-received.csv')
    frames = s.json.loads((d/'result.json').read_text())['frames']
    s.require(len(tx)==120 and tx.keys()==rx.keys()==frames.keys(),d)
    metrics = {}
    for key,src,col,base in [('ready',rx,0,1),('copy',rx,1,1),('cloud',frames,0,0),
                             ('cluster',frames,3,0),('tracker',frames,5,0)]:
        metrics[key] = summarize([src[t][col]-tx[t][base] for t in tx])
    for bag in (d/'bag').glob('*.mcap'):
        bag.unlink()
    return dict(metrics=metrics,cpu_s=usage['cpu_s'],peak_child_kib=usage['peak_child_kib'])


def payload(target, arm, case, label):
    # A view changes the subscriber's ownership contract, not the Image type.
    record = s.metrics(target, arm, 'micro-'+case, 60)
    data = s.rows(next((target/'sweep').glob('*.csv')))
    flags = [int(x['same_storage']) for x in data]
    expected = dict(native=[1]*60, view=[0]+[1]*59, p5=[0]*60)
    s.require(flags == expected[label], target)
    record['shared'] = sum(flags)
    record['metrics']['prep_ns'] = summarize([int(x['prep_ns']) for x in data[10:]])
    return record


if __name__ == '__main__':
    root = Path(sys.argv[1])
    monitor = s.Monitor(True)
    with open('../qualification.lock','a') as lock, (root/'host').open('a') as host:
        s.fcntl.flock(lock,s.fcntl.LOCK_EX|s.fcntl.LOCK_NB)
        s.verify()
        misses=[]
        for section in [cases[:4], cases[4:]]:
            for i in range(6):
                for case in section if i%2==0 else reversed(section):
                    folder=root/f'{i}-{case}'
                    folder.mkdir()
                    order=['native','p5']
                    if case.startswith('image'):
                        order=list(itertools.permutations([*order,'view']))[i]
                    elif i%2:
                        order.reverse()
                    results={}
                    for label in order:
                        if (root/'STOP').exists():
                            raise InterruptedError
                        try:
                            results[label]=trial(case,label,folder)
                        except (RuntimeError,ValueError,KeyError) as error:
                            print('FAILED',folder,label,error,flush=True)
                            misses.append((case,i,label))
                    (folder/'attempt.json').write_text(s.json.dumps(results))
        s.verify()
        print('FINISHED',misses)
