# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from autoware_carla_interface_v2.sensor_kit import load_sensor_kit

COMMANDS = sys.argv[1:]


class RuntimeTest(unittest.TestCase):
    def test_indexed_sensor_kit_and_launch_resources(self):
        share = Path(get_package_share_directory("autoware_carla_interface_v2"))
        kit = load_sensor_kit(str(share / "config/sensor_kit.yaml"))
        self.assertEqual(kit.vehicle_blueprint, "vehicle.lincoln.mkz")
        for name in ("autoware_carla_interface_v2", "autoware_carla_scenario", "autoware_hils"):
            self.assertEqual(ET.parse(share / "launch" / (name + ".launch.xml")).getroot().tag, "launch")
        self.assertTrue((share / "config/hils/carla_autoware.dbc").is_file())

    def test_console_scripts_are_indexed(self):
        prefix = Path(get_package_prefix("autoware_carla_interface_v2"))
        for name in ("autoware_carla_interface_v2", "spectator_follow", "hils_vehicle_interface", "hils_geo_map"):
            self.assertTrue((prefix / "lib/autoware_carla_interface_v2" / name).is_file(), name)

    def test_command_help_without_a_server(self):
        self.assertEqual(len(COMMANDS), 2)
        for command in COMMANDS:
            with self.subTest(command=command):
                result = subprocess.run(
                    [str(Path(command).resolve()), "--help"],
                    text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15,
                )
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertIn("usage:", result.stdout.lower())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
