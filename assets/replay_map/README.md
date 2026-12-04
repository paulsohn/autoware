# Official sensor-replay map

This resource-only module exposes the matched map for AWF's
[rosbag replay tutorial](https://docs.autoware.org/main/simulation/rosbag-replay-simulation/)
as autoware_replay_map_asset. The existing autoware_map_asset planning map stays
unchanged. Root selects the local module; consumers declare its public
ament_index target and resolve the package share, without HOME/workspace paths.

Source: [sample-map-rosbag.zip](https://autoware-files.s3.us-west-2.amazonaws.com/maps/demos/sample-map-rosbag.zip).
Copyright 2020 TIER IV, Inc., as attributed by the tutorial. Source URL and
checksums were verified on 2026-12-01. The archive is 3,069,199 bytes with SHA-256
07e2da0b0bf12e2324f7083c2ce5556fb8044c50cef1da6428ab9084c3903bc8.
The checksum defines the accepted input; no map payload is committed or edited.
The Bazel acquisition rule normalizes these public data files to mode 0644.
The upstream ZIP stores its PCD as 0600, which is unreadable to a non-root runtime
after root-owned image assembly. This changes permissions only, preserving the
payload checksums below.

| Installed file | Bytes | SHA-256 |
| --- | ---: | --- |
| lanelet2_map.osm | 184502 | db951e71e49b9663e81f6c6b557a37dc7aaf41b8ef02cc2db99e79bf09dba000 |
| pointcloud_map.pcd | 5233968 | 63cfc18d32c9a46db0b7546b75be522e307abef6af08e207f792f6c2a09d126a |
| map_projector_info.yaml | 60 | c735f3f8ebb08f3a891b914c19d7d5f7d6c7cb0a83177dd57798d1eafaaa6d4f |

The projection is MGRS / 54SUE / WGS84. The OSM has 469 nodes and 84 relations;
the binary XYZ/padding PCD declares 326,867 points. Do not substitute the planning
map, which uses grid 54SVE, or invent a legacy map_config.yaml absent upstream.
The paired recording is a test input declared under bazel/tests/modular_replay,
not a dependency of this independent asset module.

For the indexed lookup, hashes, coexistence and relocation gate:

```sh
bazel test --config=runtime --config=no-agnocast --test_output=errors \
  //bazel/tests/modular_replay:map_test
```

For existing ROS/colcon developers, this module supplies minimal ament_cmake
installation using the same pinned download. Use isolated build/install roots
and --symlink-install; source the generated install/setup.bash. The installed
three payloads remain symlinks to materialized build-tree files. The resource-only
Jazzy interoperability check does not qualify an Autoware C++ build under Jazzy.
