# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Qualify the matched replay map's bytes, projection and portable index."""
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
import yaml

PACKAGE = 'autoware_replay_map_asset'
DIGESTS = {
    'lanelet2_map.osm': 'db951e71e49b9663e81f6c6b557a37dc7aaf41b8ef02cc2db99e79bf09dba000',
    'pointcloud_map.pcd': '63cfc18d32c9a46db0b7546b75be522e307abef6af08e207f792f6c2a09d126a',
    'map_projector_info.yaml': 'c735f3f8ebb08f3a891b914c19d7d5f7d6c7cb0a83177dd57798d1eafaaa6d4f',
}


class ReplayMap(unittest.TestCase):
    def test_matched_payload_and_existing_map_coexist(self):
        share = Path(get_package_share_directory(PACKAGE))
        for name, expected in DIGESTS.items():
            self.assertEqual(hashlib.sha256((share / name).read_bytes()).hexdigest(), expected)
        self.assertEqual(yaml.safe_load((share / 'map_projector_info.yaml').read_text()),
                         {'projector_type': 'MGRS', 'vertical_datum': 'WGS84', 'mgrs_grid': '54SUE'})
        osm = ET.parse(share / 'lanelet2_map.osm').getroot()
        self.assertEqual(len(osm.findall('node')), 469)
        self.assertEqual(len(osm.findall('relation')), 84)
        with (share / 'pointcloud_map.pcd').open('rb') as stream:
            header = {}
            while line := stream.readline():
                if not line.startswith(b'#'):
                    key, *values = line.decode().split()
                    header[key] = values
                    if key == 'DATA':
                        break
            self.assertEqual(header['DATA'], ['binary'])
            self.assertEqual(header['FIELDS'], ['x', 'y', 'z', '_'])
            self.assertEqual(header['POINTS'], ['326867'])
        original = Path(get_package_share_directory('autoware_map_asset'))
        self.assertEqual(yaml.safe_load((original / 'map_projector_info.yaml').read_text())['mgrs_grid'], '54SVE')
        self.assertNotEqual(original, share)

    def test_exported_resources_are_publicly_readable(self):
        share = Path(get_package_share_directory(PACKAGE))
        for name in DIGESTS:
            mode = (share / name).stat().st_mode
            self.assertEqual(mode & 0o444, 0o444, name)
            self.assertEqual(mode & 0o111, 0, name)

    def test_relocated_lookup(self):
        with tempfile.TemporaryDirectory() as temporary:
            prefix = Path(temporary)
            destination = prefix / 'share' / PACKAGE
            shutil.copytree(get_package_share_directory(PACKAGE), destination)
            marker = prefix / 'share/ament_index/resource_index/packages' / PACKAGE
            marker.parent.mkdir(parents=True)
            marker.touch()
            with patch.dict(os.environ, AMENT_PREFIX_PATH=str(prefix)):
                self.assertEqual(Path(get_package_share_directory(PACKAGE)), destination)
                self.assertTrue(all((destination / name).is_file() for name in DIGESTS))


if __name__ == '__main__':
    unittest.main()
