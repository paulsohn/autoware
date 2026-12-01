# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
import yaml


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

if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
