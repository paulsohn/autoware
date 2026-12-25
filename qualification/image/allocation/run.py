"""Functional checks only. Discard elapsed times on a shared host."""
import csv,fcntl,os,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from run import validate,require

def lines(f):
    return [list(map(int,line.split())) for line in f.read_text().splitlines()]

root=Path(sys.argv[1])
with (Path('p5').resolve().parent.parent/'qualification.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    root.mkdir()
    with (root/'counts.csv').open('w') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow('arm depth hold trial frame borrow_faults fill_faults publish_faults released live pages_new'.split())
        for trial,(depth,hold) in enumerate([(4,1),(1,1),(1,0),(8,1),(4,0),(4,1)]):
            for arm in ['native','C']:
                if (root/'STOP').exists(): raise InterruptedError
                folder=root/f'{trial}-{arm}'
                mem=int(next(l for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable')).split()[1])
                require(mem>8388608,mem)
                print(folder,mem//1024,'MiB available',flush=True)
                native=arm=='native'
                env=dict(os.environ,SCANS='2',DEPTH=str(depth),GAPS=' '.join(['40']*59),STACK='native' if native else 'p5')
                for key in ('TRACE_VIEW','DROP_PREVIOUS','PINNED','PULSE_CPU'):env.pop(key,None)
                if not hold:env['DROP_PREVIOUS']='1'
                mode='image' if native else 'view'
                with folder.with_suffix('.log').open('w') as log:
                    subprocess.run(['bash','allocation-container',arm,f'micro-{mode}-25-4194304',str(folder),'60'],
                                   env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
                validate(folder,arm,mode,25)
                releases,tx,rx=[lines(folder/name) for name in ('release','raw0','raw1')]
                require(len(releases)==len(tx)==len(rx)==60,folder)
                pending={}
                seen=set()
                for i,((addr,*released),t,r) in enumerate(zip(releases,tx,rx)):
                    require(addr not in pending and addr!=0,addr)
                    base=r[5]
                    require(all(abs(base-old)>=4194304 for _,old in pending.values()),(folder,i))
                    pages=set(range(base//4096,(base+4194303)//4096+1))
                    new=len(pages-seen)
                    seen.update(pages)
                    pending[addr]=(i,base)
                    old=[pending.pop(p)[0] for p in released]
                    writer.writerow([arm,depth,hold,trial,i,t[0],t[3],t[9],':'.join(map(str,old)),len(pending),new])
                stream.flush()
