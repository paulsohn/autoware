"""Exercise route withdrawal, re-election and public ROS graph cleanup."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import rclpy
from std_msgs.msg import Int32

out = Path(sys.argv[1])
topic = "/audit/live"


def wait(predicate, node=None):
    end = time.monotonic() + 15
    while not predicate():
        if time.monotonic() > end:
            raise TimeoutError(predicate)
        if node:
            rclpy.spin_once(node, timeout_sec=.03)
        else:
            time.sleep(.02)


if len(sys.argv) == 3:
    role = sys.argv[2]
    rclpy.init()
    node = rclpy.create_node("audit_" + role)
    paths = Path("/proc/self/maps").read_text()
    for lib in ("rcl/lib/librcl.so", "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"):
        assert "/work/candidate/install/" + lib in paths, lib
    if role == "sender":
        pub = node.create_publisher(Int32, topic, 10)
        for i in range(3):
            wait((out / f"go{i}").exists)
            wait(lambda: pub.get_subscription_count() == 2)
            time.sleep(.25)
            for n in range(10):
                pub.publish(Int32(data=i*10+n))
                time.sleep(.05)
            wait((out / f"removed{i}").exists)
            wait(lambda: pub.get_subscription_count() == 1)
            (out / f"withdrawn{i}").touch()
        wait((out/"never").exists)
    else:
        values = []
        sub = node.create_subscription(Int32, topic, lambda m: values.append(m.data), 10)
        wait(lambda: len(values) >= 30, node)
        assert values == list(range(30))
        (out/"local").touch()
        wait((out/"killed").exists)
        wait(lambda: sub.get_publisher_count() == 0 and node.count_publishers(topic) == 0, node)
        print("local ordered=30 matched=0 graph=0", flush=True)
        node.destroy_node()
        rclpy.shutdown()
    sys.exit(0)


with ExitStack() as stack:
    def launch(args, env, name):
        log = stack.enter_context((out/name).open("w"))
        p = subprocess.Popen(args, env=env, stdout=log, stderr=subprocess.STDOUT)
        def close():
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=10)
        stack.callback(close)
        return p

    hook = os.environ["TEST_HEAPHOOK"]
    network = os.environ["RMW_IMPLEMENTATION"]
    if network == "rmw_zenoh_cpp":
        launch(["/opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd"], os.environ, "router")
        time.sleep(.6)
    config = out/"routes.json"
    config.write_text(json.dumps(dict(network_rmw=network, dynamic_discovery=True,
                                      discovery_namespace="/audit", heaphook=hook)))
    rclpy.init()
    stack.callback(rclpy.try_shutdown)
    node = rclpy.create_node("wire_reader")
    stack.callback(node.destroy_node)
    native = dict(os.environ, LD_PRELOAD=hook, RMW_IMPLEMENTATION="rmw_agnocast")
    observer, sender = [launch([sys.executable, __file__, out, role], native, role)
                        for role in ("observer","sender")]
    gateway = launch([os.environ["TEST_GATEWAY_EXECUTABLE"], "--config", config], os.environ, "gateway")
    for i in range(3):
        values = []
        sub = node.create_subscription(Int32, topic, lambda m: values.append(m.data), 10)
        wait(lambda: sub.get_publisher_count() == 1, node)
        (out/f"go{i}").touch()
        wait(lambda: len(values) >= 10, node)
        for _ in range(5):
            rclpy.spin_once(node, timeout_sec=.03)
        assert values == list(range(i*10,i*10+10)), values
        node.destroy_subscription(sub)
        (out/f"removed{i}").touch()
        wait((out/f"withdrawn{i}").exists, node)
        wait(lambda: node.count_publishers(topic)==0, node)
        print(network, i, values, "withdrawn", flush=True)
    wait((out/"local").exists)
    sender.kill()
    sender.wait(timeout=3)
    (out/"killed").touch()
    assert observer.wait(timeout=18)==0
    print((out/"observer").read_text())
    assert gateway.poll() is None
