from pathlib import Path
import json
import os
import signal
import subprocess
import sys
import time

rmw = sys.argv[1]
hook = os.environ['AGNOCAST_HOOK']
net = dict(os.environ,RMW_IMPLEMENTATION=rmw)
local = dict(os.environ,LD_PRELOAD=hook,RMW_IMPLEMENTATION='rmw_agnocast')
gateway = '/ws/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway'
exe = '/ws/install/codec_probe/lib/codec_probe/probe'
children = {}
readers = ('cpu','view','py','back')


def start(name, env, *args):
    with open(name+'.log','w') as log:
        children[name] = subprocess.Popen(args,env=env,stdout=log,stderr=subprocess.STDOUT)


def stop(name, sig=signal.SIGINT):
    child = children[name]
    if child.poll() is None:
        child.send_signal(sig)
    code = child.wait(15)
    if code not in (0,-sig):
        raise RuntimeError((name,code))
    del children[name]


def wait(predicate, label, timeout=35):
    end=time.monotonic()+timeout
    while not predicate():
        for name, child in children.items():
            if child.poll() is not None and not (name.endswith(readers) and child.returncode==0):
                raise RuntimeError((name,child.returncode,label))
        if time.monotonic()>end:
            raise RuntimeError((label,sorted(os.listdir())))
        time.sleep(.05)


def main():
    cfg = dict(dynamic_discovery=False,network_rmw=rmw,heaphook=hook,exports=[],imports=[])
    for name in ('batch','series'):
        typ='codec_msgs/msg/'+name.title()
        cfg['exports'].append(dict(topic='/'+name,remap_to='/wire/'+name,type=typ,always_on=True))
        cfg['imports'].append(dict(topic='/back/'+name,remap_from='/reply/'+name,type=typ,always_on=True))
    Path('routes.json').write_text(json.dumps(cfg,indent=2))
    if rmw=='rmw_zenoh_cpp':
        start('router',net,'/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd')
        time.sleep(1)
    start('gateway',net,gateway,'--config',str(Path('routes.json').resolve()))
    start('local',local,'python3','-u','/fixture/peer.py','local')
    start('remote',net,'python3','-u','/fixture/peer.py','remote')
    for name in ('batch','series'):
        for role in (*readers,'pub'):
            start(name+role,local,exe,name,role)
    start('record',local,'ros2','bag','record','-o','bag','--topics','/batch','/series','--disable-keyboard-controls')
    # Publishers repeat frame zero until the complete round trip is visible.
    wait(lambda: len(list(Path('.').glob('*.ready')))==8 and
         all(Path(n+'.'+r).exists() for n in ('batch','series') for r in readers) and
         all('/'+n in Path('record.log').read_text() for n in ('batch','series')), 'startup')
    print('All routes ready',flush=True)
    Path('go').touch()
    wait(lambda: all(Path(n+'.complete').exists() for n in ('local','remote')) and
         all(children[n+r].poll()==0 for n in ('batch','series') for r in readers), 'frames')
    stop('record')
    Path('done').touch()
    for name in list(children):
        if name not in ('router','gateway'):
            assert children[name].wait(10)==0,name
            del children[name]
    stop('gateway',signal.SIGTERM)
    if 'router' in children:
        stop('router')
    subprocess.run(['python3','/fixture/peer.py','bag'],env=net,check=True)
    print(rmw,'PASS')


try:
    main()
finally:
    for name,child in reversed(list(children.items())):
        if child.poll() is None:
            child.terminate()
    for child in children.values():
        try:
            child.wait(6)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
