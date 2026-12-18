"""Drive the original tracker and road workloads with the same graph hosts."""
from pathlib import Path
import os,re,sys,time,shutil,subprocess,hashlib

f=Path(__file__).resolve().parent
os.chdir(f.parents[3])
os.environ.update(LYRICAL_ROOT=Path('build/agnocast-lyrical/universe-root').read_text().strip(),
                  BUFFER_BENCHMARK_ENGINE='docker',ROS_DOMAIN_ID='87',UNIVERSE_RELEASE_CONTROLS='1')
def run(case,arm,layout,own,n):
    tag=f'{case}-{arm}-{layout}-{own}-{n}'
    log=f/(tag+'.log')
    if log.exists():return
    assert shutil.disk_usage('.').free>6000000000
    while int(Path('/proc/meminfo').read_text().splitlines()[2].split()[1])<6500000: time.sleep(5)
    stack='cpp' if arm=='candidate' else arm
    os.environ.update(BENCH_LAYOUT=layout,BENCH_OWN=own,BENCH_VARIANT=arm,BENCH_TAG=tag,
                      BENCH_ARM=stack,BENCH_MIN_PROCS='3')
    if case=='sustained':
        key=tag
        args=[f/'long-runtime.sh']+(['--stripped'] if stack=='cpp' else [])+['timeout','-k','8','145','bash',f.relative_to(Path.cwd())/'sustained.sh',
             'standalone' if stack=='cpp' else stack,f.relative_to(Path.cwd())/key]
        expected=1500
        full=log
    else:
        key=f'{stack}-{case}-{layout}{own}{n}'
        args=[f/'road.sh',key]
        full=f/(key+'.log')
        expected=855
    print(time.strftime('%FT%T'),tag,flush=True)
    with log.open('x') as stream:
        rc=subprocess.call(['bash',*map(str,args)],stdout=stream,stderr=subprocess.STDOUT)
    text=full.read_text(errors='replace') if full.exists() else ''
    directory=f/key
    graph=directory/'graph.log'
    info=graph.read_text(errors='replace') if graph.exists() else ''
    counts=list(map(int,re.findall(r'HOST ipc=(\d+)',info)))
    ok=not rc and len(counts)==(4 if layout=='sep' else 1) and sum(counts)==(expected if layout=='ipc' else 0)
    ok &= (f/(tag+'.mapped')).exists() and text.count('DRIVER '+arm+' ')==2 and 'Driver lacks deferred' not in text
    ok &= ('bag=600/600' in text if case=='sustained' else 'MCAP 285 ' in log.read_text())
    if ok:
        # Keep the verified counts, metadata and file hash. These fresh temporary recordings
        # alone would consume more space than is available on the laptop.
        bags=list((directory/'bag').glob('*.mcap'))+list((directory/'bag').glob('*.db3'))
        assert len(bags)==1
        with bags[0].open('rb') as stream:
            sha=hashlib.file_digest(stream,'sha256').hexdigest()
        (f/(tag+'.ok')).write_text(f'{key} {sum(counts)} {sha}\n')
        subprocess.run(['bash','build/early/runtime.sh','python3','-c',
            'from pathlib import Path; import sys; p=Path(sys.argv[1]); assert p.parent.name=="bag" and p.suffix in (".mcap",".db3"); p.unlink()',
            str(bags[0].relative_to(Path.cwd()))],check=True)
    else:print('FAILED',tag,rc,counts,flush=True)

if sys.argv[1]=='matrix':
    arms=['candidate','native','cyclone','zenoh']
    cells=[(a,l,'cpu') for l in ['sep','off','ipc'] for a in arms if l!='ipc' or a!='native']
    cells.extend([('candidate','sep','view'),('candidate','off','view')])
    for n in [1,2]:
        for j,case in enumerate(['fine','coarse','sustained']):
            order=cells[4*j:]+cells[:4*j]
            for cell in (order if n==1 else reversed(order)):run(case,*cell,n)
else:
    for arg in sys.argv[1:]:run(*arg.split(':'))
