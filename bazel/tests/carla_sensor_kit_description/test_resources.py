# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import unittest

from ament_index_python.packages import get_package_share_directory
import xacro
import yaml


class ResourceTest(unittest.TestCase):
    def test_calibration_is_indexed(self):
        share = Path(get_package_share_directory("carla_sensor_kit_description"))
        config = yaml.safe_load((share / "config/sensor_kit_calibration.yaml").read_text())
        self.assertIn("CAM_FRONT/camera_link", config["sensor_kit_base_link"])
        self.assertIn("velodyne_top_base_link", config["sensor_kit_base_link"])

    def test_urdf_expands_with_declared_resource_dependencies(self):
        share = Path(get_package_share_directory("carla_sensor_kit_description"))
        model = xacro.process_file(str(share / "urdf/sensors.xacro"))
        links = {node.getAttribute("name") for node in model.getElementsByTagName("link")}
        self.assertIn("sensor_kit_base_link", links)
        self.assertIn("velodyne_top_base_link", links)
        self.assertGreater(len(links), 8)


if __name__ == "__main__":
    unittest.main()
