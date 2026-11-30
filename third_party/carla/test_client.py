# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import socket
import unittest

import carla


class ClientTest(unittest.TestCase):
    def test_native_geometry_and_protocol_version(self):
        transform = carla.Transform(carla.Location(x=2, y=3, z=4), carla.Rotation(yaw=90))
        point = transform.transform(carla.Location(x=1))
        self.assertAlmostEqual(point.x, 2, places=5)
        self.assertAlmostEqual(point.y, 4, places=5)
        self.assertAlmostEqual(point.z, 4, places=5)
        self.assertTrue(carla.Client("127.0.0.1", 2000).get_client_version().startswith("0.9.15"))

    def test_declared_zlib_is_loaded_from_the_private_runtime(self):
        native_root = Path(carla.__file__).resolve().parents[1]
        maps = Path("/proc/self/maps").read_text()
        for name in ["libz.so.1", "libstdc++.so.6"]:
            self.assertIn(str(native_root / "carla_0_9_15.libs" / name), maps)

    def test_closed_endpoint_reports_rpc_failure(self):
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            client = carla.Client("127.0.0.1", reservation.getsockname()[1])
            client.set_timeout(0.1)
            with self.assertRaises(RuntimeError):
                client.get_world()


if __name__ == "__main__":
    unittest.main()
