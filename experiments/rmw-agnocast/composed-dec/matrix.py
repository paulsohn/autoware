from pathlib import Path
import os,sys,time,shutil,subprocess
root=Path(__file__).resolve().parent
os.chdir(root.parents[3])
arms=['candidate','native','cyclone','zenoh']
cells=[(arm,layout,'cpu') for layout in ['sep','off','ipc'] for arm in arms if not (arm=='native' and layout=='ipc')]
cells.extend([('candidate','sep','view'),('candidate','off','view')])
def launch(case,arm,layout,ownership,n):
    tag=f'{case}-{arm}-{layout}-{ownership}-{n}'
    if (root/(tag+'.log')).exists():return
    while int(Path('/proc/meminfo').read_text().splitlines()[2].split()[1])<6500000: time.sleep(5)
    assert shutil.disk_usage('.').free>6000000000
    print(time.strftime('%FT%T'),tag,flush=True)
    log=root/(tag+'.log')
    with log.open('w') as f:
        code=subprocess.call(['bash',root/'run.sh',arm,tag,case,layout,ownership],stdout=f,stderr=subprocess.STDOUT)
    data=log.read_text(errors='replace')
    passed=not code and (root/(tag+'.mapped')).exists() and (root/tag/'result.json').exists() and data.count('DRIVER '+arm+' ')==2 and 'Driver lacks deferred' not in data
    if passed:(root/(tag+'.ok')).touch()
    else:print('FAILED',tag,code,flush=True)
if sys.argv[1]=='matrix':
    for n in [1,2]:
        for j,case in enumerate('straight50 branch50 nominal double record straight10 branch10'.split()):
            order=cells[j:]+cells[:j]
            for arm,layout,own in (order if n==1 else reversed(order)):
                launch(case,arm,layout,own,n)
else:
    for arg in sys.argv[1:]:launch(*arg.split(':'))
