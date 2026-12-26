# Qualify the sequential wait and publisher changes

## Middleware and shared storage

Start with the disposable [wait and layout builds](../README.md) from
`434a468` and the [routed loan fixture](../../../routing/README.md).
The adoption check needs the unchanged `path-wait-clean`, `path-layout`
and `integrated-stress` directories. Use the current checkout for the
RMW and its additional tests. From the pilot root run

```bash
q=$PWD/qualification/v3/power/paths/qualification
bash "$q/combined-check"
```

This builds the RMW against the already qualified rclcpp install.
The script checks the source and header before running a disposable
guest with the matching extended v3 module and stock v3 hook. Require
all 44 contracts, including the [layout test](../../../../../src/rmw_agnocast/test/layout_check.cpp).
Two more guests run the nine loan stress modes, peer loss, mapping
failure and three rounds of memory pressure. Each guest must report
`VM_PASS`. Compare the library hashes in each guest's `inputs.sha256`
with the actual benchmark inputs.

## Wait set and executor tests

Use a fresh copy of the qualified colcon workspace mounted at `/ws` in
the Lyrical container. Keep the network private, disable swap, allow
4 GiB and run one build at a time. Install the rclcpp test dependencies,
including test_msgs, mimick_vendor, google_benchmark_vendor,
ament_cmake_google_benchmark, osrf_testing_tools_cpp and
performance_test_fixture. For the recorded run we verified the ROS
archive InRelease signature and package digests and extracted the
additional .debs into a separate prefix mounted at `/testdeps`.
This avoids changing the application underlay.

Copy this directory to `/ws/stress` and `stress/targets` to `/ws/targets`.
With the same Clang 21 Release flags as the pilot, select the named
GoogleTest targets in this disposable copy only.

```bash
cd /ws
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CC=clang-21 CXX=clang++-21 CMAKE_BUILD_PARALLEL_LEVEL=2 MAKEFLAGS=-j2
export XML_CATALOG_FILES=/ws/build/schema/catalog.xml
deps=/testdeps/opt/ros/lyrical
export CMAKE_PREFIX_PATH="$deps:$CMAKE_PREFIX_PATH"
export AMENT_PREFIX_PATH="$deps:$AMENT_PREFIX_PATH"
export LD_LIBRARY_PATH="$deps/lib:$LD_LIBRARY_PATH"
flags=(-DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_POLICY_VERSION_MINIMUM=3.5)
echo "add_custom_target(wait_qualification DEPENDS $(cat targets))" >>src/rclcpp/CMakeLists.txt
colcon build --paths src/rclcpp --executor sequential --cmake-target wait_qualification --cmake-args "${flags[@]}" -DBUILD_TESTING=ON
colcon build --paths stress --executor sequential --cmake-args "${flags[@]}"
bash stress/run-executors
```

The launcher uses the build-tree library and runs the same binaries
on loopback Cyclone DDS and a local Zenoh router. Inspect the per-suite
logs, exit statuses and XML in `wait-results`. Count explicit skips
separately. The upstream warmup tests skip six executor combinations
and the legacy EventsExecutor destruction test skips unconditionally.

For the shutdown check, also mount the verified stock hook at
`/libagnocast_heaphook.so` and pass the idle extended v3 device
`/dev/agnocast`. Verify driver ID `EC5AE9753A89A370697274E` on the host.
Use the same workspace and run

```bash
bash stress/churn-test
```

This repeats the wait-set binary ten times per backend. Each executor
then adds and removes twenty live nodes per process. A timer on each
node must run before removal. Shutdown follows either a cancelled timer
or an active callback held at a gate. The active callback must be able
to return after shutdown. An outer timeout also bounds a missed wakeup.
Run eight processes per executor and shutdown mode per backend.
