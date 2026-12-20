import os,sys,subprocess,ctypes,time,resource,signal
from pathlib import Path
assert ctypes.CDLL(None).prctl(36,1,0,0,0)==0
n=int(sys.argv[1])
kinds='micro service bridge export8 import8 export131072 import131072 single50 cie50 single10 cie10 straight10 branched10 straight50 branched50 nominal double regions jitter fast'.split()
if n==0:kinds=[k for k in kinds if not k.endswith('10')]
for kind in sys.argv[2:] or kinds:
 for arm in os.getenv('ARMS','AB' if n%2 else 'BA'):
    base=Path('/arms')/arm
    result=base/'out'
    if Path('/logs/STOP').exists():sys.exit('stopped')
    log=result/f'{kind}-{n}.log'
    print(time.strftime('%FT%T'),arm,kind,n,flush=True)
    with log.open('x') as f:
        status=subprocess.call(['timeout','-k','5','180','bash','/bench/work',kind,str(n)],cwd=base,stdout=f,stderr=subprocess.STDOUT)
    signal.alarm(15)
    while True:
        try:pid,rc=os.wait()
        except ChildProcessError:break
        if rc:print('orphan',pid,rc);status=1
    signal.alarm(0)
    if status:
        print(log.read_text(errors='replace')[-1200:]);sys.exit(1)
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    print('cumulative child cpu',r.ru_utime+r.ru_stime,flush=True)
