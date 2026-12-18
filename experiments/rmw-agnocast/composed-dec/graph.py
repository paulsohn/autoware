"""Run the same component factories in separate hosts or a single host."""
import csv, json, os, re, resource, signal, subprocess, sys, time
from pathlib import Path
from ament_index_python.packages import get_package_prefix

case, layout, ownership = sys.argv[1:]
root = Path(__file__).resolve().parent
out = root/os.environ['BENCH_TAG']
out.mkdir()
arm = os.environ['BENCH_VARIANT']
native = arm=='native'
sync = case in ('nominal','double','record')
host = root/os.environ['BENCH_BIN']/'install/graph_host/bin/host'
prefix = Path(get_package_prefix('universe_sync_benchmark'))
config = prefix/'share/universe_sync_benchmark/config'
fixture = prefix/'lib/universe_sync_benchmark/sync_fixture'
env = dict(os.environ, BENCH_OUT=str(out/'sink.csv'), BENCH_TAP=str(out/'tap.csv'),
           BENCH_BUFFER='cpu', ENABLE_AGNOCAST=str(int(native)), SYNC_LARGE='1',
           PIPELINE_DIR=str(out), SYNC_BYTE_INPUT='1')
if arm in ('native','candidate'):
    env['LD_PRELOAD']='/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so'
if case=='double': env['SYNC_DOUBLE_RATE']='1'
jobs={}
hosts=[]
def start(name, command, **extra):
    with (out/(name+'.log')).open('w') as f:
        jobs[name]=subprocess.Popen(command,env=dict(env,**extra),stdout=f,stderr=subprocess.STDOUT)
    return jobs[name]

def wait(test, seconds=20):
    limit=time.monotonic()+seconds
    while not test():
        for name,p in jobs.items():
            if p.poll() is not None and not (name=='source' and p.returncode==0):
                raise RuntimeError(f'{name} exited {p.returncode}')
        if time.monotonic()>limit: raise TimeoutError(str(out))
        time.sleep(.05)

def crop(name,topic,dest,i=None):
    frame='base_link' if not i else 'sync_lidar'
    values=dict(input_frame=frame,output_frame=frame)
    if i is not None:
        values.update(min_x=i*8192-.5,max_x=i*8192+16383.5,min_y=-1.,max_y=24.,min_z=-1.,max_z=3.)
    args=['--part','crop','--ros-args','-r','__node:='+name,'-r','input:='+topic,'-r','output:='+dest,
          '--params-file',config/'crop_box_filter_node.param.yaml']
    for k,v in values.items():args+=['-p',f'{k}:={v}']
    return args

def check_maps(p):
    maps=Path(f'/proc/{p.pid}/maps').read_text()
    libs={l.split()[-1] for l in maps.splitlines() if '/' in l and '.so' in l}
    (out/f'{p.pid}.libs').write_text('\n'.join(sorted(libs)))
    assert 'lib'+env['RMW_IMPLEMENTATION']+'.so' in maps
    if arm in ('candidate','native'):
        assert 'libagnocast_heaphook.so' in maps and 'libagnocast.so' in maps
    if arm=='candidate':
        for pkg,lib in [('rcl','rcl'),('rclcpp','rclcpp'),('rmw_agnocast','rmw_agnocast'),('agnocastlib','agnocast')]:
            assert f'/dec18/install/{pkg}/lib/lib{lib}.so' in maps,lib
    if p in hosts:assert 'libuniverse_' in maps

try:
    if arm=='zenoh':
        start('router',['/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd'])
        time.sleep(.6)
    if sync:
        start('tf',['/opt/ros/lyrical/lib/tf2_ros/static_transform_publisher','--x','4','--frame-id','base_link','--child-frame-id','sync_lidar'])
        parts=[crop('crop_'+s,'/raw/sync/'+s,'/sync/'+s,i) for i,s in enumerate(['left','right','top'])]
        parts.append(['--part','sync','--ros-args','--params-file',config/'concatenate_and_time_sync_node.param.yaml',
            '-p','input_topics:=[/sync/left,/sync/right,/sync/top]','-p','is_motion_compensated:=false',
            '-p','publish_synchronized_pointcloud:=false','-p','timeout_sec:=0.04'])
        sink=start('sink',[fixture,'--ros-args','-r','__node:=pipeline_sink'],SYNC_READY_FILE=str(out/'first-output'))
    else:
        parts=[['--part','sub']]
        if case.startswith('branch'):
            parts.extend([['--part','tap','--ros-args','-r','__node:=tap','-r','output:=/stage1'],
                          crop('second_crop','/stage1','/output'),crop('first_crop','/input','/stage1')])
        else:parts.append(crop('first_crop','/input','/output'))
        parts.append(['--part','pub','--ros-args','-p','period_ms:='+str(1000//int(case[-2:]))])
    opts={}
    if not native:opts['BENCH_TYPED_INPUT']='1'
    if layout=='ipc':opts['BENCH_IPC']='1'
    if ownership=='view':opts.update(AGNOCAST_RMW_HOST_VIEW='1',SYNC_VIEW_INPUT='1')
    for i,args in enumerate(parts if layout=='sep' else [sum(parts,[])]):
        if layout=='sep' and args[1]=='pub':time.sleep(.75)
        name=f'host{i}'
        p=start(name,[host,*args],**opts)
        hosts.append(p)
        wait(lambda:'HOST ready' in (out/(name+'.log')).read_text(),10)
        check_maps(p)
    if sync:
        check_maps(sink)
        if case=='record':
            recorder=start('recorder',[host.with_name('recorder'),out/'bag'])
            wait(lambda:'REC ready' in (out/'recorder.log').read_text())
            check_maps(recorder)
        source=start('source',[fixture,'--ros-args','-r','__node:=pipeline_source'],PIPELINE_SOURCE='1')
        wait(lambda:(out/'sink-ready').exists())
        check_maps(source)
        assert sink.wait(timeout=26)==0
        assert 'verified 24 synchronized' in (out/'sink.log').read_text()
    else:
        for file in ['sink.csv']+(['tap.csv'] if case.startswith('branch') else []):
            wait(lambda:(out/file).exists() and len((out/file).read_text().splitlines())>=60)
            data=list(csv.reader((out/file).open()))
            assert [int(r[0]) for r in data]==list(range(60)) and all(int(r[1])>0 for r in data)
finally:
    status={}
    for name,p in reversed(jobs.items()):
        if p.poll() is None:p.send_signal(signal.SIGINT)
        try:status[name]=p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            status[name]=p.wait()
    print('exits',status)
assert not any(status.values()),status
logs=''.join(f.read_text() for f in out.glob('host*.log'))
counts=re.findall(r'HOST ipc=(\d+)',logs)
assert len(counts)==len(hosts)
count=sum(map(int,counts))
expected=60 if sync else 240 if case.startswith('branch') else 120
assert count==(expected if layout=='ipc' else 0),(count,expected)
if not sync:
    rate=float(re.search('source_rate_hz=([0-9.]+)',logs)[1])
    assert abs(rate/int(case[-2:])-1)<.05,rate
if sync:
    rate=float(re.search('fast_source_hz=([0-9.]+)',(out/'sink.log').read_text())[1])
    assert abs(rate/(20 if case=='double' else 10)-1)<.05,rate
if case=='record':
    import rosbag2_py,struct
    from sensor_msgs.msg import PointCloud2
    from rclpy.serialization import deserialize_message
    rd=rosbag2_py.SequentialReader()
    rd.open(rosbag2_py.StorageOptions(uri=str(out/'bag'),storage_id='mcap'),rosbag2_py.ConverterOptions('',''))
    stamps=(out/'stamps').read_text().splitlines()
    assert len(stamps)==24
    for seq,stamp in enumerate(stamps):
        topic,raw,*_=rd.read_next_ext()
        msg=deserialize_message(raw,PointCloud2)
        assert topic=='/sync/left' and msg.width==16384 and msg.header.stamp.sec*10**9+msg.header.stamp.nanosec==int(stamp)
        assert bytes(msg.data)==b''.join(struct.pack('<fffBBH',i,seq,0,seq,0,i) for i in range(16384))
    assert not rd.has_next()
    print('MCAP verified 24')
r=resource.getrusage(resource.RUSAGE_CHILDREN)
(out/'result.json').write_text(json.dumps(dict(ipc=count,cpu=r.ru_utime+r.ru_stime,peak=r.ru_maxrss)))
