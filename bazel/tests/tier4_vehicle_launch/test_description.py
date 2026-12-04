# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Execute the original vehicle-description command at both installation paths."""
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchContext
from launch.frontend.parse_substitution import parse_substitution
from launch.utilities import perform_substitutions


class VehicleDescription(unittest.TestCase):
    def test_xacro_command_with_relocated_paths(self):
        vehicle = Path(get_package_share_directory('tier4_vehicle_launch'))
        sensor = Path(get_package_share_directory('sample_sensor_kit_description'))
        value = ET.parse(vehicle / 'launch/vehicle.launch.xml').find(
            './/param[@name="robot_description"]').attrib['value']
        with tempfile.TemporaryDirectory(prefix='vehicle-launch-') as temporary:
            for name in ('plain', 'with spaces'):
                with self.subTest(path=name):
                    root = Path(temporary) / name
                    shutil.copytree(vehicle, root / 'vehicle')
                    shutil.copytree(sensor / 'config', root / 'calibration')
                    context = LaunchContext()
                    context.launch_configurations.update(
                        model_file=str(root / 'vehicle/urdf/vehicle.xacro'),
                        vehicle_model='sample_vehicle', sensor_model='sample_sensor_kit',
                        config_dir=str(root / 'calibration'))
                    with patch.dict(os.environ, PATH=get_package_prefix('xacro') + '/bin:' + os.environ['PATH']):
                        robot = ET.fromstring(perform_substitutions(context, parse_substitution(value)))
                    self.assertEqual(robot.tag, 'robot')
                    self.assertIn('base_link', [link.attrib['name'] for link in robot.findall('link')])
                    self.assertGreater(len(robot.findall('joint')), 10)


if __name__ == '__main__':
    unittest.main()
