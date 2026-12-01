# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Send recorded packets through three real hardware-disabled Nebula nodes."""
from contextlib import ExitStack, closing
import math
from pathlib import Path
import signal
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import unittest

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from rclpy.serialization import deserialize_message
import rclpy
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import PointCloud2
from velodyne_msgs.msg import VelodyneScan
import yaml

DATABASE = Path(sys.argv.pop(1)).resolve()


class OfflineDecoders(unittest.TestCase):
    def test_three_recorded_lidars(self):
        rclpy.init()
        peer = rclpy.create_node('offline_velodyne_peer')
        clock = peer.create_publisher(Clock, '/clock', 1)
        publishers, clouds = {}, {}
        processes = []
        try:
            with tempfile.TemporaryDirectory() as temporary, ExitStack() as stack:
                root = Path(temporary)
                binary = Path(get_package_prefix('nebula_velodyne')) / 'lib/nebula_velodyne/velodyne_ros_wrapper_node'
                for side, model in [('left', 'VLP16'), ('right', 'VLP16'), ('top', 'VLS128')]:
                    namespace = '/sensing/lidar/' + side
                    publishers[namespace + '/velodyne_packets'] = peer.create_publisher(
                        VelodyneScan, namespace + '/velodyne_packets', qos_profile_sensor_data)
                    peer.create_subscription(PointCloud2, namespace + '/velodyne_points',
                                             lambda message, name=side: clouds.setdefault(name, message),
                                             qos_profile_sensor_data)
                    config = yaml.safe_load((Path(get_package_share_directory('nebula_velodyne')) /
                                             'config' / (model + '.param.yaml')).read_text())
                    params = config['/**']['ros__parameters']
                    params.update(launch_hw=False, setup_sensor=False, frame_id='velodyne_' + side, use_sim_time=True,
                                  calibration_file=str(Path(get_package_share_directory('nebula_velodyne_decoders')) /
                                                       'calibration' / (model + '.yaml')))
                    path = root / (side + '.yaml')
                    path.write_text(yaml.safe_dump(config))
                    log = stack.enter_context(tempfile.NamedTemporaryFile(mode='w+', dir=root, prefix=side))
                    process = subprocess.Popen([str(binary), '--ros-args', '--params-file', str(path),
                                                '-r', '__ns:=' + namespace], stdout=log, stderr=subprocess.STDOUT)
                    processes.append((process, log))

                def output():
                    result = []
                    for _, log in processes:
                        result.append(Path(log.name).read_text()[-8000:])
                    return '\n'.join(result)

                deadline = time.monotonic() + 30
                while not all(p.get_subscription_count() for p in publishers.values()) and time.monotonic() < deadline:
                    self.assertTrue(all(p.poll() is None for p, _ in processes), output())
                    rclpy.spin_once(peer, timeout_sec=0.05)
                self.assertTrue(all(p.get_subscription_count() for p in publishers.values()), output())
                with closing(sqlite3.connect(DATABASE.as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
                    rows = db.execute('SELECT t.name,m.data FROM messages m JOIN topics t ON t.id=m.topic_id '
                                      'WHERE t.type="velodyne_msgs/msg/VelodyneScan" ORDER BY m.timestamp,m.id LIMIT 15').fetchall()
                for topic, data in rows:
                    scan = deserialize_message(data, VelodyneScan)
                    tick = Clock()
                    tick.clock = scan.header.stamp
                    clock.publish(tick)
                    publishers[topic].publish(scan)
                    rclpy.spin_once(peer, timeout_sec=0.05)
                deadline = time.monotonic() + 15
                while len(clouds) < 3 and time.monotonic() < deadline:
                    self.assertTrue(all(p.poll() is None for p, _ in processes), output())
                    rclpy.spin_once(peer, timeout_sec=0.05)
                self.assertEqual(set(clouds), {'left', 'right', 'top'}, output())
                for side, cloud in clouds.items():
                    self.assertEqual(cloud.header.frame_id, 'velodyne_' + side)
                    self.assertEqual(cloud.header.stamp.sec, 1585897255)
                    self.assertGreater(cloud.width * cloud.height, 1000)
                    self.assertEqual(len(cloud.data), cloud.row_step * cloud.height)
                    fields = {field.name: field for field in cloud.fields}
                    self.assertTrue({'x', 'y', 'z', 'intensity', 'return_type', 'channel', 'time_stamp'} <= fields.keys())
                    for i in range(min(cloud.width, 100)):
                        xyz = [struct.unpack_from('<f', cloud.data, i * cloud.point_step + fields[name].offset)[0]
                               for name in ('x', 'y', 'z')]
                        self.assertTrue(all(math.isfinite(value) for value in xyz))
                for process, _ in processes:
                    process.send_signal(signal.SIGINT)
                for process, _ in processes:
                    self.assertEqual(process.wait(timeout=10), 0, output())
        finally:
            for process, _ in processes:
                if process.poll() is None:
                    process.kill()
                    process.wait()
            peer.destroy_node()
            rclpy.shutdown()


if __name__ == '__main__':
    unittest.main()
