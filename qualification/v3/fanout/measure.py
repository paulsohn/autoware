"""One Image publisher, two local readers, optional local and gateway MCAP recorders."""
import csv
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
import time

_, arm, mode = sys.argv
scenario = arm.split('-')[1]
frames = 12 if mode == 'smoke' else 60
topic = '/payload_0'
wire = '/wire/image'
hook = '/libagnocast_heaphook.so'
exe = '/ws/install/v3_payload/bin/ros_image'
gateway = '/ws/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway'
local = dict(os.environ, RMW_IMPLEMENTATION='rmw_agnocast', LD_PRELOAD=hook, ROS_DISABLE_LOANED_MESSAGES='0')
net = dict(os.environ, RMW_IMPLEMENTATION='rmw_zenoh_cpp' if scenario=='zenoh' else 'rmw_cyclonedds_cpp')
if frames == 12:
    local['SHORT']='1'
children = {}
os.chdir('/logs')


def start(name, env, *cmd):
    with open(name+'.log','x') as log:
        children[name]=sp.Popen(cmd, env=env, stdout=log, stderr=log)


def wait(predicate, label):
    deadline=time.monotonic()+30
    while not predicate():
        for name,child in children.items():
            if child.poll() is not None:
                raise RuntimeError((name,child.returncode,label))
        if time.monotonic()>deadline:
            raise TimeoutError(label)
        time.sleep(.05)


def stop(name, sig=None):
    child=children.pop(name)
    if sig:
        child.send_signal(sig)
    try:
        if child.wait(15) not in ((0,-sig) if sig else (0,)):
            raise RuntimeError((name,child.returncode))
    except sp.TimeoutExpired:
        child.kill()
        child.wait()
        raise


def verify_bag(name, expected):
    import rosbag2_py
    from rclpy.serialization import deserialize_message
    from sensor_msgs.msg import Image
    reader=rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=name,storage_id='mcap'),rosbag2_py.ConverterOptions('',''))
    seen=[]
    while reader.has_next():
        t,raw,_=reader.read_next()
        m=deserialize_message(raw,Image)
        i=m.header.stamp.sec
        if (t!=expected or m.encoding!='mono8' or (m.width,m.height,m.step)!=(4096,1024,4096)
                or bytes(m.data)!=bytes([i])*4194304):
            raise ValueError((name,t,i))
        seen.append(i)
    if seen!=list(range(frames)):
        raise ValueError((name,seen))
    print(name,len(seen),'MCAP frames verified',flush=True)


def main():
    sp.run(['/ws/install/rmw_agnocast/lib/rmw_agnocast/check_runtime','--require-deferred-history'],
           env=local,check=True)
    loaded=scenario!='dual'
    if scenario=='zenoh':
        start('router',net,'/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd')
        time.sleep(1)
    if loaded:
        cfg=dict(dynamic_discovery=False,network_rmw=net['RMW_IMPLEMENTATION'],heaphook=hook,
                 exports=[dict(topic=topic,remap_to=wire,type='sensor_msgs/msg/Image',always_on=True)],imports=[])
        Path('routes.json').write_text(json.dumps(cfg))
        start('gateway',net,gateway,'--config','/logs/routes.json')
    for role in ('cpu','view','writer'):
        env=dict(local,EXPECTED_READERS='4' if loaded else '2')
        if role=='view':
            env['PAYLOAD_VIEW']='1'
        start(role,env,exe,'0' if role=='writer' else '1','1','4194304','10','rmw_agnocast')
    if loaded:
        for name,env,t in [('local',local,topic),('network',net,wire)]:
            start(name,env,'ros2','bag','record','-o',name,'--topics',t,'--disable-keyboard-controls','--max-cache-size','268435456')
        wait(lambda: topic in Path('local.log').read_text() and wire in Path('network.log').read_text(),'recorders')
        time.sleep(1)
    wait(lambda: all(Path('ready_'+r).exists() for r in ('cpu','view')),'readers')
    Path('go').touch()
    wait(lambda: all(Path('received_'+r).exists() for r in ('cpu','view')),'delivery')
    if loaded:
        time.sleep(1)
        for name in ('local','network'):
            stop(name,signal.SIGINT)
        stop('gateway',signal.SIGTERM)
        if scenario=='zenoh':
            stop('router',signal.SIGINT)
    Path('done').touch()
    stop('writer')
    Path('writer_exited').touch()
    for role in ('cpu','view'):
        stop(role)
    def read(role):
        rows=[list(map(int,s.split())) for s in Path(role).read_text().splitlines()]
        if len(rows)!=frames:
            raise ValueError(role)
        return rows
    tx=read('writer')
    for role in ('cpu','view'):
        with open(role+'.csv','x') as log:
            w=csv.writer(log)
            w.writerow(['frame','publish','admission','dispatch','delivery','total','same'])
            for i,(a,b) in enumerate(zip(tx,read(role))):
                begin,pub=a[1:3]
                sent,recv=b[9:11]
                end=b[0]
                same=a[6]==b[5]
                if not begin<=pub<=sent<=recv<=end or (i and same!=(role=='view')):
                    raise ValueError((role,i,a,b))
                w.writerow([i,sent-pub,recv-sent,end-recv,end-pub,end-begin,int(same)])
        print(role,frames,'verified through publisher exit')
    if loaded:
        verify_bag('local',topic)
        verify_bag('network',wire)


try:
    main()
finally:
    for child in children.values():
        if child.poll() is None:
            child.terminate()
    for child in children.values():
        try:
            child.wait(6)
        except sp.TimeoutExpired:
            child.kill()
            child.wait()
