# Crop filter latency with Cyclone DDS on ROS 2 Lyrical

| End-to-end latency | Baseline | Cached input | Reduction |
| --- | ---: | ---: | ---: |
| Median | 1.544 ms | 1.305 ms | 15.5% |
| p95 | 2.012 ms | 1.617 ms | 19.7% |

All 720 frames passed the payload and order checks, with zero drops.
The median fell in every pair (by 0.086–0.405 ms). The p95 fell in five
pairs and rose by 0.280 ms in the third. This measures one synthetic
workload on one machine.

[Raw frame timings](frames.csv) and [per-group resource samples](resources.json).

## Method

The baseline is Autoware Universe `8438ad10e9`; `4c1c287c48` caches the
input size and const data pointer before iterating over points. The installed
Lyrical sensor_msgs 5.9.3 header declares the PointCloud2 data field as a
`rosidl::Buffer`. The host was an AMD Ryzen 9 8940HX running native x86_64,
with rmw_cyclonedds_cpp 4.1.5 and rclcpp 32.0.3.

Both component libraries used Clang 21 and the same colcon-generated Release
compile and link settings (`-O3 -DNDEBUG`, C++20). This run rebuilt the
upstream crop translation units and linked each with the same filter and
memory utility objects. The same single-threaded component executable loaded
each library. The publisher and sink were separate ordinary rclcpp processes.
All three used Cyclone DDS over loopback with multicast disabled. During
every group the runner checked the mapped RMW in all three processes and the
selected component library in the crop process.

The publisher sent 32,768 16-byte points at 10 Hz using sensor-data QoS.
Alternate points fell inside the crop box. The sink timed publisher stamp
to callback entry, then checked output dimensions, payload size and every
retained point's bytes and order. The publisher stamped after filling the
input. Steady-state latency therefore includes transport in both directions,
filter execution and callback scheduling.

## Repeat the comparison

1. Build the two revisions of the crop component in Release with the same
   toolchain and dependencies. Save each library under its original filename
   in a separate directory. Use the ordinary single-threaded ROS executable.
2. Copy `endpoint.cpp` and `run_case.py` from the [fixture](../../../) into a
   temporary directory. From there run `patch -p1 < /path/to/cyclone-fixture.diff`
   using the [fixture diff](cyclone-fixture.diff). Build the resulting standalone
   endpoint as a C++ executable linked to rclcpp and sensor_msgs.
3. Source the Lyrical overlay, set `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp`,
   `ROS_DOMAIN_ID=91`, and use a loopback Cyclone configuration with
   `AllowMulticast=false`, participant index `auto` and peer `127.0.0.1`.
   For each group run the following with absolute paths and a fresh CSV name.

   ```bash
   CROP_LIBRARY="$library_dir/$library_name" LD_LIBRARY_PATH="$library_dir:$LD_LIBRARY_PATH" \
     python3 run_case.py "$csv" --endpoint "$endpoint" --crop "$crop_executable" \
       --params "$package_share/config/crop_box_filter_node.param.yaml"
   ```

4. Run six pairs, baseline first in odd pairs and optimized first in even pairs.
   Require all 60 frames per group. For latency drop frames 0–9 in each group
   and pool 300 observations per revision. Use the ordinary median and the
   285th sorted observation for p95. Compare within-pair results as well.
