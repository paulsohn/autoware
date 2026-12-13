"""Check the deployment file boundary independently of ROS and the device."""

import unittest

from gateway_config import configured_routes


class GatewayConfigTest(unittest.TestCase):
    defaults = {"network_rmw": "rmw_zenoh_cpp", "heaphook": "/hook"}

    def test_reject_legacy_formats(self):
        route = dict(self.defaults, direction="export", type="std_msgs/msg/String",
                     source="/local", destination="/remote")
        argv = ["export", route["type"], "/local", "/remote",
                "--network-rmw=rmw_zenoh_cpp", "--heaphook=/hook"]
        for config in (argv, route, dict(route, dynamic_discovery=False)):
            with self.subTest(config=config), self.assertRaises(ValueError):
                configured_routes(config)

    def test_require_explicit_discovery(self):
        config = dict(self.defaults, exports=[{"topic": "/local"}])
        for fields in ({}, {"dynamic_discovery": "false"}, {"dynamic_discovery": 0}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                configured_routes({**config, **fields})
        self.assertEqual(configured_routes(dict(self.defaults, dynamic_discovery=True)), [])

    def test_route_directions(self):
        routes = configured_routes(dict(
            self.defaults, dynamic_discovery=False,
            exports=[{"topic": "/a", "remap_to": "/b"}],
            imports=[{"topic": "/c", "remap_from": "/d"}]))
        self.assertEqual([route[:4] for route in routes],
                         [["export", "?", "/a", "/b"], ["import", "?", "/d", "/c"]])


if __name__ == "__main__":
    unittest.main()
