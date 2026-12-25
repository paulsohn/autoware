import os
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


from run import validate

root = Path(sys.argv[1])
root.mkdir()
pilot = Path('p5').resolve().parent.parent
monitor = s.Monitor(True)
arms = sys.argv[2:] or ['native','p5','C']
with (pilot/'qualification.lock').open('a') as lock, (root/'host').open('w') as host, (root/'times.csv').open('x') as report:
    s.fcntl.flock(lock,s.fcntl.LOCK_EX|s.fcntl.LOCK_NB)
    writer = csv.writer(report, lineterminator='\n')
    writer.writerow('round hz arm before_ioctl_us to_receive_us receive_ioctl_us post_receive_us delivery_us to_ready_us dispatch_us markers'.split())
    for i in range(3):
        for hz,size in [(10,4194304),(50,65536)]:
            for arm in arms[i:]+arms[:i]:
                s.require(not (root/'STOP').exists(),'Stopped')
                monitor.check(host)
                name = f'{i}-{hz}-{arm}'
                target = root/name
                mode = 'image' if arm=='native' else 'view'
                print(name,flush=True)
                with (root/(name+'.log')).open('w') as log:
                    s.subprocess.run(['bash','trace-container',arm,f'micro-{mode}-{hz}-{size}',str(target),'60'],
                                     env=dict(os.environ,STACK='native' if arm=='native' else 'p5'),
                                     stdout=log,stderr=s.subprocess.STDOUT,check=True)
                monitor.check(host)
                validate(target, arm, mode, hz)
                writer.writerow([i,hz,arm,*analyze(target)])
                report.flush()
    print('Validated', 6 * len(arms), 'diagnostic launches')
