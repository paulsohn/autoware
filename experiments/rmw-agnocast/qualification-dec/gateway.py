"""One real route with a timed subscriber and optional independent MCAP recorder."""
import re,hashlib,json,os,resource,signal,subprocess,sys,time
from pathlib import Path
import rclpy
from sensor_msgs.msg import Image

role,network,direction,hz,record,trial=sys.argv[1:]
root=Path('/work/dec')/f'g-{network}-{direction}-{hz}-{record}-{trial}'
count=110 if trial!='0' else 8
hook='/hook/libagnocast_heaphook.so'
pin=json.loads(Path('/work/dec/frozen.json').read_text())
local=dict(os.environ,RMW_IMPLEMENTATION='rmw_agnocast',LD_PRELOAD=hook)
net=dict(os.environ,RMW_IMPLEMENTATION=network)
src,dst=(local,net) if direction=='export' else (net,local)
payload=bytes(range(256))*4096

def check_maps(pid,env):
    maps=Path(f'/proc/{pid}/maps').read_text()
    assert 'lib'+env['RMW_IMPLEMENTATION']+'.so' in maps
    for path,digest in pin.items():
        if '/sys/' in path or path.endswith('librclcpp.so'):continue
        if env==net and not path.endswith('librcl.so'):continue
        assert path in maps and hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    if env==net: assert hook not in maps
    (root/f'{pid}.maps').write_text(maps)

def endpoint():
    rclpy.init()
    node=rclpy.create_node('gateway_test_'+role)
    until=time.monotonic()+30
    def wait(test):
        while not test():
            assert time.monotonic()<until,role
            rclpy.spin_once(node,timeout_sec=.02)
    if role=='send':
        pub=node.create_publisher(Image,'/input',10)
        wait(lambda:pub.get_subscription_count() and (root/'ready').exists() and (root/'go').exists())
        msg=Image(height=1024,width=1024,encoding='mono8',step=1024,data=payload)
        start=time.monotonic()+.4
        for i in range(count):
            time.sleep(max(0,start+i/int(hz)-time.monotonic()))
            msg.header.stamp.sec=i
            msg.header.frame_id=str(time.monotonic_ns())
            pub.publish(msg)
        wait((root/'done').exists)
    else:
        rows=[]
        def receive(msg):
            now=time.monotonic_ns()
            assert msg.header.stamp.sec==len(rows) and bytes(msg.data)==payload
            rows.append(now-int(msg.header.frame_id))
        sub=node.create_subscription(Image,'/output',receive,10)
        wait(lambda:sub.get_publisher_count() and node.count_subscribers('/output')>=1+int(record))
        (root/'ready').touch()
        wait(lambda:len(rows)==count)
        (root/'ns.json').write_text(json.dumps(rows))
        (root/'done').touch()
        time.sleep(.3)
    node.destroy_node()
    rclpy.shutdown()

def orchestrate():
    root.mkdir()
    jobs=[]
    def launch(name,args,env=net):
        with (root/(name+'.log')).open('w') as out:
            p=subprocess.Popen(args,env=env,stdout=out,stderr=subprocess.STDOUT)
        jobs.append(p)
        return p
    try:
        if 'zenoh' in network:
            launch('router',['/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd'])
            time.sleep(.5)
        gateway='disclosure/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway'
        launch('gateway',[gateway,direction,'sensor_msgs/msg/Image','/input','/output','--network-rmw',network,'--heaphook',hook])
        if int(record):
            launch('recorder',['ros2','bag','record','--topics','/output','-o',str(root/'bag')],dst)
        for name,env in [('reader',dst),('send',src)]:
            launch(name,[sys.executable,__file__,name,*sys.argv[2:]],env)
        until=time.monotonic()+20
        while not (root/'ready').exists():
            assert all(p.poll() is None for p in jobs) and time.monotonic()<until,root
            time.sleep(.1)
        time.sleep(.5)
        check_maps(jobs[-2].pid,dst)
        check_maps(jobs[-1].pid,src)
        if int(record):check_maps(jobs[-3].pid,dst)
        workers=re.findall(r'ready role=(source|destination) rmw=(\w+) type=\S+ pid=(\d+)',(root/'gateway.log').read_text())
        assert len(workers)==2,workers
        for label,rmw,pid in workers:
            env=src if label=='source' else dst
            assert rmw==env['RMW_IMPLEMENTATION']
            check_maps(pid,env)
        (root/'go').touch()
        for p in jobs[-2:]: assert p.wait(timeout=28)==0
        del jobs[-2:]
    finally:
        codes=[]
        for p in reversed(jobs):
            if p.poll() is None:p.send_signal(signal.SIGINT)
            try: codes.append(p.wait(timeout=8))
            except subprocess.TimeoutExpired:
                p.kill()
                codes.append(p.wait())
        print('exit',codes,flush=True)
    assert not any(codes)
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    (root/'cpu').write_text(str(usage.ru_utime+usage.ru_stime))
    if int(record):
        import rosbag2_py
        from rclpy.serialization import deserialize_message
        rd=rosbag2_py.SequentialReader()
        rd.open(rosbag2_py.StorageOptions(uri=str(root/'bag'),storage_id='mcap'),rosbag2_py.ConverterOptions('',''))
        for i in range(count):
            topic,raw,*_=rd.read_next_ext()
            msg=deserialize_message(raw,Image)
            assert topic=='/output' and msg.header.stamp.sec==i and bytes(msg.data)==payload
        assert not rd.has_next()
    (root/'passed').touch()
if role=='test':orchestrate()
else:endpoint()
