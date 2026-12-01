# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
from importlib import metadata
from pathlib import Path
import socket
import unittest

from typesafe_carla import carla_build
import typesafe_carla.carla as carla


class ClientTest(unittest.TestCase):
    def test_matching_prebuilt_and_protocol(self):
        self.assertEqual(metadata.version("typesafe-carla"), "0.8.7")
        self.assertEqual(metadata.version("typesafe-carla-toolchain"), "0.19.3")
        self.assertTrue(carla_build.prebuilt_is_current())
        self.assertEqual(carla.Client("127.0.0.1", 2000).get_client_version(), "1.0")

    def test_native_geometry(self):
        transform = carla.Transform(carla.Location(x=2, y=3, z=4), carla.Rotation(yaw=90))
        point = transform.transform(carla.Location(x=1))
        self.assertAlmostEqual(point.x, 2, places=5)
        self.assertAlmostEqual(point.y, 4, places=5)
        self.assertAlmostEqual(point.z, 4, places=5)

    def test_declared_native_payload_is_loaded(self):
        maps = Path("/proc/self/maps").read_text()
        import typesafe_carla
        import typesafe_carla_toolchain

        native = Path(typesafe_carla.__file__).resolve().parent
        toolchain = typesafe_carla_toolchain.codon_dir()
        self.assertIn(str(native / "_native/refs/1.0/libtypesafe_carla_ffi.so"), maps)
        self.assertIn(str(toolchain / "lib/codon/libcodonrt.so"), maps)
        candidates = [native / "_native/refs/1.0/libstdc++.so.6", toolchain / "lib/codon/libstdc++.so.6"]
        self.assertTrue(any(str(path.resolve()) in maps for path in candidates))

    def test_closed_endpoint_reports_failure(self):
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            client = carla.Client("127.0.0.1", reservation.getsockname()[1])
            client.set_timeout(0.1)
            with self.assertRaises(RuntimeError):
                client.get_world()


if __name__ == "__main__":
    unittest.main()
