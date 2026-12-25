"""Matched same-process interval sweep. Run in build/image."""
import csv,fcntl,os,random,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from run import Monitor,validate,require

def matrix(trial):
    rng=random.Random(1701+trial)
    gaps=[20,50,100,130,200]*10
    rng.shuffle(gaps)
    return [100]*9+gaps

def read(path):
    return [list(map(int,line.split())) for line in path.read_text().splitlines()]

def record(folder,trial,label,pulse,gaps):
    native=label=='native'
    validate(folder,'native' if native else 'C','image' if native else 'view',10)
    rx,tx=read(folder/'raw1'),read(folder/'raw0')
    require(len(rx)==len(tx)==60, folder)
    require(all(r[8]==4 and t[8]==8 for r,t in zip(rx,tx)),folder)
    if label=='diag':
        require(len({r[7] for r in rx})==1,folder)
        log,=folder.glob(f'markers-*-{rx[0][7]}')
        marks=[line.split() for line in log.read_text().splitlines()]
    for j in range(10,60):
        callback=rx[j][0]
        start,publish=tx[j][1:3]
        interval=(publish-tx[j-1][2])/1e6
        gap=gaps[j-1]
        require(abs(interval-gap)<5,(folder,j,gap,interval))
        quiet=(publish-rx[j-1][9])/1e6
        require(quiet>0,folder)
        lead=(start-tx[j][9])/1e6 if pulse else 0
        if pulse: require(0<lead<5,(folder,j,lead))
        row=dict(trial=trial,label=label,pulse=pulse,frame=j,gap=gap,interval=interval,
                 quiet=quiet,lead=lead,prep=(publish-start)/1000,delivery=(callback-publish)/1000,
                 total=(callback-start)/1000,prewait='',dispatch='',posttake='')
        if label=='diag':
            marks_in_frame=[(k,int(t)) for k,t,*_ in marks if publish<int(t)<=callback]
            wait=max(t for k,t in marks_in_frame if k=='rmw_return')
            take,=[t for k,t in marks_in_frame if k=='rmw_take']
            require(wait<take,folder)
            row.update(prewait=(wait-publish)/1000,dispatch=(take-wait)/1000,posttake=(callback-take)/1000)
        yield row

def execute(root,controls):
    monitor=Monitor(True)
    with (Path('p5').resolve().parent.parent/'qualification.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        root.mkdir()
        with (root/'host').open('w') as host,(root/'frames.csv').open('w') as out:
            writer=None
            launches=0
            for trial in range(3 if controls else 6):
                gaps=matrix(trial)
                arms=['native','C','diag']
                pulses=[0,4,5] if controls else [0]
                for pulse in pulses[trial:]+pulses[:trial]:
                    for label in arms[trial%3:]+arms[:trial%3]:
                        require(not (root/'STOP').exists(),'stop')
                        monitor.check(host)
                        native=label=='native'
                        folder=root/f'{trial}-{pulse}-{label}'
                        print(time.strftime('%T'),folder,flush=True)
                        env=dict(os.environ,SCANS='2',PINNED='1',GAPS=' '.join(map(str,gaps)),STACK='native' if native else 'p5')
                        for key in ('PULSE_CPU','TRACE_VIEW','DISPATCH_CPU'):env.pop(key,None)
                        if pulse:env['PULSE_CPU']=str(pulse)
                        if label=='diag': env['TRACE_VIEW']='1'
                        args=['bash','gap-container','native' if native else 'C',
                              'micro-'+('image' if native else 'view')+'-10-4194304',str(folder),'60']
                        with folder.with_suffix('.log').open('w') as log:
                            subprocess.run(args,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
                        monitor.check(host)
                        data=list(record(folder,trial,label,pulse,gaps))
                        if not writer:
                            writer=csv.DictWriter(out,fieldnames=list(data[0]),lineterminator='\n')
                            writer.writeheader()
                        writer.writerows(data)
                        out.flush()
                        launches+=1
            print('Validated',launches,'launches')
if __name__=='__main__':execute(Path(sys.argv[1]),sys.argv[2:]==['pulse'])
