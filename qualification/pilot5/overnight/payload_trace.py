"""Diagnostic tracing only, using the frozen Stage 9 probe and arrival library."""
import csv
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0,str(Path.cwd()))
import stage9 as s


def load(path, kind=None):
    lines = [line.split() for line in path.read_text().splitlines()]
    return [list(map(int, row[1:] if kind else row)) for row in lines if not kind or row[0]==kind]


def analyze(target):
    tx, rx = load(target/'raw0'), load(target/'raw1')
    publish = load(target/'trace0','P')
    receive = load(target/'trace1','R')
    waits = load(target/'trace1','W')
    s.require(len(tx)==len(rx)==len(publish)==len(receive)==60, target)
    ids = [p[0] for p in publish]
    s.require(len(set(ids))==60 and ids==[r[0] for r in receive], 'entry ID mismatch')
    values = []
    for i in range(10,60):
        t0 = tx[i][2]
        t1 = publish[i][1]
        t2, t3 = receive[i][1:3]
        t5 = rx[i][0]
        s.require(t0<=t1<=t2<=t3<=t5, 'timestamp order')
        hits = [w[1] for w in waits if t3<=w[1]<=t5]
        t4 = hits[0] if len(hits)==1 else None
        values.append([t1-t0,t2-t1,t3-t2,t5-t3,t5-t0,
                       t4-t3 if t4 else None,t5-t4 if t4 else None])
    return [round(median(v)/1000,3) if (v:=[n for n in column if n is not None]) else ''
            for column in zip(*values)] + [sum(row[-1] is not None for row in values)]


root = Path(sys.argv[1])
monitor = s.Monitor(True)
with open('../qualification.lock','a') as lock, (root/'host').open('a') as host, (root/'times.csv').open('x') as report:
    s.fcntl.flock(lock,s.fcntl.LOCK_EX|s.fcntl.LOCK_NB)
    s.verify()
    writer = csv.writer(report)
    writer.writerow('round case arm before_ioctl_us to_receive_us receive_ioctl_us post_receive_us delivery_us to_ready_us dispatch_us markers'.split())
    for i in range(3):
        for case in ('image-10-4194304','image-50-65536','path-50-64','path-50-512'):
            arms = ['native','p5','view'] if case.startswith('image') else ['native','p5']
            for label in arms[i%len(arms):]+arms[:i%len(arms)]:
                if (root/'STOP').exists():
                    raise InterruptedError
                monitor.check(host)
                arm = 'native' if label=='native' else 'p5'
                name = case.replace('image','view') if label=='view' else case
                target = root/f'{i}-{case}-{label}'
                print(s.time.strftime('%FT%T'),target,flush=True)
                with target.with_suffix('.log').open('w') as log:
                    s.subprocess.run(['bash','../paired-road/trace/container',arm,'micro-'+name,str(target),'60'],
                                     stdout=log,stderr=s.subprocess.STDOUT,check=True)
                monitor.check(host)
                s.metrics(target,arm,'micro-'+case,60)
                writer.writerow([i,case,label,*analyze(target)])
                report.flush()
    s.verify()
    print('COMPLETE')
