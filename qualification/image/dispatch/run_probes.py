import csv, fcntl, os, subprocess, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from run import Monitor, validate

root=Path(sys.argv[1])

root.mkdir()
monitor=Monitor(True)
with open(Path('p5').resolve().parent.parent/'qualification.lock','a') as lock, (root/'host').open('w') as host, (root/'results.csv').open('w') as out:
    # One host fixture is shared by all dispatch cases.
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    writer=None
    plan=sys.argv[2] if len(sys.argv)>2 else 'baseline'
    modes={'baseline':['wall','base','cpu'],'detail':['detail'],'cross':['wall']}[plan]
    sizes=[(10,4194304),(50,65536)]
    if plan=='cross': sizes += [(50,4194304),(10,65536)]
    for i in range(3):
        for hz,size in sizes[i:]+sizes[:i]:
            for mode in modes[i:]+modes[:i]:
                if (root/'STOP').exists(): raise InterruptedError
                target=root/str(size) if plan=='cross' else root
                target.mkdir(exist_ok=True)
                folder=target/f'{i}-{hz}-{mode}'
                monitor.check(host)
                print(folder,flush=True)
                env=dict(os.environ,STACK='p5')
                env.pop('DISPATCH_CPU',None)
                if mode=='cpu': env['DISPATCH_CPU']='1'
                env['PROBE_KIND']='detail' if mode=='detail' else 'trace'
                script='image-container' if mode=='base' else 'dispatch-container'
                with folder.with_suffix('.log').open('w') as log:
                    subprocess.run(['bash',script,'C',f'micro-view-{hz}-{size}',str(folder),'60'],
                                   check=True,stdout=log,stderr=subprocess.STDOUT,env=env)
                monitor.check(host)
                row=dict(trial=i,hz=hz,size=size,mode=mode,**validate(folder,'C','view',hz))
                if mode!='base':
                    assert any(folder.glob('markers-*')),folder
                if not writer:
                    writer=csv.DictWriter(out,fieldnames=list(row),lineterminator='\n')
                    writer.writeheader()
                writer.writerow(row)
                out.flush()
print('Validated',len(modes)*3*len(sizes),'launches')
