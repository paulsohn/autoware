# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
import io
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from autoware_carla_interface_v2.sensor_kit import load_sensor_kit
from autoware_carla_interface_v2.transforms import Pose
import xacro
import yaml

SENSOR_KIT = Path(sys.argv[1])


class ResourcesTest(unittest.TestCase):
    def test_indexed_town_map(self):
        share = Path(get_package_share_directory("autoware_carla_map_asset"))
        info = yaml.safe_load((share / "map_projector_info.yaml").read_text())
        self.assertEqual(info["projector_type"], "Local")
        with (share / "pointcloud_map.pcd").open("rb") as source:
            header = {}
            while True:
                line = source.readline().decode("ascii").strip()
                self.assertTrue(line)
                if line.startswith("#"):
                    continue
                name, *values = line.split()
                header[name] = values
                if name == "DATA":
                    break
            self.assertEqual(header["FIELDS"], ["x", "y", "z", "intensity"])
            self.assertEqual(header["DATA"], ["binary"])
            self.assertEqual(int(header["POINTS"][0]), 2073647)
            self.assertEqual(len(source.read()), 2073647 * 16)
        root = ET.parse(share / "lanelet2_map.osm").getroot()
        lanelets = [element for element in root.findall("relation") if any(
            tag.attrib == {"k": "type", "v": "lanelet"} for tag in element.findall("tag")
        )]
        self.assertGreater(len(lanelets), 0)

    def test_generated_urdf_matches_the_product_sensor_poses(self):
        share = Path(get_package_share_directory("awsim_sensor_kit_description"))
        calibration = yaml.safe_load((share / "config/sensors_calibration.yaml").read_text())
        mount = calibration["base_link"]["sensor_kit_base_link"]
        arguments = " ".join(f'{key}="{value}"' for key, value in mount.items())
        document = xacro.parse(io.StringIO(f'''<robot name="carla" xmlns:xacro="http://ros.org/wiki/xacro">
<link name="base_link"/>
<xacro:include filename="{share}/urdf/sensor_kit.xacro"/>
<xacro:sensor_kit_macro parent="base_link" {arguments}/>
</robot>'''))
        xacro.process_doc(document)
        root = ET.fromstring(document.toxml())
        joints = {}
        for joint in root.findall("joint"):
            origin = joint.find("origin")
            xyz = [float(value) for value in origin.get("xyz", "0 0 0").split()]
            rpy = [float(value) for value in origin.get("rpy", "0 0 0").split()]
            joints[joint.find("child").get("link")] = (joint.find("parent").get("link"), Pose(*xyz, *rpy))

        def pose(frame):
            chain, seen = [], set()
            while frame != "base_link":
                self.assertNotIn(frame, seen)
                seen.add(frame)
                frame, transform = joints[frame]
                chain.append(transform)
            result = Pose()
            for transform in reversed(chain):
                result = result.compose(transform)
            return result

        kit = load_sensor_kit(str(SENSOR_KIT))
        for sensor in kit.sensors:
            with self.subTest(sensor=sensor.name):
                # GNSS reports a map-frame pose but is physically at gnss_link.
                actual = pose("gnss_link" if sensor.blueprint == "sensor.other.autoware_gnss" else sensor.frame_id)
                expected = sensor.pose_in_base_link
                for component in ("x", "y", "z"):
                    self.assertAlmostEqual(getattr(actual, component), getattr(expected, component), places=8)
                # Compare transformed axes to avoid Euler-angle branch ambiguity.
                for axis in (Pose(x=1), Pose(y=1), Pose(z=1)):
                    a, b = actual.compose(axis), expected.compose(axis)
                    for component in ("x", "y", "z"):
                        self.assertAlmostEqual(getattr(a, component), getattr(b, component), places=8)

    def test_indexed_sensing_launches(self):
        share = Path(get_package_share_directory("awsim_sensor_kit_launch"))
        for name in ("sensing", "imu", "lidar"):
            self.assertEqual(ET.parse(share / "launch" / (name + ".launch.xml")).getroot().tag, "launch")
        self.assertTrue((share / "config/crop_box_filter_self.param.yaml").is_file())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
