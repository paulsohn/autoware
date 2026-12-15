"""Two live subscriptions, seventeen independent publisher pools and replacement."""
import os
import subprocess
import sys
import time
import rclpy
from std_msgs.msg import Int32

with rclpy.init():
    node = rclpy.create_node(f"many_{os.getpid()}", enable_rosout=False, start_parameter_services=False)
    if len(sys.argv) > 1:
        pub = node.create_publisher(Int32, "/many", 32)
        print("ready", flush=True)
        for line in sys.stdin:
            pub.publish(Int32(data=int(line)))
            print("sent", flush=True)
    else:
        seen = [[], []]
        subs = [node.create_subscription(Int32, "/many", lambda m, s=s: s.append(m.data), 64)
                for s in seen]
        children = []
        def start():
            child = subprocess.Popen([sys.executable, __file__, "pub"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, text=True)
            children.append(child)
            assert child.stdout.readline().strip() == "ready"
        def send(offset):
            for i, child in enumerate(children):
                print(i + offset, file=child.stdin, flush=True)
            for child in children:
                assert child.stdout.readline().strip() == "sent"
            end = time.monotonic() + 4
            while min(map(len, seen)) < len(children) and time.monotonic() < end:
                rclpy.spin_once(node, timeout_sec=0.05)
            for s in seen:
                assert sorted(s) == list(range(offset, offset + len(children))), seen
                s.clear()
            print("both readers received", len(children), "from", offset, flush=True)
        try:
            start()
            send(0)
            for _ in range(16):
                start()
            send(100)
            send(200)
            old = children.pop()
            old.stdin.close()
            assert old.wait(timeout=5) == 0
            start()
            send(300)
        finally:
            for child in children:
                child.stdin.close()
            for child in children:
                assert child.wait(timeout=5) == 0
    node.destroy_node()
