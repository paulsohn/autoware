# CARLA Town10HD map

This independent resource module supplies CARLA 1.0's published Town10HD map as
autoware_carla_map_asset. Consumers use the package index; root selects the
concrete provider. The simulator executable and its installation are external
test fixtures, not dependencies of this asset or the Autoware software product.

Source: [CARLA map resources at 3ea166118d2c3c094b13b15c5b7a66a9a279998d](https://github.com/carla-simulator/carla/tree/3ea166118d2c3c094b13b15c5b7a66a9a279998d/PythonAPI/examples/av_stacks/autoware/map_tools/maps/Town10HD).
Preserve the original map files. MODULE.bazel pins each download by SHA-256;
the files were also checked against their upstream Git blob IDs. The repository
publishes these resources under its MIT license. Payloads are fetched into
build caches, not committed into this checkout. Preserve the upstream notice
installed as LICENSE with the resource package.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| lanelet2_map.osm | 11799535 | ed06dba0dc480504300e1afbefbddec44fc9e38fef75416fc5d0957971ccd052 |
| pointcloud_map.pcd | 33178544 | e00f40ae2a6b3f1e3277cba6c8a1d4428452daff84aab2929b08220b118b2f01 |
| map_projector_info.yaml | 95 | 84c7f9f0acd71778fe6cd541bebb28fcba108a4e3ba0937edae323ba451f8697 |

The projection is Local. The binary PCD contains 2,073,647 XYZI points.
Keep this provider separate from the planning-simulator and raw-replay maps.
The resource/xacro gate is //bazel/tests/autoware_carla_interface_v2:resources_test.
Matched localization and driving in Town10HD_Opt require separate live evidence.

The minimal ament_cmake project downloads the same pinned files for colcon users.
With --symlink-install, installed map resources refer to the materialized build
tree. Source the resulting install/setup.bash before indexed lookup.
