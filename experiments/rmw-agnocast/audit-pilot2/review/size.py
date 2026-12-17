"""Exercise fixed forwarding during discovery overflow in a disposable domain."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import rclpy
from std_msgs.msg import Int32

root = Path(sys.argv[1])


def wait(fn, node=None):
    end = time.monotonic()+30
    while not fn():
        if time.monotonic()>end:
            raise TimeoutError(fn)
        if node:
            rclpy.spin_once(node, timeout_sec=.05)
        else:
            time.sleep(.025)


if len(sys.argv)>2:
    rclpy.init()
    node = rclpy.create_node("inventory")
    main = node.create_publisher(Int32,"/audit/fixed",1)
    auto = node.create_publisher(Int32, "/audit/sub/live", 1)
    pubs = []
    for n in range(3):
        if n == 1:
            for i in range(450):
                pubs.append(node.create_publisher(Int32,"/audit/"+"x"*90+str(i),1))
        if n == 2:
            for pub in pubs:
                node.destroy_publisher(pub)
        (root/f"ready{n}").touch()
        wait(lambda: (root/f"send{n}").exists() or (root/"stop").exists())
        if (root/"stop").exists(): break
        if auto.get_subscription_count(): auto.publish(Int32(data=n))
        main.publish(Int32(data=n))
        wait((root/f"next{n}").exists)
    node.destroy_node()
    rclpy.shutdown()
    sys.exit(0)

exe = Path(os.environ["TEST_GATEWAY_EXECUTABLE"])
hook = os.environ["TEST_HEAPHOOK"]
network = os.environ["RMW_IMPLEMENTATION"]
rclpy.init()
node = rclpy.create_node("network_witness")
values = []
dynamic = []
auto_sub = node.create_subscription(Int32,"/audit/sub/live",lambda m:dynamic.append(m.data),10)
sub = node.create_subscription(Int32,"/fixed_wire",lambda m: values.append(m.data),10)
cfg = root/"config.json"
cfg.write_text(json.dumps(dict(network_rmw=network, dynamic_discovery=True,
    heaphook=hook, discovery_namespace="/audit",
    exports=[dict(topic="/audit/fixed",remap_to="/fixed_wire",type="std_msgs/msg/Int32",always_on=True)])))
for arm in ("manual", "automatic", "narrow"):
    out = root/arm
    out.mkdir()
    values.clear()
    dynamic.clear()
    if arm == "narrow":
        cfg.write_text(json.dumps(dict(json.loads(cfg.read_text()), discovery_namespace="/audit/sub")))
    log = out/"gateway"
    with log.open("w") as f, (out/"app").open("w") as app:
        env = dict(os.environ, LD_PRELOAD=hook, RMW_IMPLEMENTATION="rmw_agnocast")
        gw = None
        if arm == "automatic":
            env["RMW_AGNOCAST_GATEWAY_CONFIG"] = str(cfg)
        else:
            gw = subprocess.Popen([exe, "--config", cfg], stdout=f, stderr=f)
        child = subprocess.Popen([sys.executable, __file__, out, "native"], env=env,
                                 stdout=app, stderr=f)
        try:
            wait(lambda:sub.get_publisher_count()==1 and "source armed" in log.read_text(),node)
            for n in range(3):
                wait((out/f"ready{n}").exists,node)
                if n and arm != "narrow":
                    transition = "paused" if n == 1 else "resumed"
                    wait(lambda: "Dynamic discovery " + transition in log.read_text(), node)
                expected = int(arm == "narrow" or n != 1)
                wait(lambda: auto_sub.get_publisher_count() == expected, node)
                if arm == "narrow" and n == 1:
                    time.sleep(1.2)
                if expected:
                    starts = 2 if arm != "narrow" and n == 2 else 1
                    wait(lambda: log.read_text().count("source armed topic=/audit/sub/live") == starts, node)
                assert sub.get_publisher_count() == 1
                (out/f"send{n}").touch()
                wait(lambda:n in values,node)
                if expected: wait(lambda:n in dynamic,node)
                (out/f"next{n}").touch()
            lines = log.read_text().splitlines()
            changes = [line for line in lines if "Dynamic discovery " in line]
            assert len(changes) == (0 if arm == "narrow" else 2), changes
            # Each discovered route starts its own owner. Only the fixed route must stay up.
            assert sum("source armed topic=/audit/fixed " in line for line in lines) == 1
            assert sum("owner pid=" in line for line in lines) == (2 if arm == "narrow" else 3)
            assert dynamic == ([0,1,2] if arm == "narrow" else [0,2])
            assert values == [0,1,2] and child.wait(timeout=10) == 0
            print(network,arm,values,dynamic,changes)
        finally:
            (out/"stop").touch()
            for proc in (child,gw):
                if proc is None: continue
                if proc == gw and proc.poll() is None: proc.terminate()
                try: proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    raise
    wait(lambda: not sub.get_publisher_count() and not auto_sub.get_publisher_count(), node)
node.destroy_node()
rclpy.shutdown()
