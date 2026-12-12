"""Compare actual match callbacks with inventory after joins, teardown and peer death."""
import os
from pathlib import Path
import subprocess
import sys
import time

import rclpy
from rclpy.event_handler import PublisherEventCallbacks, SubscriptionEventCallbacks
from std_msgs.msg import String


def wait_for(count):
    end = time.monotonic() + 5
    while current != [count, count]:
        assert time.monotonic() < end, (current, count)
        rclpy.spin_once(node, timeout_sec=.05)
    assert pub.get_subscription_count() == sub.get_publisher_count() == count


def record(index):
    def update(status):
        assert current[index] + status.current_count_change == status.current_count
        current[index] = status.current_count
        changes[index] += abs(status.current_count_change)
    return update


def add_pairs(n):
    return [(node.create_publisher(String, '/watch_in', 4),
             node.create_subscription(String, '/watch_out', lambda _: None, 4)) for _ in range(n)]


def drop(pairs):
    for writer, reader in pairs:
        assert node.destroy_subscription(reader)
        assert node.destroy_publisher(writer)


rclpy.init()
peer = len(sys.argv) > 1
node = rclpy.create_node('watch_peer' if peer else 'watch_fixture')
assert '/pending/' + os.environ['REVIEW_ARM'] + '/librmw_agnocast.so' in Path('/proc/self/maps').read_text()
if peer:
    pairs = add_pairs(5)
    print('online', flush=True)
    input()
else:
    current = [0, 0]
    changes = [0, 0]
    # A listener registered after the existing peers needs a complete snapshot.
    initial = add_pairs(3)
    pub = node.create_publisher(String, '/watch_out', 4,
                                event_callbacks=PublisherEventCallbacks(matched=record(0)))
    sub = node.create_subscription(String, '/watch_in', lambda _: None, 4,
                                   event_callbacks=SubscriptionEventCallbacks(matched=record(1)))
    wait_for(3)
    drop(initial)
    wait_for(0)
    for n in (1, 40, 2, 12):
        pairs = add_pairs(n)
        wait_for(n)
        drop(pairs)
        wait_for(0)
    for kill in (False, True, False):
        child = subprocess.Popen([sys.executable, __file__, 'peer'], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, text=True)
        try:
            assert any(line.strip() == 'online' for line in child.stdout)
            wait_for(5)
            if kill:
                child.kill()
            child.communicate(None if kill else '\n', timeout=6)
            assert child.returncode == (-9 if kill else 0)
            wait_for(0)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    assert changes == [146, 146], changes
    print('publisher and subscription callbacks verified', changes)
node.destroy_node()
rclpy.shutdown()
