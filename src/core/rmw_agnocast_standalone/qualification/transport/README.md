# Shared transport checks in disposable guests

Run on x86-64 Linux with KVM, QEMU, static BusyBox, static C++ runtime
libraries, CMake, cpio and kmod. Use a built Linux kernel tree containing
bzImage and Module.symvers. The guest needs module unloading, tracepoints,
memfd, IPC namespaces, POSIX mqueues, procfs, sysfs, devtmpfs, initramfs,
virtio 9p and loopback. Neither script replaces the host driver.

## Prepare a Lyrical workspace

Build at /ws in a Lyrical environment. The guest mounts that workspace
at the same path. Use an isolated colcon install and a matching Lyrical
root filesystem with the same /usr and /opt/ros/lyrical. Start with
the patched rcl, rclcpp, agnocast_buffer, native message packages,
CIE configurator and discovery dependencies already built and sourced.
Use a fresh prefix for the packages below. Keep the same compiler and
Release flags as the underlay. This run used Clang 21 and GCC 15 headers.

Copy only the standalone probe sources into a separate CMake project.
Keep the qualification directory itself outside colcon discovery.

```bash
cd /ws
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export CC=clang-21
export CXX=clang++-21
export CMAKE_BUILD_PARALLEL_LEVEL=1
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export ENABLE_AGNOCAST=1
mkdir -p src/memfd_retry
cp qualification/transport/CMakeLists.txt qualification/transport/probe.cpp src/memfd_retry/
colcon build --base-paths src --packages-select agnocast_transport --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
source install/local_setup.bash
colcon build --base-paths src --executor sequential --packages-select agnocastlib agnocast_components agnocast_sample_application --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
source install/local_setup.bash
colcon build --base-paths src --packages-select rmw_agnocast --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
colcon build --base-paths src/memfd_retry --cmake-args -DCMAKE_BUILD_TYPE=Release -DTEST_TRANSPORT=ON
bash qualification/transport/links.bash
```

The link check requires both client libraries to resolve the same transport.
It rejects a client dependency in either direction or rcl/rclcpp in the transport.

## Boot the guests

Start at the checkout root on the host. Set the four paths to your
kernel build output, Lyrical filesystem, completed workspace and released
heap hook. Use a new scratch directory for every run.

```bash
scripts="$PWD/qualification/transport"
kernel=/path/to/kernel/output
root=/path/to/lyrical/rootfs
workspace=/path/to/workspace
hook=/path/to/libagnocast_heaphook.so
scratch=$(mktemp -d)
cd "$scratch"
bash "$scripts/run-driver" "$kernel"
bash "$scripts/run-clients" "$kernel" "$root" "$workspace" "$hook"
```

Inspect result.txt and clients.log in the scratch directory. The first
guest reloads the module for each case. It checks first mapping, late
access, separate tmpfs mounts, descriptor exhaustion, finite slot capacity
and process churn. The second guest verifies the driver's version and
source ID, repeats both retry cases via the C++ transport and runs the IPC
test. The native talker and listener must keep exchanging messages during
three RMW tests. All 31 RMW tests then run with native processes stopped.
The native discovery agent and bridge are disabled for this check.
