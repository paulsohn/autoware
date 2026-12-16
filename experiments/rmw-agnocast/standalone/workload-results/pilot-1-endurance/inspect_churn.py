"""Recreate a same-topic endpoint pair and inspect rclpy callback group bookkeeping."""
import argparse
import gc
from pathlib import Path
import time
import tracemalloc

import rclpy
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.utilities import get_rmw_implementation_identifier
from std_msgs.msg import String


def snapshot(node, count):
    gc.collect()
    entities = node.default_callback_group.entities
    expired = sum(ref() is None for ref in entities)
    rss = Path("/proc/self/status").read_text().split("RssAnon:")[1].split()[0]
    print("sample", count, rss, len(entities), expired, tracemalloc.get_traced_memory()[0],
          flush=True)


def run(node, args):
    print("inspecting", get_rmw_implementation_identifier(), args, flush=True)
    if args.trace:
        tracemalloc.start()
    for i in range(1, args.count + 1):
        if args.stop and args.stop.exists():
            return
        group = MutuallyExclusiveCallbackGroup() if args.separate else None
        if args.only not in ("writer", "idle"):
            sub = node.create_subscription(String, "/pilot/churn", lambda msg: None, 1,
                                           callback_group=group)
        if args.only not in ("reader", "idle"):
            pub = node.create_publisher(String, "/pilot/churn", 1, callback_group=group)
            if args.only != "empty":
                pub.publish(String(data=f"{i}|" + chr(65 + i % 26) * (4096 + i % 997)))
            if not node.destroy_publisher(pub):
                raise RuntimeError("publisher removal failed")
            del pub
        if args.only not in ("writer", "idle"):
            if not node.destroy_subscription(sub):
                raise RuntimeError("subscription removal failed")
            del sub
        del group
        if i == 100 or i % 500 == 0:
            snapshot(node, i)
            if args.trace and i == 100:
                base = tracemalloc.take_snapshot()
        if args.interval:
            time.sleep(args.interval)
    if args.trace:
        for change in tracemalloc.take_snapshot().compare_to(base, "lineno")[:5]:
            print(change)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--separate", action="store_true")
    parser.add_argument("--stop", type=Path)
    parser.add_argument("--count", type=int, default=2000)
    parser.add_argument("--interval", type=float, default=0.005)
    parser.add_argument("--only", choices=["reader", "writer", "empty", "idle"])
    options = parser.parse_args()
    rclpy.init()
    node = rclpy.create_node("inspect_churn", enable_rosout=False)
    try:
        run(node, options)
        import ctypes
        ctypes.CDLL(None).malloc_trim(0)
        snapshot(node, "trim")
    finally:
        node.destroy_node()
        rclpy.shutdown()
