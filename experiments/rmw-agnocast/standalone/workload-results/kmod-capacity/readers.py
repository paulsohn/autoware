"""Four independent readers share a live writer across barrier-synchronized rounds."""
import os
import subprocess
import sys
import time
import rclpy
from std_msgs.msg import Int32
from rclpy.executors import _rclpy


def read(node):
    sub = node.create_subscription(Int32, "/parallel", lambda _: None, 64)
    wait = _rclpy.WaitSet(1, 0, 0, 0, 0, 0, node.context.handle)
    print("ready", flush=True)
    for line in sys.stdin:
        expected = int(line)
        for i in range(16):
            wait.clear_entities()
            wait.add_subscription(sub.handle)
            wait.wait(2_000_000_000)
            assert sub.handle.pointer in wait.get_ready_entities("subscription")
            assert sub.handle.take_message(Int32, False)[0].data == expected + i
        print("done", flush=True)


def write(node):
    children = []
    try:
        for i in range(4):
            child = subprocess.Popen([sys.executable, __file__, "read"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, text=True)
            children.append(child)
            assert child.stdout.readline().strip() == "ready"
        for round_id in range(12):
            pub = node.create_publisher(Int32, "/parallel", 64)
            deadline = time.monotonic() + 3
            while pub.get_subscription_count() != len(children):
                assert time.monotonic() < deadline
                time.sleep(.002)
            for child in children:
                print(16 * round_id, file=child.stdin, flush=True)
            for i in range(16):
                pub.publish(Int32(data=16 * round_id + i))
            for child in children:
                assert child.stdout.readline().strip() == "done"
            assert node.destroy_publisher(pub)
        print("parallel: 4 x 12 x 16 deliveries verified")
    finally:
        for child in children:
            child.stdin.close()
        for child in children:
            assert child.wait(timeout=5) == 0


with rclpy.init():
    node = rclpy.create_node(f"parallel_{os.getpid()}", enable_rosout=False, start_parameter_services=False)
    (read if len(sys.argv) > 1 else write)(node)
    node.destroy_node()
