"""Run fresh one-hop graphs in sequence. Only the traced processes load arrival.so."""

import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

out = Path('/logs')
install = Path('/ws/install')
hook = Path('/ws/libagnocast_heaphook.so')
trace = install/'arrival_trace/lib/libarrival.so'
sizes = {'scalar':8, 'imu':0, 'path':64, 'image':4096}
orders = list(itertools.permutations(['native','cie','single']))
smoke = sys.argv[1] == 'smoke'
frames = 12 if smoke else 60
pins = list(map(int,sys.argv[2:]))
assert len(pins)==3 and len(set(pins))==3 and set(pins)<=os.sched_getaffinity(0)

def capture(pid, arm, traced):
    paths = {s.split()[-1] for s in Path(f'/proc/{pid}/maps').read_text().splitlines() if '/ws/' in s}
    libs = ['libagnocast.so','libagnocast_heaphook.so','librclcpp.so','librcl.so']
    if arm=='native':
        libs.append('libagnocast_client.so')
    else:
        libs.extend(['librmw_agnocast.so','libcallback_isolated_executor.so'])
    if traced:
        libs.append(trace.name)
    for lib in libs:
        if not any(p.endswith('/'+lib) for p in paths):
            return None
    return sorted(paths)

def record(directory, arm, kind, hz, traced, pinned):
    native = arm=='native'
    mode = 'native' if native else 'ros'
    rmw = 'rmw_cyclonedds_cpp' if native else 'rmw_agnocast'
    exe = install/'payload_matrix/bin'/f'{mode}_{kind}'
    env = dict(os.environ,RMW_IMPLEMENTATION=rmw,LD_PRELOAD=str(hook))
    if traced:
        env['LD_PRELOAD']+=':'+str(trace)
    if arm=='single':
        env['SINGLE']='1'
    if smoke:
        env['SHORT']='1'
    children, maps, usage = {}, {}, {}
    with (directory/'log').open('w') as log:
        try:
            for stage in (1,0):
                args = [exe,str(stage),'1',str(sizes[kind]),str(hz),rmw]
                cpus = pins[1:] if stage else pins[:1]
                children[stage]=subprocess.Popen(args, cwd=directory, stdout=log, stderr=log,
                    env=dict(env,TRACE_PATH=str(directory/f'trace{stage}')),
                    preexec_fn=(lambda: os.sched_setaffinity(0,cpus)) if pinned else None)
            deadline=time.monotonic()+26
            while len(usage)<2:
                assert time.monotonic()<deadline, 'graph timeout'
                for stage,p in children.items():
                    if stage in usage:
                        continue
                    if stage not in maps:
                        snapshot=capture(p.pid,arm,traced)
                        if snapshot:
                            maps[stage]=snapshot
                    pid,status,r=os.wait4(p.pid,os.WNOHANG)
                    if pid:
                        p.returncode=os.waitstatus_to_exitcode(status)
                        assert p.returncode==0, (stage,p.returncode)
                        usage[stage]=[r.ru_utime+r.ru_stime,r.ru_nvcsw,r.ru_nivcsw]
                time.sleep(.025)
        finally:
            for child in children.values():
                if child.poll() is None:
                    child.kill()
                child.wait()
    assert len(maps)==2, maps
    for stage in (0,1):
        assert len((directory/f'bench_{stage}').read_text().splitlines())==frames
        if traced:
            assert (directory/f'trace{stage}').exists()
    (directory/'process.json').write_text(json.dumps(dict(maps=maps,usage=usage)))

runtime=json.loads((out/'runtime.json').read_text())
assert runtime['status']=='ready' and runtime['deferred_history'] and runtime['hook_registered']
cases=list(itertools.product(sizes,(10,50)))
for block in range(1 if smoke else 6):
    for pinned in (False,True):
        subset = [('scalar',50),('path',10)] if pinned else cases
        if block%2:
            subset=subset[::-1]
        for kind,hz in subset:
            for traced in ([True,False] if block%2 else [False,True]):
                order=orders[(block+cases.index((kind,hz)))%6]
                for arm in order:
                    if (out/'STOP').exists():sys.exit('stop requested')
                    name=f'{block}-{int(pinned)}-{kind}-{hz}-{int(traced)}-{arm}'
                    print(time.strftime('%FT%T'),name)
                    with tempfile.TemporaryDirectory() as tmp:
                        try:
                            record(Path(tmp),arm,kind,hz,traced,pinned)
                        finally:
                            shutil.copytree(tmp,out/name)
print('GRAPHS_COMPLETE')
