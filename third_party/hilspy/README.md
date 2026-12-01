# Hilspy provider

The Linux x86-64 hilspy 0.17.1 abi3 wheel supplies the in-memory DBC transport used
by the original CARLA v2 tests. MODULE.bazel pins its URL and SHA-256. Preserve
the native extension, package resources and dist-info without installing into
the host Python environment. The consuming original suite passes all 69 cases
without skips, including the vehicle/IMU DBC round trips.

This provider does not configure CAN devices, run Ansible or qualify HILS.
The native CARLA ROS 2 product does not need a physical CAN transport.
