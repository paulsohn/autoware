import os,time,sys,subprocess,shutil
from pathlib import Path
q=Path(__file__).resolve().parent
os.chdir(q.parents[3]/'autoware-buffer-clean')
p=Path('build/early/generic/dec18')
os.environ.update(LYRICAL_ROOT=Path('build/agnocast-lyrical/universe-root').read_text().strip(),BUFFER_BENCHMARK_ENGINE='docker',ROS_DOMAIN_ID='87')
kinds='path10 path50 straight10 straight50 branched10 branched50 nominal double saturation regions regions-fast jitter extended overflow slow busy depth-5 depth-8 depth-16 fresh-keep fresh-reject churn sustained fine coarse'.split()
arms=['candidate','native','cyclone','zenoh']
def run(kind,arm,n):
    tag=f'{kind}-{arm}-{n}'
    if (p/(tag+'.ok')).exists():return
    if (p/(tag+'.finished')).exists(): print('previous failure',tag,flush=True);return
    stack='cpp' if arm=='candidate' else arm
    minimum=2
    logfile=p/'logs'/(tag+'.log')
    actual=logfile
    if kind.startswith('path'):
        args=[p/'paths.sh',arm,n,kind[4:]]
        actual=p/'paths'/f'{arm}-{kind[4:]}-{n}.log'
    elif kind.startswith(('straight','branched')):
        args=[p/'view.sh',stack,kind[:-2],kind[-2:],tag]
        minimum=3 if kind.startswith('straight') else 5
    elif kind in ['fine','coarse']:
        key=f'{stack}-{kind}-{n}'
        args=[p/'road.sh',key]
        actual=p/(key+'.log')
        minimum=5 if arm in ('candidate','native') else 3
    elif kind in ['churn','sustained']:
        args=[q/'extra.sh',stack,kind]
    else:
        args=[p/'sync.sh',stack,kind]
        minimum=4
    env=dict(os.environ,BENCH_TAG=tag,BENCH_DETAIL=os.getenv('DETAIL','view'),BENCH_MIN_PROCS=str(minimum),BENCH_VARIANT=arm)
    assert shutil.disk_usage('.').free>6e9
    while int(Path('/proc/meminfo').read_text().splitlines()[2].split()[1])<6500000: time.sleep(5)
    print(time.strftime('%FT%T'),tag,flush=True)
    start=time.time()
    with logfile.open('w') as f:
        rc=subprocess.call(['bash',*map(str,args)],stdout=f,stderr=subprocess.STDOUT,env=env)
    log=actual.read_text(errors='replace') if actual.exists() else ''
    passed=rc==0 and (p/(tag+'.mapped')).exists() and log.count('DRIVER '+arm+' ')==2 and 'Driver lacks deferred' not in log
    if args[0]==p/'sync.sh': passed &= 'verified ' in log or 'extended expected=' in log
    if kind.startswith(('saturation','slow','busy','depth-','fresh-')):
        passed &= 'near_stall_start_ns=' in log and 'near_stall_end_ns=' in log
    if kind=='sustained': passed &= 'bag=600/600' in log
    if passed:(p/(tag+'.ok')).touch()
    else:print('FAILED',tag,rc,log[-450:],flush=True)
    with (p/'status').open('a') as f: print(tag,rc,int(passed),start,time.time(),file=f)
if sys.argv[1:]==["matrix"]:
    for n in range(1,11):
        order=[arms[(i+n-1)%4] for i in [0,1,3,2]]
        for kind in kinds:
            if n>2 and kind not in ('nominal','double','straight10','straight50','saturation','path10','path50'): continue
            if n>4 and not kind.startswith('path'): continue
            for arm in order:
                if kind=='churn' and arm=='native': continue
                if kind=='saturation' and n>2 and arm in ('zenoh','cyclone'):continue
                run(kind,arm,n)
else:
    for arg in sys.argv[1:]:
        k,a,n=arg.split(':')
        for arm in (arms if a=='all' else a.split(',')):run(k,arm,n)
