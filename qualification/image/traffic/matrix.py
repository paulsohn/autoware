import csv,fcntl,os,statistics as st,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from run import Monitor,validate,require

def limits():
    return tuple(int(Path(f'/sys/devices/system/cpu/cpufreq/policy{p}/scaling_{k}_freq').read_text())
                 for p in (4,20) for k in ('min','max'))

def check():
    monitor.check(host)
    require(limits()==initial,('limits changed',limits()))

def rows(path):
    return [tuple(map(int,l.split())) for l in path.read_text().splitlines()]

def launch(i,hz,scans,pin,label):
    require(not (root/'STOP').exists(),'stop')
    check()
    folder=root/f'{i}-{hz}-{scans}-{pin}-{label}'
    print(time.strftime('%T'),folder,flush=True)
    native=label=='native'
    arm='native' if native else 'C'
    mode='image' if native else 'view'
    env=dict(os.environ,SCANS=str(scans),STACK='native' if native else 'p5')
    for k in ('PINNED','TRACE_VIEW','DISPATCH_CPU'): env.pop(k,None)
    if pin: env['PINNED']='1'
    if label=='diag': env['TRACE_VIEW']='1'
    with folder.with_suffix('.log').open('w') as log:
        subprocess.run(['bash','traffic-container',arm,f'micro-{mode}-{hz}-4194304',str(folder),'60'],
                       env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    check()
    result=validate(folder,arm,mode,hz)
    rx,tx=rows(folder/'raw1'),rows(folder/'raw0')
    require(len(rx)==len(tx)==60,folder)
    if pin: require(all(r[8]==4 and t[8]==8 for r,t in zip(rx,tx)),folder)
    verify=[(r[9]-r[0])/1000 for r in rx[10:]]
    spans=[]
    if label=='diag':
        for tid in {r[7] for r in rx}:
            log,=folder.glob(f'markers-*-{tid}')
            marks=[line.split() for line in log.read_text().splitlines()]
            for j,r in enumerate(rx):
                if j<10 or r[7]!=tid:continue
                events=[(k,int(t)) for k,t,*_ in marks if rx[j-1][0]<int(t)<=r[0]]
                start=max(t for k,t in events if k=='rmw_return')
                end,=[t for k,t in events if k=='rmw_take']
                require(end>start,folder)
                spans.append((end-start)/1e3)
        require(len(spans)==50,folder)
    return dict(trial=i,hz=hz,scans=scans,pinned=pin,arm=label,**result,
                verify50=st.median(verify),wait50=st.median(spans) if spans else '',
                wait95=st.quantiles(spans,n=100,method='inclusive')[94] if spans else '')

root=Path(sys.argv[1])
fixed=sys.argv[2]=='fixed'
monitor=Monitor(True)
initial=limits()
require(initial==((3200000,)*4 if fixed else (1492514,5386028)*2),initial)
cases=[(10,0,1),(50,2,1),(10,2,1),(50,0,1)]
if not fixed: cases.extend([(10,1,1),(10,2,0),(10,0,0)])
with open(Path('p5').resolve().parent.parent/'qualification.lock','a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    root.mkdir()
    with (root/'host').open('w') as host,(root/'results.csv').open('w') as out:
        writer=None
        for i in range(3):
            ordered=cases[i:]+cases[:i]
            if i==1: ordered.reverse()
            for hz,scans,pin in ordered:
                arms=['native','C','diag']
                for label in arms[i:]+arms[:i]:
                    row=launch(i,hz,scans,pin,label)
                    if not writer:
                        writer=csv.DictWriter(out,fieldnames=list(row),lineterminator='\n')
                        writer.writeheader()
                    writer.writerow(row)
                    out.flush()
    print('Validated',len(cases)*9,'launches')
    (root/'complete').touch()
