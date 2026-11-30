# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
import time
import signal
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import carla
import cv2
import numpy as np
import rclpy
from ament_index_python.packages import get_package_share_directory
from autoware_carla_interface.multi_camera_combiner_node import MultiCameraCombiner
from autoware_carla_interface.modules.sensor_kit_loader import SensorKitLoader
from cv_bridge import CvBridge
from sensor_msgs.msg import CompressedImage, Image


ENTRYPOINTS = sys.argv[1:]
del sys.argv[1:]


class RuntimeTest(unittest.TestCase):
    def test_bridge_entrypoint_reports_closed_server_and_cleans_up(self):
        share = Path(get_package_share_directory("autoware_carla_interface"))
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            parameters = {
                "host": "127.0.0.1", "port": reservation.getsockname()[1],
                "sync_mode": True, "timeout": 1, "fixed_delta_seconds": 0.05,
                "carla_map": "Town01", "ego_vehicle_role_name": "ego_vehicle",
                "spawn_point": "None", "vehicle_type": "vehicle.toyota.prius",
                "use_traffic_manager": False, "max_real_delta_seconds": 0.05,
                "sensor_mapping_file": str(share / "config/sensor_mapping_light_weight.yaml"),
            }
            args = [str(Path(ENTRYPOINTS[0]).absolute()), "--ros-args"]
            for name, value in parameters.items():
                args.extend(["-p", name + ":=" + (str(value).lower() if isinstance(value, bool) else str(value))])
            result = subprocess.run(args, capture_output=True, text=True, timeout=15)
        output = result.stdout + result.stderr
        self.assertGreater(result.returncode, 0, output)
        self.assertIn("time-out", output)
        self.assertIn("Cleanup complete.", output)

    def test_camera_entrypoint_starts_and_waits_for_inputs(self):
        with tempfile.TemporaryFile(mode="w+") as log:
            process = subprocess.Popen([str(Path(ENTRYPOINTS[1]).absolute())], stdout=log, stderr=log)
            try:
                end = time.monotonic() + 10
                while time.monotonic() < end:
                    self.assertIsNone(process.poll())
                    log.seek(0)
                    if "Waiting for images" in log.read():
                        break
                    time.sleep(0.05)
                else:
                    self.fail("camera command did not reach its input-waiting state")
                process.send_signal(signal.SIGINT)
                self.assertEqual(process.wait(timeout=5), 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)

    def test_indexed_sensor_resources_and_actual_native_conversions(self):
        share = Path(get_package_share_directory("autoware_carla_interface"))
        for name in ["accel_map.csv", "brake_map.csv", "steer_map.csv"]:
            self.assertTrue((share / name).is_file())
        for variant, cameras in [("sensor_mapping.yaml", 6), ("sensor_mapping_light_weight.yaml", 1)]:
            loader = SensorKitLoader()
            self.assertTrue(loader.load_sensor_mapping(str(share / "config" / variant)))
            configs = loader.build_sensor_configs(loader.sensor_mapping["default_sensor_kit_name"])
            self.assertEqual(sum(c.carla_type.startswith("sensor.camera.") for c in configs), cameras)
            self.assertEqual(sum(c.carla_type.startswith("sensor.lidar.") for c in configs), 1)
            self.assertEqual(sum(c.carla_type == "sensor.other.imu" for c in configs), 1)
            self.assertEqual(sum(c.carla_type == "sensor.other.gnss" for c in configs), 1)
        from autoware_carla_interface.modules.carla_utils import carla_location_to_ros_point
        point = carla_location_to_ros_point(carla.Location(x=2, y=3, z=4))
        self.assertEqual((point.x, point.y, point.z), (2, -3, 4))

    def test_real_compressed_camera_streams_and_grid_order(self):
        rclpy.init()
        node = MultiCameraCombiner()
        peer = rclpy.create_node("camera_combiner_peer")
        executor = rclpy.executors.SingleThreadedExecutor()
        executor.add_node(node)
        executor.add_node(peer)
        output = []
        sub = peer.create_subscription(Image, "/sensing/camera/all_cameras/image_raw", output.append, 10)
        names = node.camera_names
        pubs = [peer.create_publisher(CompressedImage, "/sensing/camera/" + n + "/image_raw/compressed", 10) for n in names]

        def wait(predicate, timeout=5):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                executor.spin_once(timeout_sec=0.01)
                if predicate():
                    return True
            return predicate()

        try:
            self.assertTrue(wait(lambda: all(p.get_subscription_count() for p in pubs)))
            messages = []
            for i in range(6):
                ok, data = cv2.imencode(".jpg", np.full((48, 64, 3), (i + 1) * 30, np.uint8))
                self.assertTrue(ok)
                msg = CompressedImage()
                msg.format = "jpeg"
                msg.data = data.tobytes()
                messages.append(msg)
            for pub, msg in zip(pubs[:5], messages[:5]):
                pub.publish(msg)
            self.assertFalse(wait(lambda: bool(output), 0.25))
            pubs[-1].publish(messages[-1])
            self.assertTrue(wait(lambda: bool(output)))
            image = CvBridge().imgmsg_to_cv2(output[-1], desired_encoding="bgr8")
            self.assertEqual(image.shape, (540, 1440, 3))
            self.assertEqual(output[-1].header.frame_id, "multi_camera")
            for row, indices in enumerate([[1, 0, 2], [4, 3, 5]]):
                for col, index in enumerate(indices):
                    np.testing.assert_allclose(image[row * 270 + 135, col * 480 + 240], (index + 1) * 30, atol=3)
        finally:
            peer.destroy_subscription(sub)
            executor.remove_node(node)
            executor.remove_node(peer)
            executor.shutdown()
            node.destroy_node()
            peer.destroy_node()
            rclpy.shutdown()


if __name__ == "__main__":
    unittest.main()
