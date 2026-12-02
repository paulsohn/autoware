# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
import unittest
from unittest.mock import Mock

from server_fixture import probe_server


class ServerFixtureTest(unittest.TestCase):
    def setUp(self):
        self.environment = {
            "CARLA_HOST": "127.0.0.1",
            "CARLA_SERVER_ARTIFACT": "sha256:" + "a" * 64,
            "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp",
            "ROS_DOMAIN_ID": "103",
        }
        vehicle = Mock(spec_set=["has_attribute"])
        vehicle.has_attribute.return_value = True
        self.blueprints = Mock(spec_set=["find"])
        self.blueprints.find.return_value = vehicle
        # Expose only read operations; world mutation is outside this probe.
        world = Mock(spec_set=["get_map", "get_blueprint_library"])
        world.get_map.return_value.name = "/Game/Carla/Maps/Town10HD_Opt"
        world.get_blueprint_library.return_value = self.blueprints
        self.client = Mock(spec_set=["set_timeout", "get_server_version", "get_client_version", "get_world"])
        self.client.get_server_version.return_value = "1.0"
        self.client.get_client_version.return_value = "1.0"
        self.client.get_world.return_value = world
        self.factory = Mock(return_value=self.client)

    def test_records_observed_server_and_declared_identity(self):
        report = probe_server(self.environment, self.factory)
        self.assertEqual(report, {
            "host": "127.0.0.1",
            "port": 2000,
            "operator_declared_artifact": self.environment["CARLA_SERVER_ARTIFACT"],
            "server_version": "1.0",
            "client_version": "1.0",
            "map": "/Game/Carla/Maps/Town10HD_Opt",
            "test_rmw": "rmw_cyclonedds_cpp",
            "ros_domain_id": "103",
        })
        self.client.set_timeout.assert_called_once_with(5.0)

    def test_uses_the_selected_endpoint(self):
        self.environment.update(CARLA_HOST="simulator.example", CARLA_PORT="2010")
        probe_server(self.environment, self.factory)
        self.factory.assert_called_once_with("simulator.example", 2010)

    def test_requires_an_explicit_host_before_connecting(self):
        self.environment.pop("CARLA_HOST")
        with self.assertRaisesRegex(ValueError, "CARLA_HOST"):
            probe_server(self.environment, self.factory)
        self.factory.assert_not_called()

    def test_rejects_invalid_ports_before_connecting(self):
        for value in ("", "text", "0", "65536"):
            with self.subTest(port=value):
                self.environment["CARLA_PORT"] = value
                with self.assertRaisesRegex(ValueError, "CARLA_PORT"):
                    probe_server(self.environment, self.factory)
        self.factory.assert_not_called()

    def test_requires_an_immutable_artifact_identity(self):
        for value in ("", "latest", "sha256:1234", "sha256:" + "z" * 64):
            with self.subTest(artifact=value):
                self.environment["CARLA_SERVER_ARTIFACT"] = value
                with self.assertRaisesRegex(ValueError, "CARLA_SERVER_ARTIFACT"):
                    probe_server(self.environment, self.factory)
        self.factory.assert_not_called()

    def test_requires_the_selected_middleware_before_connecting(self):
        self.environment["RMW_IMPLEMENTATION"] = "other_rmw"
        with self.assertRaisesRegex(ValueError, "rmw_cyclonedds_cpp"):
            probe_server(self.environment, self.factory)
        self.factory.assert_not_called()

    def test_rejects_mismatched_versions(self):
        for server, client in (("0.9.15", "1.0"), ("1.0", "0.9.15"), ("1.0-dirty", "1.0")):
            with self.subTest(server=server, client=client):
                self.client.get_server_version.return_value = server
                self.client.get_client_version.return_value = client
                with self.assertRaisesRegex(ValueError, "CARLA 1.0 required"):
                    probe_server(self.environment, self.factory)

    def test_accepts_the_explicitly_selected_server_commit(self):
        self.environment["CARLA_SERVER_VERSION"] = "1.0-1234abcde"
        self.client.get_server_version.return_value = "1.0-1234abcde"
        report = probe_server(self.environment, self.factory)
        self.assertEqual(report["server_version"], "1.0-1234abcde")
        self.assertEqual(report["client_version"], "1.0")

    def test_rejects_an_unselected_server_commit(self):
        self.environment["CARLA_SERVER_VERSION"] = "1.0-1234abcde"
        self.client.get_server_version.return_value = "1.0-7654abcde"
        with self.assertRaisesRegex(ValueError, "expected server"):
            probe_server(self.environment, self.factory)

    def test_rejects_mutable_or_dirty_server_version_selection(self):
        for version in ("latest", "1.0-dirty", "1.0-1234abcde-dirty", "1.1", ""):
            with self.subTest(version=version):
                self.environment["CARLA_SERVER_VERSION"] = version
                with self.assertRaisesRegex(ValueError, "CARLA_SERVER_VERSION"):
                    probe_server(self.environment, self.factory)
        self.factory.assert_not_called()

    def test_accepts_the_explicitly_selected_client_server_pair(self):
        self.environment.update(CARLA_CLIENT_VERSION="1.0-f522b4626", CARLA_SERVER_VERSION="1.0-d795c0dc1")
        self.client.get_server_version.return_value = "1.0-d795c0dc1"
        self.client.get_client_version.return_value = "1.0-f522b4626"
        report = probe_server(self.environment, self.factory)
        self.assertEqual(report["client_version"], "1.0-f522b4626")
        self.assertEqual(report["server_version"], "1.0-d795c0dc1")

    def test_rejects_an_unselected_client_revision(self):
        self.environment["CARLA_CLIENT_VERSION"] = "1.0-f522b4626"
        with self.assertRaisesRegex(ValueError, "expected client"):
            probe_server(self.environment, self.factory)

    def test_rejects_a_dirty_client_selection_before_connecting(self):
        self.environment["CARLA_CLIENT_VERSION"] = "1.0-dirty"
        with self.assertRaisesRegex(ValueError, "CARLA_CLIENT_VERSION"):
            probe_server(self.environment, self.factory)
        self.factory.assert_not_called()

    def test_reports_an_unreachable_server(self):
        self.client.get_server_version.side_effect = RuntimeError("connection timed out")
        with self.assertRaisesRegex(RuntimeError, "127.0.0.1:2000.*connection timed out"):
            probe_server(self.environment, self.factory)

    def test_rejects_a_missing_native_vehicle_interface(self):
        self.blueprints.find.return_value.has_attribute.return_value = False
        with self.assertRaisesRegex(ValueError, "native Autoware vehicle interface"):
            probe_server(self.environment, self.factory)

    def test_reports_a_missing_sensor_blueprint(self):
        vehicle = self.blueprints.find.return_value
        self.blueprints.find.side_effect = [vehicle, RuntimeError("vehicle_status not found")]
        with self.assertRaisesRegex(RuntimeError, "incompatible.*vehicle_status not found"):
            probe_server(self.environment, self.factory)


if __name__ == "__main__":
    unittest.main()
