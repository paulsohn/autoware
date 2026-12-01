"""Pace independent writers against one monotonic clock; audit every MCAP payload."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

arm, backend, lanes, points, name = sys.argv[1:]
lanes, points = int(lanes), int(points)
base = Path("/ws/build/plugin-comparison")
out = base/"burst-results"/name
out.mkdir(parents=True)
hook = "/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so"
stock = dict(os.environ, RMW_IMPLEMENTATION=backend, RCUTILS_COLORIZED_OUTPUT="0")
stock.pop("LD_PRELOAD",None)
local = dict(stock, LD_PRELOAD=hook, RMW_IMPLEMENTATION="rmw_agnocast",
             AGNOCAST_BRIDGE_MODE="OFF", AGNOCAST_NO_DISCOVERY_AGENT="1")
record = arm not in ("off","idle")
gateway = "hybrid" if arm=="idle" else arm
jobs = {}
topics = [f"/points_{i}" for i in range(lanes)]

def start(key, cmd, env):
    with (out/key).open("w") as log:
        jobs[key] = subprocess.Popen(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)

def wait(pred, label, limit=20):
    end=time.monotonic()+limit
    while time.monotonic()<end:
        for key,p in jobs.items():
            if p.poll() is not None and not (key.startswith("writer") and p.returncode==0):
                raise RuntimeError(f"{key} exited {p.returncode} during {label}: {(out/key).read_text()[-400:]}")
        if pred(): return
        time.sleep(.03)
    raise TimeoutError(label)

def stop(key):
    p=jobs.pop(key)
    if p.poll() is None: os.killpg(p.pid,signal.SIGINT)
    try: return p.wait(timeout=60 if key=="recorder" else 7)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid,signal.SIGKILL)
        return p.wait()

try:
    if backend=="rmw_zenoh_cpp":
        start("router",["/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd"],stock)
        time.sleep(.7)
    for i,topic in enumerate(topics):
        folder=out/str(i)
        folder.mkdir()
        if arm=="native_cpu":
            direct=dict(local,RMW_IMPLEMENTATION=backend,AGNOCAST_BRIDGE_PLUGINS_PATH="/tmp/no_plugins")
            start(f"bridge{i}",[base/"recorder_probe","bridge","native_cpu",folder,str(points),str(i)],direct)
        elif arm not in ("off","direct"):
            start(f"bridge{i}",[os.environ.get("BENCH_INSTALLED_GATEWAY", base/f"recorder-{gateway}"/"topic_gateway"),"export","sensor_msgs/msg/PointCloud2",
                            topic,topic,"--network-rmw",backend,"--heaphook",hook,"--input-reliability",
                            "reliable","--output-reliability","reliable"],stock)
        for role,env in (("network",stock),("local",local),("writer",local)):
            if (arm=="direct" and role=="local") or (not record and role=="network"): continue
            mode="native" if arm=="native_cpu" and role!="network" else "ros"
            start(f"{role}{i}",[base/"recorder_probe",role,mode,folder,str(points),str(i)],
                  stock if arm=="direct" else direct if mode=="native" else env)
    if record: start("recorder",["ros2","bag","record","--topics",*topics,"-o",out/"bag"],stock)
    for i,topic in enumerate(topics):
        if record: wait(lambda: f"Subscribed to topic '{topic}'" in (out/"recorder").read_text(),topic)
        if arm=="native_cpu":
            wait(lambda: (out/str(i)/"bridge-ready").exists(),"native bridge")
        elif arm=="idle":
            wait(lambda: "destination demand=0" in (out/f"bridge{i}").read_text(),"idle destination")
        elif arm not in ("direct","off"):
            wait(lambda: "source armed" in (out/f"bridge{i}").read_text(),"source")
        wait(lambda: all((out/str(i)/(r+"-ready")).exists() for r in (("writer","local") if not record else ("writer","network") if arm=="direct" else ("writer","local","network"))),"probes")
    def counters():
        # Linux exposes per-socket UDP drops in the last column. Attribute them
        # by socket inode while the receiver and recorder processes are alive.
        udp = [line.split() for line in Path("/proc/net/udp").read_text().splitlines()[1:]]
        role_drops = []
        for role in ["recorder", *(f"network{i}" for i in range(lanes))]:
            if role not in jobs: continue
            links = set()
            for fd in Path(f"/proc/{jobs[role].pid}/fd").glob("*"):
                try: links.add(os.readlink(fd))
                except FileNotFoundError: pass
            owned = [int(v[-1]) for v in udp if f"socket:[{v[9]}]" in links]
            role_drops.append(f"udp4_role {role} {len(owned)} {sum(owned)}")
        return "\n".join(role_drops) + "\n" + "\n".join(Path(p).read_text() for p in ("/proc/net/snmp","/sys/fs/cgroup/cpu.stat") if Path(p).is_file())
    (out/"counters-start").write_text(counters())
    start_ns=time.monotonic_ns()+900_000_000
    for i in range(lanes):
        folder=out/str(i)
        (folder/"start.tmp").write_text(str(start_ns))
        (folder/"start.tmp").rename(folder/"go0")
    wait(lambda: all((out/str(i)/"done0").exists() for i in range(lanes)),"publication")
    time.sleep(1)
    (out/"counters-end").write_text(counters())
    status=stop("recorder") if record else 0
    if status != 0: raise RuntimeError(f"recorder exit status {status}")
finally:
    for key in reversed(list(jobs)): stop(key)

subprocess.run([sys.executable, Path(__file__).with_name("verify_burst.py"), out, str(lanes), str(points), *(["local"] if not record else ["network"] if arm=="direct" else [])],check=True)
