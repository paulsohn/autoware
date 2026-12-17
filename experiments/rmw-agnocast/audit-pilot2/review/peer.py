"""Observe a peer's actual discovery snapshots and route recovery."""
import os
from pathlib import Path
import sys
import time
import rclpy
from std_msgs.msg import Int32

out = Path(sys.argv[1])
rclpy.init()
node = rclpy.create_node("peer_reader")
values = []
reader = node.create_subscription(Int32, "/audit/sub/live", lambda msg: values.append(msg.data), 10)
fixed = []
control = node.create_subscription(Int32, "/fixed_local", lambda msg: fixed.append(msg.data), 10)


def wait(fn):
    deadline = time.monotonic()+20
    while not fn():
        if time.monotonic() > deadline:
            raise TimeoutError((values,fixed,reader.get_publisher_count()))
        rclpy.spin_once(node,timeout_sec=.05)


for n in range(3):
    wait((out/f"ready{n}").exists)
    wait(lambda:reader.get_publisher_count()==int(n!=1) and control.get_publisher_count()==1)
    # Both native subscriptions and both network endpoints must be ready.
    if n != 1:
        wait(lambda:(out/"sender.log").read_text().count("source armed topic=/audit/sub/live") >= 1+n//2)
    time.sleep(.5)
    (out/f"send{n}").touch()
    wait(lambda:n in fixed and (n==1 or n in values))
    (out/f"next{n}").touch()
assert fixed==[0,1,2] and values==[0,2]
print("peer",os.stat("/proc/self/ns/ipc").st_ino,"fixed",fixed,"dynamic",values)
node.destroy_node()
rclpy.shutdown()
