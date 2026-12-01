"""Measure PointCloud2 export while a stock Cyclone recorder pauses, exits, and rejoins."""
import csv
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import time

arm, trial = sys.argv[1:3]
fault = sys.argv[3] if len(sys.argv)>3 else "recorder"
build = Path("/ws/build/plugin-comparison")
out = build/"recorder-results"/f"{trial}-{arm}-{fault}"
out.mkdir(parents=True)
hook = "/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so"
network_rmw = os.environ.get("BENCH_SCAN_NETWORK", "rmw_cyclonedds_cpp")
stock = dict(os.environ, RMW_IMPLEMENTATION=network_rmw, RCUTILS_COLORIZED_OUTPUT="0")
stock.pop("LD_PRELOAD",None)
native = dict(stock, LD_PRELOAD=hook, AGNOCAST_BRIDGE_MODE="OFF", AGNOCAST_NO_DISCOVERY_AGENT="1",
              AGNOCAST_BRIDGE_PLUGINS_PATH="/tmp/no_plugins")
native_arm = arm in ("native", "native_cpu")
local = native if native_arm else dict(native,RMW_IMPLEMENTATION="rmw_agnocast")
topic = "/recorder_points"
children = {}
def start(name, args, env):
    with (out/name).open("w") as log:
        p=subprocess.Popen(args,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    children[name]=p
    return p
def probe(role, mode, env):
    return start(role,[build/"recorder_probe",role,mode,out],env)
def log(name):
    return (out/name).read_text(errors="replace")
def wait(pred, why, timeout=12):
    limit=time.monotonic()+timeout
    while time.monotonic()<limit:
        for name,p in children.items():
            if p.poll() is not None and not (name=="writer" and p.returncode==0):
                raise RuntimeError(f"{name} exited {p.returncode} during {why}: {log(name)[-500:]}")
        if pred(): return
        time.sleep(.02)
    raise TimeoutError(why)
def stop(name):
    p=children.pop(name)
    if p.poll() is None:
        os.killpg(p.pid,signal.SIGCONT)
        os.killpg(p.pid,signal.SIGINT)
    try: return p.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid,signal.SIGKILL)
        return p.wait()
def recorder(name):
    p=start(name,["ros2","bag","record","--topics",topic,"-o",out/(name+".bag")],stock)
    wait(lambda:f"Subscribed to topic '{topic}'" in log(name),name+" subscription")
    return p
def read_bag(name):
    import rosbag2_py
    from rclpy.serialization import deserialize_message
    from sensor_msgs.msg import PointCloud2
    reader=rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=str(out/(name+".bag")),storage_id="mcap"),
                rosbag2_py.ConverterOptions("",""))
    ids=[]
    while reader.has_next():
        t,blob,_=reader.read_next()
        assert t==topic
        m=deserialize_message(blob,PointCloud2)
        data=bytes(m.data)
        word,=struct.unpack_from("<I",data)
        assert (m.width,m.height,m.row_step,m.point_step,m.header.frame_id)==(32768,1,524288,16,"lidar")
        assert [f.name for f in m.fields]==["x","y","z","intensity"]
        assert data==struct.pack("<I",word)*131072
        ids.append(word-0x3f000000)
    assert ids==sorted(set(ids)),name
    return ids
paused=None
try:
    if network_rmw == "rmw_zenoh_cpp":
        start("router", ["/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd"],stock)
        time.sleep(1)
    if native_arm:
        probe("bridge",arm,native)
        wait(lambda:(out/"bridge-ready").exists(),"native bridge")
    else:
        start("bridge",[os.environ.get("BENCH_INSTALLED_GATEWAY", build/("recorder-"+arm)/"topic_gateway"),"export","sensor_msgs/msg/PointCloud2",
                        topic,topic,"--network-rmw",network_rmw,"--heaphook",hook,
                        "--input-reliability","reliable","--output-reliability","reliable"],stock)
    probe("network","ros",stock)
    probe("local","native" if native_arm else "ros",local)
    bag=recorder("first")
    probe("writer","native" if native_arm else "ros",local)
    wait(lambda:all((out/(n+"-ready")).exists() for n in ("network","local","writer")),"endpoints")
    if not native_arm: wait(lambda:"source armed" in log("bridge"),"source armed")
    time.sleep(.4)
    for phase in range(4):
        if phase==1 and fault!="rejoin":
            if fault=="recorder": paused=bag.pid
            else:
                ids=Path(f"/proc/{children['bridge'].pid}/task/{children['bridge'].pid}/children").read_text().split()
                for pid in ids:
                    argv = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
                    if argv[0].endswith(b"/export_destination") or b"destination" in argv:
                        paused = int(pid)
                        break
                if paused is None:
                    raise RuntimeError("could not identify the destination worker")
            os.killpg(paused,signal.SIGSTOP) if fault=="recorder" else os.kill(paused,signal.SIGSTOP)
        if phase==2:
            time.sleep(.6)
            assert stop("first")==0
            if fault=="rejoin":
                assert stop("network")==0
                wait(lambda:"source idle" in log("bridge"),"last subscriber gone")
        if phase==3:
            recorder("second")
            if fault=="rejoin":
                wait(lambda:log("bridge").count("source armed")==2,"recorder rearms route")
            time.sleep(.4)
        (out/f"go{phase}").touch()
        if phase==1 and paused:
            time.sleep(1.1)
            if fault=="shutdown":
                # Leave the destination frozen. The source must exit during a blocked write.
                begin=time.monotonic()
                assert stop("bridge")==0
                assert time.monotonic()-begin < 7
                assert "stats role=source" in log("bridge")
                assert "Traceback" not in log("bridge")
                paused=None
                print("Gateway exited while destination was stopped",flush=True)
                sys.exit(0)
            os.killpg(paused,signal.SIGCONT) if fault=="recorder" else os.kill(paused,signal.SIGCONT)
            paused=None
        wait(lambda:(out/f"done{phase}").exists(),f"phase {phase}")
    time.sleep(.6)
    assert stop("second")==0
finally:
    if paused:
        try: os.kill(paused,signal.SIGCONT)
        except ProcessLookupError: pass
    for name in list(reversed(children)): stop(name)
bags={name:read_bag(name) for name in ("first","second")}
samples={}
for role in ("local","network"):
    vals=[tuple(map(int,l.split()[1:])) for l in log(role).splitlines() if l.startswith("sample ")]
    assert all(0<=i<200 and ns>0 for i,ns in vals)
    assert [i for i,_ in vals]==sorted(set(i for i,_ in vals))
    samples[role]=dict(vals)
if fault in ("destination", "rejoin") and arm == "candidate":
    assert list(samples["local"]) == list(range(200))
    assert bags["second"] == list(range(160, 200))
    if fault == "rejoin":
        assert bags["first"] == list(samples["network"]) == list(range(140))
    else:
        network = samples["network"]
        assert all(i in network for i in [*range(60), *range(140, 200)])
        assert 0 < sum(i in network for i in range(60, 140)) < 80
        assert bags["first"] == [i for i in network if i < 140]
        assert f"export overwritten={200-len(network)}" in log("bridge")
(out/"verified.json").write_text(json.dumps(dict(bags=bags,samples=samples)))
print(out.name, {k:len(v) for k,v in bags.items()},{k:len(v) for k,v in samples.items()},flush=True)
