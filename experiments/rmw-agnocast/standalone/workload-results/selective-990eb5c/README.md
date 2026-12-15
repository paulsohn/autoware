# Selective reader wakeups

Compare standalone be99292 (A) with candidate/selective-reader-wakeups
990eb5c (B). A successful ordinary reader admission wakes the blocking
wait sets that contain that reader. Waits on the same subscription can
overlap. Guards, RPCs, deadline handling and rejection events can affect
other entities and retain broad notification. Mixed descriptor waits
continue to receive eventfd notifications.

## Focused check

Build each revision using the graph-cache-b1dd70b colcon procedure with
Clang 21 Release, BUILD_TESTING enabled and one build job. The candidate
passed the IPC test and all 25 RMW scenarios. The lease test passed five
more times and poll_default passed 20 more times. The latter includes two
wait sets sharing a reader and a third released by a guard. Long topics,
idle reader shutdown, ten graph-cache iterations and 100 endpoint cycles
with four concurrent observers also passed.

Use the Lyrical overlay and heap hook from each build. Set
PATH_BENCH_EXPECT_RMW to the absolute path of the plugin to verify the
mapping. Run each mode in separate processes in A B B A order.

```bash
LD_PRELOAD="$AGNOCAST_HOOK" python3 wakeup.py raw
LD_PRELOAD="$AGNOCAST_HOOK" python3 wakeup.py executor
```

Twenty independent readers share one context. Prime every reader, send 500
messages to just one and then exercise all readers again. Sum scheduler
slices for the 19 idle threads during the middle interval. Raw wait sets
went from 11,092 and 11,217 slices to zero in both trials. With rclpy
executors, counts went from 30,657 and 31,229 to 19,370 and 19,778.
The focused test ran during a separate memory-limited Bazel build. Use
it as a wakeup check, not a latency benchmark.

## Product replay

Use the Bazel Phase 9.24.5 official LiDAR load test, native x86-64, domain
98, OMP_NUM_THREADS=1 and passive OpenMP waits. Preserve the baseline
Bazel plugin before the candidate build. Stage the existing Bazel module
with only the candidate package sources and test overlaid. Build with
a 5,500 MiB cgroup limit and no swap.

```bash
bazel --batch build --config=runtime --config=linux-x86_64 --jobs=1 --lockfile_mode=error --override_module=rmw_agnocast_standalone="$module" @rmw_agnocast_standalone//:rmw_agnocast
```

Use the same previously built load_test executable and runfiles with
only the plugin symlink changed between private runfile trees. Run the
standalone Python preload wrapper with the standard load_test arguments.
The local harness and logs are in autoware-buffer-clean under
build/early/generic/select-wait/bazel. Each launch has an 8 GiB limit,
no swap and a 4 GiB host reserve. Inspect /proc maps at readiness.
All 71 mapped processes per trial used the intended plugin. No standalone
compiler output or colcon library was used in the product.

```bash
python3 summarize.py a1 b1 a2 b2 a3 b3
```

The summary includes budget misses. The first post-reboot baseline took
44.3 s to reach readiness and missed NDT stamps. Exclude that cold launch
from the warm CPU comparison. Treat the remaining launches as exploratory
because of host variation, small sample count and fixed launch order.

| Mean CPU cores | A warm (2) | B warm (3) |
| --- | ---: | ---: |
| Product | 6.484 | 4.821 |
| AD API | 0.762 | 0.434 |
| Component state monitor | 0.379 | 0.186 |
| Root pointcloud container | 1.481 | 1.245 |

Every warm launch delivered all 618 raw stamps with 100% NDT coverage.
A3 and B2 missed the 300 ms pose p95 budget at 301.59 and 302.04 ms.
All other warm budgets passed. No replay hit its memory limit. The reduction
in unrelated schedules is reproducible. The product CPU difference includes
variation outside the affected containers and is not a portable prediction.
Repeat with balanced ordering before promotion. Include single-waiter latency
and contention with large wait sets because each admission now scans active
subscriptions. Check callback registration and shutdown during churn.

## Confirmation with the fixed Velodyne decoder

The [post-fix results](confirmed.json) qualify selective reader wakeups
on this laptop. Keep A10 as a warm-up. Compare A11 B11 B12 A12 B13 A13
A14 B14, with adjacent launches forming pairs. All eight measured launches
passed every load profile check. Each saw 618/618 input stamps, full NDT
coverage, 71 processes mapping the intended RMW plugin, four mappings of
the same decoder and no Cyclone RMW mapping at readiness. Neither the
length error nor a memory limit event recurred. Minimum measured host
MemAvailable was 13,446 MiB.

| Mean of four launch statistics | A | B |
| --- | ---: | ---: |
| Mean product cores | 5.112 | 4.000 |
| p95 product cores | 5.448 | 4.401 |
| AD API cores | 0.618 | 0.370 |
| Component state monitor cores | 0.309 | 0.163 |
| Root pointcloud container cores | 1.148 | 1.033 |
| Peak product PSS, GiB | 4.671 | 4.680 |
| Cloud p95 age, ms | 247.86 | 247.58 |
| Pose p95 age, ms | 261.84 | 261.72 |
| Trajectory p95 age, ms | 43.21 | 45.59 |

CPU fell in all four pairs, by 15–25% (21.8% overall). Planning p95 rose
from 50.69 to 60.88 ms in the first pair and fell by 0.16–0.34 ms in
the others. All runs produced 9.97 Hz trajectories and 33.36 Hz commands.
These are simulated-clock header ages. They do not measure causal latency
from a specific input to a command. Accept the modest wide-wait-set cost
observed in the [focused probe](regression/README.md) given the repeated
CPU savings, delivery and timings here. Keep monitoring planning tails on
other machines. Four pairs provide limited evidence about rare events.

Use the product procedure above with Autoware bazel afef929cb, which includes
the [decoder fix](regression/velodyne/README.md). After Cyclone wrapper tests,
rebuild the following targets with the standalone configuration before using
the existing load_test runfiles. The peer and the product must use consistent
RMW linkage. For each PID at readiness record matching lines from /proc/PID/maps
for librmw_agnocast.so, librmw_cyclonedds_cpp.so and libnebula_velodyne_decoders.so.
Check for a single decoder inode across runs. In confirmed.json, ages holds
p50, p95 and p99 in milliseconds followed by the unique stamp rate in Hz.

```bash
bazel --batch build --config=runtime --config=linux-x86_64 --jobs=1 --lockfile_mode=error @nebula_velodyne_decoders//:nebula_velodyne_decoders @nebula_velodyne//:nebula_velodyne @rmw_agnocast_standalone//:rmw_agnocast
bazel --batch build --config=runtime --config=linux-x86_64 --jobs=1 --lockfile_mode=error @rclpy//:rclpy_bindings @rosbag2_cpp//:rosbag2_cpp @nebula_velodyne//:velodyne_ros_wrapper_node
python3 summarize.py a10 a11 b11 b12 a12 b13 a13 a14 b14
```

| Bazel binary | SHA-256 |
| --- | --- |
| A | 2e6ecb53c04249f8e7bbec8bd39feac2c12d0f3210864861b3cd3692e45709cc |
| B | b05f87abe54afd59f497018bdde6d56032e701656fc22693495c4c434e4ce57b |
| Decoder | 2a2cea858a7ba8fa449723a5b63bc01d162e81c7982f6190acf50487287e55f8 |
