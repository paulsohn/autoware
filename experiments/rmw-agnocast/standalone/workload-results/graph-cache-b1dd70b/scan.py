"""Compare query-thread read counts as unrelated graph records increase."""
from pathlib import Path
import statistics
import sys
import time

import rclpy
from std_msgs.msg import String

def calls():
    return int(Path("/proc/thread-self/io").read_text().split("syscr: ")[1].split()[0])

with rclpy.init():
    nodes = [rclpy.create_node("observer_" + str(i), enable_rosout=False,
                               start_parameter_services=False) for i in range(5)]
    assert sys.argv[1] in Path("/proc/self/maps").read_text()
    owner = nodes[-1]
    topic = "/measured"
    def check(expected):
        start = calls()
        for node in nodes[:-1]:
            assert node.count_publishers(topic) == expected
        return calls() - start
    pubs = []
    for n in (0, 32, 128):
        while len(pubs) < n:
            pubs.append(owner.create_publisher(String, "/extra_" + str(len(pubs)), 1))
        time.sleep(.1)
        check(0)
        quiet, added, removed = [], [], []
        for i in range(12):
            quiet.append(check(0))
            p = owner.create_publisher(String, topic, 1)
            added.append(check(1))
            assert owner.destroy_publisher(p)
            removed.append(check(0))
        print(sys.argv[1], n, "quiet/add/remove", *map(statistics.median, (quiet, added, removed)))
    for node in reversed(nodes):
        node.destroy_node()
