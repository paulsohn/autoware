import ctypes
from pathlib import Path
import sys
import rclpy
from rclpy.duration import Duration
from rclpy.qos import QoSProfile
from std_srvs.srv import SetBool

probe = ctypes.CDLL(None)
with rclpy.init():
    node = rclpy.create_node("lease_recheck")
    assert sys.argv[1] in Path("/proc/self/maps").read_text()
    qos = QoSProfile(depth=5, liveliness_lease_duration=Duration(nanoseconds=120000000))
    service = node.create_service(SetBool, "/finite", lambda req, res: res, qos_profile=qos)
    client = node.create_client(SetBool, "/finite", qos_profile=qos)
    assert client.wait_for_service(timeout_sec=3.0)
    results = []
    for _ in range(20):
        probe.arm_lease_probe()
        results.append(client.service_is_ready())
        assert probe.probe_status() == 3, probe.probe_status()
    node.destroy_node()
    print("available after concurrent renewal", sum(results), "/", len(results))
    assert sum(results) == int(sys.argv[2])
