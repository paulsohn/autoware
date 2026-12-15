"""Exercise concurrent graph queries across contexts during publisher churn."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
from threading import Barrier

import rclpy
from rclpy.context import Context
from std_msgs.msg import String


def make(ctx, name):
    return rclpy.create_node(name, context=ctx, enable_rosout=False,
                             start_parameter_services=False)


def run():
    topic = f'/cache_cycle_{os.getpid()}'
    domain = int(os.environ['ROS_DOMAIN_ID'])
    peer = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), topic],
        env=dict(os.environ, ROS_DOMAIN_ID=str((domain + 1) % 101)),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    contexts = []
    nodes = []
    try:
        assert peer.stdout.readline().strip() == "ready"
        for _ in range(2):
            ctx = Context()
            ctx.init(domain_id=domain)
            contexts.append(ctx)
        owner = make(contexts[0], 'owner')
        nodes.append(owner)
        for i in range(4):
            nodes.append(make(contexts[i // 2], f'watch_{i}'))
        barrier = Barrier(5, timeout=10)

        def observe(node):
            for k in range(201):
                barrier.wait()
                assert node.count_publishers(topic) == k % 2, k
                assert len(node.get_publishers_info_by_topic(topic)) == k % 2, k
                barrier.wait()

        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(observe, node) for node in nodes[1:]]
            for k in range(201):
                if k % 2:
                    pub = owner.create_publisher(String, topic, 1)
                elif k:
                    assert owner.destroy_publisher(pub)
                barrier.wait()
                barrier.wait()
            for f in futures:
                f.result()
        assert peer.poll() is None
        print("100 endpoint cycles, 4 concurrent observers, 2 local contexts, 2 domains passed")
    finally:
        peer.stdin.close()
        assert peer.wait(timeout=5) == 0
        for n in reversed(nodes):
            n.destroy_node()
        for ctx in reversed(contexts):
            ctx.try_shutdown()


if __name__ == '__main__':
    if len(sys.argv) == 1:
        run()
    else:
        with rclpy.init():
            node = make(None, 'other_domain')
            publisher = node.create_publisher(String, sys.argv[1], 1)
            assert node.count_publishers(sys.argv[1]) == 1
            print("ready", flush=True)
            sys.stdin.read()
            node.destroy_node()
