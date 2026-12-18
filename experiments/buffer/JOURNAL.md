# Native buffer experiment, clean restart

## 2026-11-19 — Reproduce the wrapper failures from a6e04807

The branch starts at a6e04807d453fae51c6ad710ef69b9f99a9cc621. The previous
experiment and samples are preserved at 0693fc37 on experiment/rosidl-buffer-colcon.
The new worktree started without build, install or log directories. The Lyrical
root is the previous exported ROS image userspace, with host GPU access.
Source its /opt/ros/lyrical installation and the new /ws/install overlay only.
The existing /work/install overlay is excluded.

Run the first build on the unmodified base from /ws, with ENABLE_AGNOCAST=0
and the Cyclone RMW. Limit Make and colcon to one worker. The guarded runner
uses a 1,200 MiB cgroup with zero swap, 3 GiB minimum available host memory at
start and a 2 GiB stop threshold. The laptop has a Ryzen 9 8940HX and RTX 5070.

```bash
colcon build --base-paths src/core/autoware_cmake src/core/autoware_utils/autoware_utils_rclcpp --packages-up-to autoware_utils_rclcpp --executor sequential --cmake-args -DBUILD_TESTING=OFF
source install/local_setup.bash
colcon build --base-paths src/core/autoware_core/common/autoware_agnocast_wrapper --executor sequential --cmake-args -DBUILD_TESTING=ON
```

1. Baseline configure failed at CMakeLists.txt:47 on the removed
   ament_target_dependencies command. Applied the wrapper CMakeLists.txt diff
   from AWF core PR 1540 at 8fda07c6a16c247a435651a768df8955083a361a.
   This uses upstream's explicit target linkage for both configurations and
   std_msgs test linkage. [AWF PR 1540](https://github.com/autowarefoundation/autoware_core/pull/1540)
2. Compilation then failed on message_filters/subscriber.h. The .hpp headers
   exist on both the Lyrical and Jazzy installations. After changing the
   includes, Lyrical rejected the two-argument Subscriber template. Use its
   default node type. A regression instantiating construction and
   resubscription then exposed the raw rmw QoS argument mismatch. For rclcpp
   32 onward use the wrapper's existing profile-preserving to_qos helper.
   Exercise both entry points and the actual subscription QoS. AWF main at
   e05daabe1524b57b24d330f39470c77b4d6b6995 still uses the older API.
   PR 1257 at 7e008dfec3a290bbe251fd04566a2de5f00e1bc9 also routes the
   constructor through subscribe, but changes the downstream API and still
   forwards a raw QoS profile. The header/template/QoS compatibility fix is
   local. [AWF PR 1257](https://github.com/autowarefoundation/autoware_core/pull/1257)
3. The complete disabled-wrapper colcon suite reported 169 checks with zero
   failures, errors or skips. Run experiments/buffer/test-wrapper.sh inside
   the guarded environment. It supplies the rclcpp version header and the
   packaged GoogleTest model to one cppcheck worker. The baseline generic
   pub/sub test executor setup required no patch for the disabled build.

## Fresh Lyrical backend probes

Built the CUDA backend, POSIX shared-memory backend and their two message
packages from the pins in a6e04807. Built buffer_pointcloud_probe from its
historical source fixture. No old install prefix or samples were imported.
In order, run run-case.sh with cuda/native, cuda/mixed, shmem/native and
shmem/mixed (the backend and mode are separate arguments). All six
subscriber processes checked 12 ordered frames and re-read the first after
the last. In each mixed run an ordinary CPU reader received the same stream.
The wrapper-disabled test and probes shared a Lyrical overlay built here.

## Core target pipeline, Lyrical

Built both variants against freshly generated Autoware interfaces, compiled
each upstream crop-box suite, and passed all ten algorithm cases and the TF
integration case on Cyclone for each variant. Run build-lyrical.sh after the
wrapper prerequisite. The fixture source came from the archived experiment.
Both builds used GCC -O2 with the documented single-worker limits. Each
configuration delivered 60/60 in each of three rounds, 1,440 frames total.
Pooled figures below use 150 timed frames per configuration in milliseconds.

| Input transport | Ordinary CPU output median / p95 | Same backend on both wrapper edges median / p95 |
| --- | ---: | ---: |
| Cyclone DDS, ordinary CPU | 1.248 / 1.524 | 1.282 / 1.469 |
| Zenoh, ordinary CPU | 1.068 / 1.348 | 1.015 / 1.238 |
| Zenoh, mapped shmem | 0.876 / 1.055 | 0.754 / 0.865 |
| Zenoh, CUDA | 1.140 / 1.357 | 1.114 / 1.484 |

Recompute with src/crop_pipeline_benchmark/summarize.py and the corresponding
results or two-edge-results directory. The two variants use different output
allocation/packing. Within each column, each transport uses the same filter
binary. Host kernel 7.0.0-43-generic, NVIDIA driver 595.99.02.

## Cyclone native shmem, iceoryx and resource profiles

Tested rmw_cyclonedds_cpp 4.1.5 and Cyclone DDS 11.0.1 against the freshly
built two-edge wrapper on the same domain, QoS, ordinary PointCloud2 and
fixture. Both receivers check the requested memory domain. Each failed
delivery row has no usable timing statistic.

| Cyclone configuration | Payload backend | Result |
| --- | --- | --- |
| Loopback | CPU | 60/60 and the retained first frame passed |
| Loopback | Native rosidl shmem | 0/60, malformed 56-byte RTPS packets |
| Loopback plus iceoryx PSMX and RouDi | CPU | 0/60, sink timeout |
| Loopback plus iceoryx PSMX and RouDi | Native rosidl shmem | 0/60, publisher reported CPU-backend requirement at serdata.cpp:714 |

[Machine-readable results and fresh diagnostics](../../src/crop_pipeline_benchmark/two-edge-results/cyclone-matrix.tsv).
The earlier sender trace established that the default Cyclone RMW recorded a
serialization exception and passed an empty DATA payload downstream. A fix to
propagate the error would improve diagnostics. A CPU-copy fallback would still
leave the native allocation-sharing requirement open. A working native
descriptor path must verify receiver storage and lifetime. The iceoryx
control timeout remains undiagnosed. The documented iceoryx shared-memory
exchange requires fixed-size types and reliable QoS; the target cloud contains
variable-size fields and the target QoS is best effort.
[Historical sender trace](https://github.com/paulsohn/autoware/blob/0693fc37/src/buffer_pointcloud_probe/JOURNAL.md#why-default-cyclone-emitted-malformed-packets)
and [Cyclone iceoryx limitations](https://cyclonedds.io/docs/cyclonedds/latest/shared_memory/limitations.html).

Four separate profiles exercised the two-edge paths again. The fresh CUDA
trace recorded 60 downloads of 512 KiB and 60 uploads of 256 KiB inside the
filter. The sink performed 61 readbacks including the held first frame.
Host memory fell below the 3 GiB build admission threshold before these
runtime-only checks. Their scopes used a smaller 512 MiB cap, a 2,816 MiB
start threshold and the same 2,048 MiB stop threshold. Minimum available
host memory was 2,848 MiB during the matrix and 3,105 MiB during profiling.

## Agnocast-disabled production consumer

Built the unmodified stop filter against the fresh Lyrical wrapper overlay.
Its 27 checks passed without skips. The first standalone smoke run verified
the two velocities but timed out at SIGINT. The surviving ros2 launch
process had SIGINT in SigIgn, inherited from the background resource guard.
Reset SIGINT/SIGQUIT for the guarded command and give the test launcher a
dedicated signal group. On timeout the fixture cleans up that group.
Reran experiments/buffer/test-stop.sh. All 27 checks passed again. Both
the stock standalone launch and the component loaded via ComponentManager
zeroed 0.05 m/s, preserved 0.2 m/s and exited cleanly on SIGINT.

## Existing Universe pipeline, Jazzy Agnocast versus Cyclone

Built ten dependencies in a fresh host Jazzy overlay with Clang 18 -O1, then
built the existing Universe crop and benchmark endpoints. The package cache
resolved agnocastlib and the wrapper from this checkout's build/universe-jazzy
install tree. The kernel device and heap hook were the installed 2.4.1
versions. The base's Agnocast sources built successfully on Jazzy. Run
experiments/buffer/build-jazzy.sh under run-limited.sh as in the README.
Both transports delivered all 60 frames each round (360 total). The same
binaries ran three rounds in alternating order.

| Universe configuration | Median ms | p95 ms | Maximum ms |
| --- | ---: | ---: | ---: |
| Cyclone DDS, ordinary rclcpp executor | 1.259 | 1.575 | 1.787 |
| Agnocast IPC, production CIE | 0.317 | 0.518 | 0.762 |

Agnocast measured about 75% lower median and 67% lower p95 on this graph.
It also reported that its publishers do not honor best-effort reliability
semantics. The transport and executor both change. A direct comparison with
Lyrical Core also changes the filter, schema and distribution. Minimum host
MemAvailable for the Jazzy build and runs was 3,404 MiB.

The complete timed rerun covers 1,800 verified frames across Core and
Universe. Probe, profiling, launch and expected-failure runs are additional.
Recovery reference experiment/rosidl-buffer-colcon remains at 0693fc37.

## Estimate the Core crop's share of two-edge mapped-memory latency

Launched the unmodified two-edge Zenoh shmem pipeline three times with an
extra subscriber to the existing processing_time_ms diagnostic. All 180
output frames passed. The timer begins inside the callback before filtering
and ends before output publication, after the polygon-subscriber check.
Each observer discovered the timer after startup and received 59 consecutive
samples (largest adjacent stamp interval 100.26 ms). Use the final 50 per run
for each distribution. Pooled median/p95 was 0.242/0.351 ms inside that
interval and 0.744/0.909 ms end to end. Time outside it includes both hops,
scheduling and work outside the timer; this run cannot apportion those costs.

To repeat in the guarded Lyrical environment, source build/two/install/local_setup.bash
and export RMW_IMPLEMENTATION=rmw_zenoh_cpp before starting Python. Create a
fresh output directory per group and run python3 experiments/buffer/observe-crop.py
with that directory as its argument. Selecting the RMW after importing rclpy
initially produced a successful pipeline and zero timer samples. The profiling
runs with the correct RMW used a 512 MiB cap and retained at least 4,642 MiB
of available host memory. [Pooled input samples](shmem-crop-timer.csv)

## Start the Lyrical Agnocast reference build

The latency decision requires both median and p95 to fall within 1.20 times
their corresponding matched Lyrical Agnocast measurements. Other metrics get
side-by-side comparisons. The existing Jazzy timings remain historical.

On the reference laptop, used the exported Lyrical userspace at
`/tmp/aw-twoedge-root` and the branch's Agnocast 2.4.1 source. To reproduce
the initial production-library build from the experiment worktree:

```bash
LYRICAL_ROOT=/tmp/aw-twoedge-root experiments/buffer/run-lyrical.sh bash -ec '
  export ENABLE_AGNOCAST=1
  w=build/agnocast-lyrical
  colcon --log-base "$w/log" build \
    --base-paths src/core/agnocast/src/{agnocast_cie_config_msgs,agnocast_cie_thread_configurator,agnocastlib} \
    --build-base "$w/obj" --install-base "$w/install" --executor sequential \
    --cmake-args -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release \
    "-DCMAKE_CXX_FLAGS_RELEASE=-O2 -DNDEBUG --param=ggc-min-expand=20 --param=ggc-min-heapsize=32768"'
```

The CIE configuration messages built in 15.4 seconds. CMake stopped at line
34 of the CIE thread configurator because Lyrical did not provide
`ament_target_dependencies`. Colcon therefore never compiled agnocastlib.
The guard measured a minimum of 9,458 MiB of available host memory. This
failure precedes kernel access and timing. Next, check upstream for the
target-linking migration, rebuild serially, then validate the library, heap
hook and Universe pipeline together before collecting latency samples.

### Validate the CIE prerequisite on Lyrical

AWF Agnocast main still called ament_target_dependencies for the configurator
library and both consumers on inspection. An AWF Agnocast issue/PR search for
“Lyrical” returned no match. Following the exported-target pattern of AWF
autoware_core PR 1540, link rclcpp::rclcpp and the generated message targets
publicly on the configurator. Both executables inherit those dependencies.
This is a local Agnocast patch. The existing kernel module is unchanged.

Repeat the preceding guarded build with BUILD_TESTING=ON and only the two
CIE package paths. Source build/agnocast-lyrical/install/local_setup.bash.
In the offline namespace, set XML_CATALOG_FILES to a libxml catalog mapping
http://download.ros.org/schema/package_format3.xsd to a local copy of
package_format3.xsd with package_common.xsd alongside it, both from
ros-infrastructure/rep's xsd directory. With the same build and install bases
run colcon test for those two packages with --executor sequential
--return-code-on-test-failure, then colcon test-result --test-result-base
build/agnocast-lyrical/obj. Both packages passed (three message-package
checks and five configurator test executables). Colcon reported 147 tests,
zero errors, failures or skips. Minimum host MemAvailable during the build
was 7,877 MiB. No Agnocast transport timing is implied by these tests.

### Build and test Agnocast 2.4.1 with Lyrical colcon

The production source and unit-test changes come from bazel commits c9051afc
and cd9f0479. They adapt rclcpp node interfaces, CIE executor overrides,
message_filters and tf2. AWF callback_isolated_executor issue 64 discusses
the executor override transition. It does not supply these Agnocast patches.
For colcon, link the exported package targets for the library, containers
and upstream tests and export the corresponding dependencies to consumers.
For upstream context see [AWF CIE issue 64](https://github.com/autowarefoundation/callback_isolated_executor/issues/64)
and [AWF Core PR 1540](https://github.com/autowarefoundation/autoware_core/pull/1540).

Use the preceding exported-root setup with the 2.4.1 host kernel module and
device, the offline XML catalog for the message package and a native Rust
toolchain on PATH. The heap hook uses the same Cargo.lock as the bazel branch.
Run experiments/buffer/build-agnocast-lyrical.sh through the guarded Lyrical
runner. In this offline root we staged rustc/cargo 1.99 and used cargo vendor
--locked before building. Neither the Jazzy ROS overlay nor a prebuilt Jazzy
heap hook was used. ldd resolved the heap hook to the colcon-built libagnocast
and the Lyrical rclcpp and tf2 libraries.

The library and three containers built in 8m13s. All 26 heap-hook Rust tests
passed. With the Cyclone RMW and upstream CMake preload settings, all 20
agnocastlib test executables passed in 1m43s. Their gtest XML contains 672
cases, 667 passed and five upstream skips for adding timers after a CIE
starts (AWF Agnocast issue 1263). Minimum available host memory was
7,577 MiB during compilation and 8,701 MiB during library tests. The discovery
agent was absent in this local-library configuration. This run validates the
kernel-backed library suites, not automatic discovery or remote bridging.

### Validate the enabled Autoware wrapper in both runtime modes

Build src/core/autoware_core/common/autoware_agnocast_wrapper against the
sourced Agnocast overlay, using the same colcon build/install bases and
BUILD_TESTING=ON, with ENABLE_AGNOCAST=1. Use the cppcheck configuration from
experiments/buffer/test-wrapper.sh. With that same binary use ENABLE_AGNOCAST=0
for the complete colcon wrapper suite. Then set ENABLE_AGNOCAST=1 and preload
the absolute path to install/agnocastlib/lib/libagnocast_heaphook.so into
obj/autoware_agnocast_wrapper/test_autoware_agnocast_wrapper.

Four generic pub/sub tests initially failed only in enabled mode. Two spun a
plain rclcpp executor which never dispatched their Agnocast callbacks, and two
requested an rclcpp node from an Agnocast-owned wrapper. The test-only patch
from bazel commit 1d0cd537 selects the corresponding executor and initializes
the required contexts. After rebuilding, the complete colcon wrapper suite
passed in fallback mode and all 37 C++ cases passed with the real heap hook in
enabled mode. Minimum available host memory for the rerun was 7,942 MiB.

### Port the Universe crop pipeline dependencies to Lyrical

The enabled node-registration macro from AWF autoware_core PR 1540 applies
directly. The old macro called the removed ament_target_dependencies in the
generated executable path. The enabled Universe crop and endpoint executables
both configured and linked against the patched installed macro.

For managed_transform_buffer 0.3.0, link the enabled wrapper and add its
exported include directories, following the consumer pattern from that same
AWF PR. The managed_transform_buffer tracker search did not identify a
Lyrical patch. In the Lyrical root with ros-lyrical-pcl-ros and
ros-lyrical-pcl-conversions installed, source the Agnocast overlay, export
ENABLE_AGNOCAST=1, and build the managed_transform_buffer package with
BUILD_TESTING=ON using Clang 21, -O1 -DNDEBUG and the GCC 15 C++ standard
library. The complete colcon suite passed with ENABLE_AGNOCAST=0 at runtime
(6.68 seconds). The original fixture publishes its TF data through rclcpp.
The serial GCC build approached the 1,200 MiB scope cap while compiling PCL
headers. Switching the PCL consumers to Clang kept the original cap.

In the original Universe filter, Lyrical removes the .h message_filters
forwarders, the second Subscriber template parameter and the raw RMW QoS
overload for plain ROS subscribers. Both explicit FilterBase instantiations
must compile. Retain the wrapper's RMW QoS input and the pre-Lyrical subscriber
signature. PCL 1.15 also removes pcl/io/io.h; PCL's previous forwarding
header explicitly names pcl/common/io.h as its replacement. AWF Universe main
still had the old filter includes when checked. The selected crop component
built and all three Cyclone runs verified its output. This validation is
scoped to the selected crop pipeline; other Universe filters were not built.

### Lyrical Universe reference: Cyclone passes, native Agnocast fails

Use a separate exported Lyrical root with ros-lyrical-pcl-ros,
ros-lyrical-pcl-conversions and clang-21 installed and the same host device.
Create the writable-workspace mount destination /ws and CUDA bind destinations
in that root as for the original exported Lyrical environment. Build the
enabled wrapper against the runtime overlay first. For the point_cloud_msg_wrapper
header dependency, extract the ROS Lyrical release 1.0.7-6 to
build/agnocast-lyrical/point_cloud_msg_wrapper (strip one archive component).
The release archive matched the [RCR source checksum](https://bazel.ros.org/modules/point_cloud_msg_wrapper/1.0.7-6.rcr.2/source.json).
No RCR source patch was applied to it.

With LYRICAL_ROOT set to the new root, run experiments/buffer/run-lyrical.sh
bash experiments/buffer/build-universe-lyrical.sh, then run the guarded
bench-universe-lyrical.sh with BUFFER_RUNTIME_ONLY=1 and a fresh output
directory. The benchmark selects the local Agnocast library prefix for the
source-built hook and keeps the ROS prefix fallback for Jazzy. Source, filter,
and sink are separate processes running the same executables across both
modes. The existing harness disables bridging and discovery in both modes.

The Cyclone control verified all 60 frames in each of three runs. Discarding
the first ten per group, pooled median/p95 were 1.514/1.745 ms. Each resource
CSV reports child user/system CPU seconds over startup, workload and teardown,
and the largest individual child's peak RSS in KiB. RSS is not summed across
processes. The benchmark stopped at the first native Agnocast failure. The
two outstanding Cyclone groups were collected independently with run_case.py.

The Agnocast crop process exited on signal 11 in FilterBase::is_valid, called
by faster_input_indices_callback on the Agnocast executor. No complete
Agnocast run exists. The installed sensor_msgs/PointCloud2 C++ struct uses
rosidl::Buffer for data even with ordinary CPU storage. Input validation calls
cloud->data.size(); the installed rosidl_buffer/buffer.hpp implements size()
through a virtual call on impl_. Sharing the heap allocation does not provide
the receiving process with the publisher's C++ virtual dispatch addresses.
This is the likely cause from the stack and source inspection. The successful
upstream library tests and wrapper tests do not cover this cross-process
PointCloud2 representation. The kernel module required no change.

A replacement must arrange receiver-local buffer state or use a separately
identified transport representation. Keep any copy/translation costs in the
measurement. A vector-backed compatibility message would answer a different
benchmark question. Changing the ROS buffer implementation remains a separate
planned experiment. The matched native Agnocast baseline and the migration
performance decision are open.

### Fix CPU PointCloud2 reads on the Lyrical Universe Agnocast pipeline

The Lyrical 5.2.1 rosidl_buffer header implements Buffer::size() through a
virtual backend call. Its public conversion to const std::vector<uint8_t> &
uses the cached CPU implementation's nonvirtual get_storage(). A reference
to that vector lets the consumer read the shared payload while its incoming
Agnocast message is alive. Use the view for native Agnocast size validation,
CPU cropping and sink verification. The ordinary validation path retains its
backend-aware size query. Keep independent height/stride/length checks and
the point-by-point sink verifier. No schema change, ROS patch, payload copy
for the view or kernel change is required. The crop still copies selected
points into its output as before.

This fix covers the measured native CPU allocation and CPU-only consumers.
General virtual backend operations, foreign GPU backends and mixed/bridged
readers require their own handling. AWF tracks the broader buffer integration
in [Agnocast issue 1187](https://github.com/autowarefoundation/agnocast/issues/1187).

With LYRICAL_ROOT pointing at the PCL-enabled Lyrical root from the preceding
entry, repeat from the worktree root:

```sh
experiments/buffer/run-lyrical.sh bash experiments/buffer/build-universe-lyrical.sh
BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh bash \
  experiments/buffer/bench-universe-lyrical.sh build/agnocast-lyrical/cpu-view-results
```

Use a fresh results directory for each repetition. The harness now records
a successful CSV only after verifying all frames and checking child exit
statuses at teardown. Three fresh process groups per transport verified all
360 frames. For 150 post-warmup samples per transport, native Agnocast
median/p95 were 0.375/0.632 ms and Cyclone 1.232/1.565 ms. No buffer-backend
candidate ran in this gate. Minimum host MemAvailable was 6,245 MiB during
the serial build and 6,873 MiB during the runs. The earlier failed run and
its Cyclone samples remain independently documented.

### Add the ordinary Zenoh CPU control to the Lyrical Universe reference

With the same installed binaries and CPU-backed PointCloud2, select
rmw_zenoh_cpp with ENABLE_AGNOCAST=0. Start a fresh rmw_zenohd for each
group. Child CPU time includes the router, and the RSS statistic is the
largest peak among the router, source, filter and sink. No explicit rosidl
shared-memory buffer backend was selected.

For this addition, source build/agnocast-lyrical/install/local_setup.bash in
the guarded Lyrical runtime and invoke src/universe_crop_benchmark/run_case.py
zenoh with a fresh latency CSV and --resources CSV three times. All 180 frames
passed content and order checks. Across 150 post-warmup samples, median/p95
were 0.981/1.218 ms. Minimum host MemAvailable was 6,566 MiB. The table
retains the existing Agnocast and Cyclone measurements from the same build.
For future full comparisons, bench-universe-lyrical.sh includes all three
modes and rotates their order across rounds.

### Compare explicit host shared memory and CUDA on both Universe crop hops

On the same Ryzen 9 8940HX / RTX 5070 laptop, the Lyrical colcon fixture
applies buffer-transport.patch to build-directory copies of the Universe
filter. All five cases use the same enabled wrapper binary, original crop
algorithm, 512 KiB PointXYZIRC input at 10 Hz and 256 KiB retained output.
The two explicit cases construct the rclcpp subscriptions with
acceptable_buffer_backends set on both the filter and the verifier. The
Agnocast wrapper's ordinary subscription options do not expose that field.
Native Agnocast retains its production CIE; the RMW paths use the ROS
single-threaded executor. The fixture separately selects the source buffer,
checks the received backend at each hop, and verifies every output point and
frame in order. Incoming native Agnocast CPU bytes use the existing const
vector view.

The shared-memory case holds a read handle while the CPU filter reads the
mapped input. It verifies an IPC descriptor with a foreign publisher PID at
both subscribers. The filter packs retained points in CPU storage and copies
the exact output size into the outgoing shared-memory allocation. For CUDA,
the CPU filter downloads the input and uploads the packed output, synchronizing
the selected CUDA stream. The timed interval starts after source preparation
and ends at sink callback entry. Filter staging is included; source upload
and sink verification/readback are outside that interval. Child CPU and RSS
cover the complete run, including the Zenoh router.

To repeat, use the exported PCL-enabled Lyrical userspace from the preceding
Universe experiments, with the local shmem_buffer, cuda_buffer and corresponding
RMW backend plugins built in the sourced colcon overlay. From the worktree:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash experiments/buffer/build-universe-lyrical.sh
BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh bash \
  experiments/buffer/bench-universe-lyrical.sh build/agnocast-lyrical/universe-buffer-matrix
```

Supply a fresh output directory for another run. The runtime script rotates
five cases over three rounds and launches one pipeline at a time. For each
case pool the final 50 of 60 frames per round. Report the median and
nearest-rank p95, plus median run-level child user+system CPU seconds and
median largest-child peak RSS. RSS excludes GPU VRAM.

All 15 process groups passed the payload and shutdown checks (900/900 verified
frames). Using the Agnocast baseline from this interleaved run, the 1.20×
limits were 0.424 ms median and 0.752 ms p95. Zenoh shared memory reached
0.751/0.930 ms and CUDA 1.594/5.807 ms. Shared memory improved on the Zenoh
CPU control, but both explicit backends exceeded both limits. CUDA's three
round medians varied from 1.444 to 4.655 ms. No clock/power or per-operation
trace was collected in this timing run to explain that variation. The known
Cyclone native-shmem incompatibility remains in the comparison notes with
its earlier diagnostics. Cyclone CUDA and Agnocast with explicit Buffer
backends have no measured Universe rows. Minimum host MemAvailable was
6,762 MiB during compilation and 7,312 MiB during the 512 MiB runtime scope.
[All samples](../../src/universe_crop_benchmark/results-lyrical-buffer-matrix/)
and [matrix with CPU, RSS and Agnocast ratios](README.md#lyrical-reference-status).

### Isolate the crop executor in the Lyrical Universe Buffer matrix

The preceding matrix used AgnocastOnlyCallbackIsolatedExecutor for the
native crop and SingleThreadedExecutor for every ROS crop. To test callback
isolation on the ordinary ROS path, register the same crop component a second
time with rclcpp_components_register_node, selecting the mixed-capable
agnocast::CallbackIsolatedAgnocastExecutor from the pinned Agnocast library.
Its child executor for an ordinary ROS callback group uses rclcpp.
This second launcher uses the rclcpp component main. All ROS cases run with
ENABLE_AGNOCAST=0 and the runner only preloads the heap hook for the native
Agnocast reference. This tests the linked Agnocast CIE implementation in the
existing enabled build. A standalone-CIE build and a kernel-module-free host
are independent deployment checks.

Use the same exported PCL-enabled Lyrical userspace, GPU and colcon overlays
as the preceding experiment. Use a fresh output directory:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash experiments/buffer/build-universe-lyrical.sh
BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh bash \
  experiments/buffer/bench-universe-lyrical.sh build/agnocast-lyrical/universe-cie --compare-cie
```

Each ROS pair runs adjacently with the same endpoint binaries and crop library.
The script varies the order across the matrix. Three rounds include a fresh
native reference in each. Every run requires 60 validated frames and successful
teardown. Pool the last 50 per round for latency. CPU seconds include all child
processes and teardown. RSS is the largest individual child's peak. The runner
applies the default scheduling policy and launches no thread configurator or
competing callback workload. Native Agnocast retains its existing best-effort
QoS warning. Cyclone native shmem retains the earlier expected-failure result.

All 27 runs passed, covering 1,620 verified frames. Build and runtime minimum
host MemAvailable were 5,688 and 6,519 MiB respectively. The 1.20× native
ceilings were about 0.425/0.688 ms. POSIX shmem with CIE reached 0.774/1.003 ms
median/p95. The single-threaded pair reached 0.739/1.040 ms. CUDA plus CIE
round medians varied from 1.141 to 4.402 ms. The run supplies no attribution
for that variation. [All nine rows and samples](README.md#crop-executor-comparison-on-lyrical).

For the next buffer experiment, instrument crop output packing, promotion to
shared storage, descriptor export/import and callback entry separately. Try
writing surviving points directly into a shared allocation and committing the
actual length. The current ShmemBufferImpl resize copies on a size change.
Check empty, partial and full crops, descriptor length on both hops and
outstanding reader lifetime before timing. Keep the executor fixed while
testing that change. The executor result alone gives no estimate of the
latency recoverable by removing the copy.

### Agnocast-backed Buffer ownership on Lyrical

The original failing fixture is preserved at commit `c1680efb`.

Test the smallest adaptation of the existing Agnocast APIs before measuring
the Universe pipeline. The new colcon package registers a real
rosidl::BufferBackend plugin in a separate, opt-in overlay. A single writer
fills a 65,536-byte vector directly inside an Agnocast publisher loan, publishes
it on a private native topic, and takes a local reference for its PointCloud2
data field. Zenoh transports the ordinary ROS message with a UInt64 native
entry ID for each compatible reader. Each importing process wraps its native
ipc_shared_ptr in a local BufferImpl. The plugin checks the entry ID before
exposing the read-only view. CPU conversion copies bytes using to_cpu().
The private topic is unique to each invocation. The fixture assumes one writer
and one native reader per process. Normal applications would need endpoint
discovery and allocation integrated into the backend. Native participants
use the existing matched kmod and heaphook with bridging disabled.

Use the PCL-enabled exported Lyrical userspace and the Agnocast install from
the Universe comparison. Source the probe prefix only inside this experiment.
From the colcon worktree:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash src/agnocast_buffer_probe/build.sh
for run in 1 2 3; do
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh bash -ec '
    source build/agnocast-lyrical/install/local_setup.bash
    source build/agnocast-lyrical/probe-install/local_setup.bash
    python3 src/agnocast_buffer_probe/run.py'
done
```

All three repetitions reproduced the following outcomes:

- Both native-backed ROS readers waited for the publisher to destroy its ROS
  message before spinning. The second waited until the first held its loan.
  Both verified every byte again after a new native publication displaced
  the original history entry.
- A CPU-only ROS subscription verified the serialized fallback with no heap
  hook preloaded in that process. The Agnocast library was linked in the
  common probe executable.
- A depth-one ROS reader waited for two middleware arrivals before taking.
  It verified the replacement sample after the earlier descriptor was dropped.
- A depth-four ROS reader delayed taking the first descriptor until the second
  native publication. Its depth-one native reader could no longer take the
  matching generation. Zenoh reported a deserialization exception, and the
  probe verified that the stale descriptor never reached the ROS callback.
  An acquired reference to the original bytes was still live in another
  reader. The failure is in obtaining that specific reference.
- One holder released normally and the harness killed the other with SIGKILL.
  The publisher observed the original native payload destructor during
  subsequent native publishing. This checks reclamation of that allocation.
  It does not establish reclamation for exports in a future reservation protocol.

The harness succeeds when it observes the expected rejection. The migration
gate for valid queued ROS samples remains **failed**. A larger native history
moves the overrun point. Public TakeSubscription::take() advances a subscriber
watermark and supplies the entry ID after selecting a sample. The Lyrical
BufferBackend interface has export and import hooks and no per-sample
queue-discard notification. For the next experiment, reserve a specific
allocation for the destination before exposing its descriptor, acquire by
identifier at import, and release abandoned reservations on drop, disconnect,
or process death. Evaluate a bounded userspace protocol and identify any
required RMW queue-lifecycle support before changing the installed kernel
module. Repeat the delayed and dropped cases before collecting target latency.
Separate that work from direct-write POSIX and the Bazel integration.

The build ran sequentially with a 1,200 MiB cap, and runtime groups used the
512 MiB guard. Minimum host MemAvailable was 7,082 MiB at build and 6,901 MiB
across the three runs. [Recorded output](../../src/agnocast_buffer_probe/ownership-results.txt)

### Reserve the destination loan before descriptor publication

Test whether Lyrical's existing endpoint-aware Buffer hooks can close the
gap between Agnocast publication and ROS subscription take. The starting
case at c1680efb acquired the native loan during deserialization. Its delayed
depth-four ROS reader lost sample A when the depth-one native history moved
to B, even though A remained alive in another process.

In the revised plugin the destination advertises its process in backend
discovery metadata. For each compatible destination the publisher uses the
endpoint GID to find a private Unix socket. During descriptor creation it
sends the native entry ID and waits for confirmation. A receiver thread takes
the native loan, verifies the ID, and stores the loan before acknowledging.
On import the plugin transfers the matching reservation to the process-local
Buffer object. Only the ID and acknowledgement travel over the socket. An
unavailable peer, mismatched entry or exhausted budget can decline the
descriptor so the serializer sends CPU bytes. The test runs with
AGNOCAST_BRIDGE_MODE=OFF, stock Lyrical ROS libraries and the existing
Agnocast kernel module. The writer and native readers use the heap hook.

Repeat using the exported Lyrical root, native Agnocast install, and existing
POSIX Buffer overlay from the Universe experiment. From the experiment tree:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash src/agnocast_buffer_probe/build.sh
for run in 1 2 3; do
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh bash -ec '
    source build/agnocast-lyrical/install/local_setup.bash
    source build/agnocast-lyrical/probe-install/local_setup.bash
    python3 src/agnocast_buffer_probe/run.py'
done
```

All three runs verified:

- The delayed ROS reader consumed A and B in order as Agnocast-backed Buffers
  after the native history advanced. The depth-one ROS reader verified B after
  two arrivals. The fast reader held A across replacement.
- CPU readers verified all 65,536 bytes, including a receiver advertising
  Agnocast support with no running reservation service. The POSIX-only
  subscriber received CPU bytes, promoted them to POSIX storage, and published
  a POSIX-backed reply. The Agnocast-only ROS subscription received that reply
  as CPU bytes. These cross-backend transfers include copying.
- A receiver acquired A and was killed with B still pending. Subsequent native
  publishes triggered destruction of both original allocations after the other
  readers finished. The bounded receiver accepted 16 queued native loans, read
  the seventeenth payload via CPU fallback, then accepted native storage on the
  following publication after draining. The pending limit is 16 entries and
  4 MiB per receiver. Each run exercised the entry limit.
- Minimum host MemAvailable was 7,020 MiB during the sequential build and
  6,416 MiB over the three 512 MiB runtime scopes.
  [Captured observations](../../src/agnocast_buffer_probe/reservation-results.txt)

The probe assumes one ordered writer and one subscription per destination
process. Taking a newer native descriptor retires older unconsumed reservations
for that stream. ROS exposes no per-descriptor queue-discard notification in
this backend API. A final dropped frame or lost acknowledgement can therefore
hold a bounded reservation until later native progress or teardown. If all
reserved descriptors are dropped at saturation, subsequent CPU fallback can
persist until teardown. The private socket directory and run-specific metadata
are fixture setup. A general implementation needs per-endpoint stream identity,
restart handling, and recovery from that saturation case. The synchronous
per-peer socket exchange also needs a cost measurement on the Universe path
before considering the 1.20× native target. No latency figures were collected.

### Whole-message RMW loan experiment

The first whole-message experiment is in [experiments/rmw-agnocast](../rmw-agnocast/README.md).
It pins the matching Lyrical rclcpp subtree, records the stock lifetime failure,
and tests retained dynamic trajectories with the heap hook and native kernel
module. Its ROS transport entry points differ from the Buffer descriptor path.

### Loadable same-host RMW

Built the two colcon packages and selected rmw_agnocast from two standard
rclcpp processes in the exported Lyrical userspace on the laptop. The native
executor signalled a guard in the ROS wait set. Each writer waited 100 ms
after reader readiness before sending, and the reader checked callback arrival
within two seconds with a three-second spin timeout. Three repetitions passed
in each of two modes (loan and copy), four trajectories per pair. Loans
preserved the object, vector and string addresses for the three borrowed
publications. Both modes validated retained A, callback exception C and
ordinary copy publication D. The build used one job and minimum sampled host
MemAvailable was 5,582 MiB over this build and the three runs. These are
functional results for one type and one reader. Cross-host reachability,
bridge policy and pipeline performance are open.
[Setup, reproduction commands and migration gates](../rmw-agnocast/README.md#loadable-local-transport-and-migration-plan)

### Two native readers under queue pressure

The loadable RMW passed three bridge-disabled pressure runs and a fourth
under syscall tracing. A fast reader received sequences 1–11 plus a
delegated Cyclone control message. A paused reader kept 1 through ROS
context shutdown, observed the KeepLast(2) tail 8 and 9, and returned its
kernel reference once on another thread before the subscriber was removed.
A fresh process with the same node name received 11. The original single-reader
loan and copy checks passed again. The final build and validation used one
build job, a 1,200 MiB build cap and a 512 MiB runtime cap. Minimum sampled
host MemAvailable was 5,439 MiB in that series. Only the fixture changed.
[Reproduction, kernel evidence and limits](../rmw-agnocast/README.md#two-reader-pressure-and-restart)

### Generalize the native object loan

The middleware now uses Agnocast TypeErasedPublisher and Subscription<void>
with installed rosidl_typesupport_introspection_cpp. Message packages supply
their normal generated C++ type support. The shared library has no Autoware
message dependency. The introspection size, init and fini callbacks provide
object lifetime. Its missing whole-object assignment is handled by Cyclone
serialization/deserialization on ordinary copy calls only. Buffer members
are detected recursively before sharing any object with foreign virtual state.

In the same exported root as the pressure experiment, run build-loadable.sh
via run-lyrical.sh, then run run-loadable.sh with point, path, trajectory and
pressure in separate guarded runtime invocations. Each type passed four
publications in each reader mode. The Path check included five PoseStamped
elements with heap-backed frame IDs, retained ownership, cross-process
addresses and ordinary publish/take. The earlier pressure case also passed.
Minimum sampled host MemAvailable over build and runs was 4,805 MiB.

### Check recorder delivery, QoS, metadata and abrupt reader exit

Run run-loadable.sh contract after the guarded loadable build. The writer
offers best effort. One process holds a typed Point loan, deserializes another
subscription's recorder-style sample and requests a third, reliable
subscription. Implemented both serialized take entry points on the native
queue; a delegated Cyclone reader has no native payload. The writer's graph
count reached two. The reliable reader received an incompatibility warning
and nevertheless got a native callback. The typed callback's source and
receive timestamps were zero and its GID implementation identifier was null.
Treat both as open RMW contract failures. Do not infer reliability matching
from DDS discovery.

The reader sent SIGKILL to itself with the first sample retained. Only after
the shell verified its exit status and checkpoint did the surviving publisher
send 512 more loans. It reused the original object address. This establishes
recovery of that allocation on this run; it is not a heap-wide leak test.
Guarded build/run minimum MemAvailable was 4,830 MiB. The bridge was disabled.

### Measure Buffer-containing PointCloud2 on the Universe target

Enabled an explicit serialized representation for Buffer types only and
selected /input and /output on the ordinary ROS crop. The serialized byte
allocation has a private native topic per ROS topic and type. This costs
copies but preserves process-local virtual backend dispatch. Minimum host
MemAvailable over the three-round matrix was 5,141 MiB. Verified 1,080/1,080
frames. The rmw_agnocast median/p95 measured a factor
of 2.61/2.04 relative to native itself, missing both 1.20× gates. Retain the
native reference and defer the Bazel migration milestone.
[Method, complete comparison and reproduction](../rmw-agnocast/README.md#type-support-and-the-universe-decision)

### Launch the upstream bridge explicitly on the laptop

Ran the guarded loadable build and run-loadable.sh bridge. An ordinary
Cyclone peer and a native RMW peer matched through the graph in each
direction. Both bridge-off controls delivered zero Path callbacks. Launching
the upstream generic bridge with BridgeLoader delivered exactly one verified
Path in each direction. Only the native peer and bridge preloaded the
Agnocast hook. The bridge runtime minimum sampled host MemAvailable was
5,637 MiB. The second host and second container were explicitly deferred.
[Fixture scope and verification](../rmw-agnocast/README.md#explicit-bridge-boundary-on-the-laptop)

### Distinguish Cyclone codec cost from DDS payload transport

Control for RMW selection and heap-hook effects by loading the same library
and clearing only the topic allowlist. All six timed runs delivered 60/60.
Two separate instrumented payload runs and a codec-only run verified the
transport path and measured the four codec calls per frame. The Path bridge
fixture separately reported the Cyclone graph GID and the native callback's
missing sample metadata. Point, Path, Trajectory, two-reader pressure, crash
recovery and all four bridge cases passed the final functional rerun, with
the recorded QoS and metadata limitations. Builds used one job.
[Commands, numbers and interpretation](../rmw-agnocast/README.md#which-part-of-the-latency-comes-from-cyclone)

### Restore the laptop environment on native Docker Engine

The old exported Universe root was in /tmp and had disappeared. The persistent
colcon overlays and cached Clang packages were still in the worktree. On
2026-11-20 the source Desktop containers were stopped. Commit each of
awf-buffer-lyrical-zenoh, awf-cyclone-baseline and awf-buffer-wrapper-disabled
to its own local/autoware-migration tag, save the linux/amd64 image to a file,
load into Engine and compare image inspect .Id across the two contexts.
All three IDs matched. The existing session used sg docker for Engine access.
The wrapper snapshot already contained the Lyrical PCL, Cyclone and Zenoh
packages. Recreate its /sources bind read-only from the original worktree.

Export the recreated wrapper container with docker export and extract into a
user-owned persistent directory. Extract build/agnocast-lyrical/clang-debs/*.deb
there with dpkg-deb -x. Create the /ws and /usr/local/cuda-13.0 mountpoints
inside that root, the relative /usr/local/cuda symlink to cuda-13.0, and empty
destinations for the host driver files bound by run-lyrical.sh. The read-only
root requires these mount destinations before running the namespace helper.

Set LYRICAL_ROOT to the resulting directory and run:

```bash
BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh bash -ec \
  'test -c /dev/agnocast; clang++-21 --version; ros2 pkg prefix pcl_ros; ros2 pkg prefix rmw_cyclonedds_cpp; ros2 pkg prefix rmw_zenoh_cpp'
BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout 60s \
  bash experiments/rmw-agnocast/run-loadable.sh point
```

Clang reported 21.1.8. All three package lookups resolved in /opt/ros/lyrical.
The existing Point loan and copy probes each verified four samples. Record
the verified LYRICAL_ROOT in build/agnocast-lyrical/universe-root. This
migration check produced no new performance measurements.

### Compare native and RMW Path loans with the same payload

Added a two-process nav_msgs/Path benchmark to the colcon loan probe package.
The source loan, nested pose vector and heap string addresses matched across
processes for all 960 frames over two series. Each reader also revalidated its
retained previous sample. Four alternating-order rounds per series ran
sequentially on the restored laptop using its memory guard. In the series
with child resource accounting, native median/p95 were 41.86/56.25 µs and
RMW median/p95 were 79.04/116.61 µs. Both 1.20× limits were exceeded even
with the Buffer and codec costs removed. Minimum sampled host MemAvailable
over the build and both series was 15,348 MiB. Next isolate receiver wakeup
and dispatch before attributing the excess to rmw_wait.
[Exact setup, commands, both series and limitations](../rmw-agnocast/README.md#matched-path-object-loans)

### Attribute the Path receiver handoff

Instrumented only the selected reader and reused the matched 10 Hz Path
fixture on the restored laptop. All 1,080 payloads passed and all 360 traced
entries matched the verified loan addresses. In 300 post-warmup traced
samples, guard-trigger start to delegated wait return measured
26.59 µs median, ready to loan take
entry 10.68 µs and the take body
0.63 µs. The untraced control still
missed both 1.20× targets. No transport semantics were intentionally changed.
[Controls, exact commands, stage boundaries and raw data](../rmw-agnocast/README.md#receiver-handoff-timing)
The tracing-off mixed native/Cyclone pressure and restart case and both Path
loan/copy regression cases passed after instrumentation. Minimum sampled host
MemAvailable was 14,614 MiB over the serial build, matrix and regressions.

### Poll Agnocast readiness on the ROS executor

On the laptop's exported Lyrical root, built the loadable RMW and standard
rclcpp probes serially with colcon. Added an opt-in wait mode that consumes
the Agnocast notification fd on the ROS executor and delegates ordinary DDS
waits to a per-wait-set helper. The helper must release the caller's wait
arrays before the executor can return. No kernel or Agnocast subtree patch
was needed for this step. Strengthened the mixed pressure test with a delayed
DDS publication and a deadline shorter than the executor spin timeout.

Both modes passed mixed wake, pressure and restart. Direct mode passed
loan/copy, retained ownership, killed-reader recovery and both manual bridge
directions. The Universe CDR path verified 60/60 frames. The final matched
Path series verified 1,080/1,080 frames. Direct median/p95 were 82.38/119.38 µs,
existing RMW 80.42/113.86 µs and native Agnocast 40.74/62.01 µs. Both series
missed the native-relative 1.20× latency gate. The final build and run groups
kept at least 14,917 MiB host memory available. Keep the current default and
measure the remaining helper rendezvous before advancing migration.
[Reproduction commands, resource accounting, limitations and raw samples](../rmw-agnocast/README.md#direct-native-readiness-in-a-mixed-ros-executor)

### Measure the DDS helper rendezvous on the direct wait path

Added opt-in timestamps to the selected direct reader and a matched six-round
native/direct/traced Path comparison. The existing Lyrical root, loan probe,
colcon overlay and memory guard were reused. The executor records poll return,
guard handling, native acquisition/drain and synchronization. The DDS helper
independently timestamps its wait return. One row per verified loan ties these
events to the publisher and application callback. The harness rejects a
missing blocking wake or an inconsistent timestamp chain.

All 1,080 frames passed. On the untraced direct path, median/p95 were
89.82/130.97 µs versus native 44.56/69.42 µs. In 300 post-warmup traced
samples, the per-frame sum of interrupt and post-drain synchronization was
20.26/35.92 µs. Cyclone had returned by the end of native drain in 168 cases.
Acquisition and application dispatch also used substantial time. Keep the
migration gate closed and measure the corresponding native executor stages
before selecting the next implementation change.

With tracing disabled, both direct and default modes passed the mixed DDS wake,
queue-pressure, retention and restart checks; direct Path loan and copy both
passed. Reproduce with the previous entry's pressure/path commands and the
[matched matrix, stage definitions and raw data](../rmw-agnocast/README.md#timing-the-direct-wait-dds-helper).
The benchmark's minimum sampled host MemAvailable was 15,288 MiB.

### Compare native and direct RMW at the same Agnocast loan boundary

Added two compile-time, default-off userspace probes at subscription epoll
return and subscriber loan creation. The first native-only trial could not
pair the RMW's callback-entry timestamp with the exact loan-creation boundary.
Built a private copy of the instrumented Agnocast library for both traced
readers and restarted the matrix in a fresh directory. The preliminary runs
are excluded. The installed library and kernel were reused. The new harness
also checks the direct RMW's inner native timestamps against its outer wait
trace by object address and entry ID.

The four-round, order-balanced laptop matrix verified 960/960 Path frames.
Between native epoll return and loan creation, native/direct medians were
25.08/21.21 µs. Between loan creation and application callback, they were
0.68/33.03 µs. All four rounds showed the post-loan gap. Untraced end-to-end
median/p95 were 51.90/94.28 µs native and 111.21/186.62 µs direct. Keep the
Bazel milestone closed. Compare the ROS executor's dispatch overhead next.

The single-job build and serial matrix kept at least 13,792 and 14,396 MiB
host memory available respectively. After the matrix, the untraced direct
Path loan/copy and mixed DDS wake, queue pressure, retained-loan and reader
restart cases passed using the previous entry's path and pressure commands.
[Exact build and run commands, timing boundaries and raw measurements](../rmw-agnocast/README.md#comparing-the-native-executor-and-direct-rmw-at-loan-creation).

### Isolate single-ready-subscription dispatch

On the exported laptop Lyrical root, built a probe-only single-threaded
executor control that uses the same wait_for_work and execute_subscription
methods as normal rclcpp dispatch. Only the ready-subscription selection and
scheduling path changes. Five serial, position-balanced rounds verified all
1,500 Path frames, all retained payloads and all 600 traced wake records.
Minimum available host memory was 17,357 MiB during build and 17,092 MiB
during the matrix. Ready-to-callback median/p95 fell from 20.04/35.37 to
18.18/31.22 µs. Untraced single-selection latency remained 1.73×/1.80× native,
with slightly worse p95 than ordinary selection. Keep this fixed-topology
control diagnostic and retain standard ROS executor behavior. Revisit the
mixed wake and DDS synchronization path before optimizing entity selection.
[Commands, matched controls, metrics and raw frames](../rmw-agnocast/README.md#dispatching-a-single-ready-path-subscription)

### Measure the helper-free native wake control

In the existing Lyrical colcon overlay, added a diagnostic native-only poll
to the direct RMW reader. Used standard ROS executor dispatch throughout.
Six serial rounds balanced all three run orders pairwise and verified 1,080
Path deliveries. Native Agnocast median/p95 were 41.03/58.69 µs, mixed RMW
83.91/121.37 µs, and helper-free RMW 66.39/105.53 µs. Minimum host memory
available during build and matrix was 17,000 and 17,060 MiB respectively.
The mixed pressure/restart test passed. The helper-free reader missed the
idle DDS wake deadline as expected. Both helper-free latency metrics exceed
the 1.20× native target. Keep the Bazel milestone closed and investigate
PointCloud2 CDR avoidance on Universe next.
[Exact commands, control semantics and measurements](../rmw-agnocast/README.md#removing-the-dds-helper-from-the-direct-wait)

### Give the blocking mixed DDS helper its own wait set

A fixed-topology probe scope pins entity lifetimes in a single-threaded
executor. The helper waits indefinitely in Cyclone on private arrays and
signals an eventfd on DDS readiness. Native delivery completes on the ROS
executor without interrupting or joining the helper. The scope stops and
joins it before entity teardown. This required changes to the experimental
RMW and probes only. Three runs also replaced an ordinary DDS subscription
between scopes, resumed on the same executor, delivered simultaneous DDS and
native samples and shut down the idle context. The ordinary mixed pressure
regression passed.

Three serial laptop matrices verified 2,880 frames. Every fixed reader
reported 60 native wakes and zero native-triggered helper interruptions.
Pooled median/p95 were 69.44/101.55 µs fixed, 68.74/98.57 helper-free,
86.64/130.73 original mixed and 43.86/78.32 native. The fixed path recovered
the helper-free median with both wake sources, while p95 varied between
series. The 1.20× migration gate remains unmet. Minimum sampled host
MemAvailable during the three matrices was 13,582 MiB. Keep coordinated
reconfiguration and stable entity ownership explicit before broadening use.
[Setup, checks, exact commands, all three series and limitations](../rmw-agnocast/README.md#fixed-topology-blocking-mixed-wait)

### Test fixed wait and CDR avoidance in the Universe crop pipeline

Ran the existing Lyrical Universe source, crop and sink on the laptop. Starting
fixed wait immediately rejected a crop event-list growth (10 to 18 after the
first native wake). Used ordinary mixed wait through the first verified
frame, drained ready work, then entered the fixed scope under the standard
executor. All fixed receivers recorded 59 native wakes, zero native-triggered
interruptions and one stop interruption. The broad three-round matrix
verified 1,440 frames. Fixed CDR median/p95 were 0.970/1.120 ms, versus
0.998/1.328 ms with ordinary direct mixed wait and 0.365/0.545 ms native.

Added an opt-in, versioned same-host representation for CPU PointCloud2. Typed
delivery copies metadata and point bytes into Agnocast storage, then
reconstructs a process-local CPU Buffer. The callback never uses another
process's Buffer implementation. Empty and padded cloud fixtures matched
field-for-field in typed and serialized subscriptions. Direct Path loan/copy
and mixed pressure/restart regressions passed. Two focused matrices verified
another 1,080 frames: pooled median/p95 were 0.554/0.961 ms for host-cloud,
0.994/1.126 ms for fixed CDR and 0.395/0.876 ms for native Agnocast. The 1.40×
median misses the 1.20× target. Keep the Bazel milestone closed and focus the
next control on payload copies and receiver-held loan lifetime. Minimum sampled
available host memory in the three matrices was 13,940 MiB.
[Commands, startup failure, counters, CPU/RSS and raw frames](../rmw-agnocast/README.md#fixed-mixed-wait-in-the-universe-pointcloud2-pipeline)

### Receive Universe point bytes through a Buffer that owns the native loan

Added an opt-in typed host-cloud take that restores PointCloud2 metadata and
attaches the received Agnocast loan to a reader-local, read-only Buffer. The
new backend requires an explicit accepting subscription. A CPU-only subscriber
in the same process still receives a mutable CPU Buffer, and a generic reader
receives serialized ROS data. The two-process probe verified payload address
identity, independent mutation of a copied message, survival past history
eviction and ROS shutdown, and final release on another thread. The copying
and pressure/restart regression probes also passed.

The first component run exposed a cross-library vtable comparison in the
cast to a final header-defined backend class. A backtrace and disassembly
located the failure. Removing final enabled RTTI lookup and both receiving
components completed six runs. Both RMW controls used explicit typed
subscriptions. Each retained the blocking wait and both achieved 59 native
wakes with zero native interrupts at each receiver in every timed run.

Six laptop runs per case verified 1,080 frames. Native, receive-copy and
receive-view median/p95 in ms were 0.387/0.602, 0.510/0.659 and 0.475/0.595.
The view's 1.23× native median misses the 1.20× gate in both run orders.
The pooled p95 passes. Total child CPU time increased from 0.652 s for
copy to 0.710 s for view. Builds ran serially with a 1,200 MiB cap and
runtime used 512 MiB. Lowest sampled available host memory was 12,465 MiB.
Keep the Bazel milestone closed. Next isolate the publisher copy at each
edge with an explicitly loaned output allocation and the same receiving view,
retaining a conventional CPU publication as the control. Open issues include
mutable publisher ownership, cancellation, and the cost of slow readers.
[Reproduction, raw samples and limitations](../rmw-agnocast/README.md#receiver-local-buffer-view-of-an-agnocast-point-payload)

### Borrow CPU PointCloud2 before filling both pipeline outputs

Tested the Lyrical rclcpp publisher-loan API on the same Universe crop fixture
and fixed blocking wait as the receiver-view experiment. A benchmark-local
wrapper borrows at unique output allocation time. The RMW restores typed
metadata in shared storage, moves the point vector when it is in the writer
pool, and copies a private vector. The contract checked an abandoned loan,
retention through shutdown, serialized and CPU subscribers, address identity
for shared storage and a deliberate private-vector fallback. The copy-mode
and mixed pressure/restart regressions passed.

A late borrow let process-private fields reach the reader, which faulted in
metadata restoration. Moving the borrow before filling and checking allocation
ownership fixed this. Loaning during the crop's first callback also caused a
Cyclone abort while creating the lazy PublishedTime publisher. Running the
first frame with ordinary publication allowed the diagnostic graph to initialize.
The other 59 publications per edge used loans with zero private payload copies.

Six laptop runs per case verified 1,080 frames. Native, conventional publication
with a receive view, and loaned publication with a receive view measured
0.317/0.523, 0.424/0.553 and 0.386/0.582 ms pooled median/p95. Loan/native
was 1.19×/1.04× in the forward series and 1.23×/1.15× in reverse. The pooled
1.22×/1.11× misses the median criterion. Keep Bazel adoption pending.
Minimum sampled host availability was 12,244 MiB during the final Universe
build and 13,175 MiB during the paired matrices. Next isolate the allocation
window around the point payload so DDS diagnostics and other callback
allocations can run on the ordinary heap, then test cold-start entity creation
and repeat the paired measurement. The same-thread publisher restriction and
stable graph during fixed wait still apply.
[Commands, ownership checks, failures and raw runs](../rmw-agnocast/README.md#transfer-cpu-point-payloads-through-a-publisher-loan)

### Use shared point storage from the first crop callback

Changed the source and crop to scope Agnocast heap selection around point
vector growth. They fill ordinary PointCloud2 messages and acquire the
publisher loan at handoff. At that point the existing RMW copies the metadata
and transfers the already-shared vector. This eliminated the first-frame copy
and allowed cold DDS diagnostic creation on the original crop path. A separate
Cyclone subscriber started before the crop, confirmed the topic initially had
zero publishers and received 60 stamped PublishedTime messages. Its pipeline
also verified 60 output frames and 60 zero-copy point publications per edge.

Six fresh process groups per case verified 1,080 frames. Pooled native,
previous longer loan and scoped median/p95 were 0.357/0.616, 0.421/0.641 and
0.424/0.671 ms. Scoped/native met the pooled target at 1.19×/1.09×. Median
varied with order (1.30× forward, 1.17× reverse). The scoped case used 0.668 s
child CPU per run versus 0.619 s native. Serial builds and runtime used
1,200 and 512 MiB memory caps. Lowest sampled host availability was 17,200 MiB.

I edited the benchmark driver while the forward series was running. Bash
reported a parse error after writing all nine verified frame logs and their
resource files. Reran the summary on those complete files and ran the reverse
series and diagnostic with the finalized driver. A Bazel reproduction milestone
is warranted for this specific same-host CPU path. Broad wrapper migration
still needs evidence on a dynamic graph, realistic sensor load and stable
latency across repeated runs.
[Commands, controls, raw results and restrictions](../rmw-agnocast/README.md#scope-the-agnocast-allocation-to-point-storage)

### Record the bridge decision and test native reliability matching

Treat 1.20× native median and p95 as an engineering milestone. Judge small
latency changes by paired runs and variability. Prefer supervisor-owned,
startup-configured bridge routes for the pilot. The explicit bridge and
Cyclone PSMX designs remain alternatives. Their comparative PointCloud2
bridge costs are open.

Ran the standalone two-writer Path test first. In the two native runs all
endpoints used rmw_agnocast, with bridging off. Counts reported one compatible
writer. Both native copy and loaned takes delivered all three incompatible
samples alongside the three compatible samples, with empty GIDs. A separate
ordinary Cyclone run delivered only the three compatible samples and passed
receiver-local attribution. An initial writer-process byte comparison also
failed under Cyclone, so the final probe calibrates callback identities in the
receiving process. The native assertions remain red to catch the actual fix.
[Commands, evidence, diagnosis and next test](../rmw-agnocast/README.md#two-native-writers-and-one-reliable-path-reader)

### Enforce native reliability matching and preserve the writer GID

The two-writer Path probe from the previous entry exposed a data-plane mismatch
with the Cyclone discovery counts. Reading the Agnocast kernel receive loop
showed why rejecting incompatible messages during take would be too late at
shallow depth. Implemented separate native reliability routes and a versioned
writer-GID trailer in the experimental colcon RMW. Native data stays on the
laptop and uses the existing heaphook and kernel module. Cyclone supplies the
graph endpoint identity and resolved QoS.

Validated both blocking wait paths and both rclcpp take modes. With two writers
on one ROS topic the reliable reader received sequences 2, 4 and 6, zero
incompatible samples, and the originating writer's GID. With an idle depth-one
reader, a reliable sample followed by 64 incompatible publications survived
in all four configurations. A best-effort calibration reader received all six
subsequent samples, classified by writer. Typed and generic serialized cloud
callbacks also matched the writer GID for CDR, host-cloud, view and publisher
loan paths. Pressure, reader death, retained references, Path, Trajectory and
60 distinct delegated diagnostics passed. Both upstream bridge directions
passed their on/off controls with the legacy wire explicitly selected.
A bridge into the versioned native routes remains open.

[Reproduction, benchmark and deployment implications](../rmw-agnocast/README.md#native-writer-identity-and-reliability-before-queue-admission)

The legacy depth-one negative control lost its reliable sample and delivered
one incompatible sample. Ordinary Cyclone and the new implementation retained
the reliable sample. All 1,440 crop frames across 24 timed runs passed. The
new wire reached 1.23× native median and 1.17× p95. Paired p95 deltas against
the legacy wire varied from −72 to +151 µs. Keep tracking that spread as we
implement a bridge for the versioned format.

### Bridge the versioned native wire to ordinary Cyclone DDS

The previous raw bridge needed legacy mode and lost native writer attribution
and reliability filtering. Built a typed startup route on top of the v2 RMW.
The RMW now accepts separate native topic lists for publisher and subscriber
creation. A single relay process uses a native endpoint on one side and a
delegated Cyclone endpoint on the other. No modification to the kernel module,
heaphook or ROS message definitions was needed.

On the laptop, Path tests passed on the same public topic in both directions.
The disabled route delivered zero messages. The enabled route forwarded
one reliable Path and excluded the incompatible Path. Native GID equality
held between the original writer and the bridge ingress for outbound traffic,
and between the bridge publisher and native reader for inbound traffic.
The Cyclone leg exposed receiver-local GIDs. The legacy bridge controls and
the native depth-one incompatibility flood also passed.

The Universe crop compared a local sink alone, a live subscribed bridge with
zero external readers, and a bridge forwarding to an additional stock Cyclone
sink. Both sinks validated point content and order. The biggest visible
difference was at the external reader. Across the six paired rounds it saw
the same frame 0.551 ms later at median. The local median ranged from
0.436 to 0.438 ms across configurations. Idle bridging still consumed CPU
because it took native clouds before checking the external match count.
The separate profile measured 0.538 ms median from source stamp to bridge
callback, 0.334 ms inside that callback through publication and 0.429 ms
from callback entry to observer. The latter two intervals overlap.
The next candidate is avoiding idle payload materialization while qualifying
delivery to a newly attached reader.

[Build, test commands, complete matrix and limitations](../rmw-agnocast/README.md#crossing-the-versioned-native-boundary)

### Start serious-load item 5 with a branched Universe sensing graph

Prioritize representative graph coverage before spending the next latency
budget on the simple crop or tuning the idle bridge. Reused the existing two
Universe crop binaries as serial stages, with a second verifying subscriber
on the intermediate output. Both readers checked all 60 frames, including
every point's content and order. The fixed-wait RMW verified native wakes
and scoped loans at all three publishers. Ran four rotated rounds across
native Agnocast, rmw_agnocast, Cyclone DDS and Zenoh under the 512 MiB runtime
cap. A publisher timer parameter enabled a second rate on the same laptop.
Repeated native and RMW with interleaved rates on the rebuilt binary and
rechecked the original two-edge cold diagnostic. The matrix and confirmation
delivered 2,400 source frames at each reader.

Final RMW/native median ratios at 10 Hz were 1.23 and 1.24 in the two
batches. At 50 Hz they were 0.97 and 1.03. The corresponding 50 Hz p95
ratios were 1.03 and 1.25. A 1.10× engineering milestone is worth pursuing
on selected paths. Median parity on a short burst is plausible. A repeatable
tail or full-system parity result is still open. This step covers branch
fan-out, multiple stages and higher offered load. Next add heterogeneous
sensor inputs and synchronization on a real Universe sensing path under
sustained replay before expanding to the full launch.
[Setup, commands, measurements and limits](../rmw-agnocast/README.md#item-5-first-branched-universe-workload)

### Separate the preceding gap from the sustained rate

The previous 10 and 50 Hz batches changed the rate for a whole process
lifetime. Tested both intervals inside the same process using the branched
Universe workload. Reversed starting phase and transport order over four
runs, first without callback probes and then with a first-crop thread
profile. Also ran constant-gap controls with the same publisher code.
The first native smoke timed out because the fixture checked the rclcpp
context in a native Agnocast-only process. Bounded the diagnostic publisher
loop by the existing 60-frame contract and reran from fresh directories.

Without callback profiling, the final median after a 100 ms gap exceeded
the median after a 20 ms gap in all four RMW runs (56–98 µs). The pooled
medians were 678 and 592 µs. Native Agnocast also slowed after the longer
gap (604 and 554 µs). The first RMW crop's thread accumulated no reported
between-callback runnable delay in any of the 200 profiled post-warmup
intervals. Its stamp-to-entry median rose by 32 µs and its callback CPU time
rose by 37 µs. Longer CPU execution and pre-callback delivery both warrant
investigation. Raising executor priority lacks a measured run-queue bottleneck
here. Exact kernel wakeup times were unavailable to the unprivileged user.
[Setup, raw observations, controls and interpretation](../rmw-agnocast/README.md#does-the-preceding-idle-interval-explain-the-branched-latency-gap)

### Localize the first-hop 10 Hz penalty before choosing a fix

Added opt-in buffered timestamps at native publish, blocking wait and
host-cloud take. Joined writer, reader and first-crop observations by frame
stamp and uniquely matched each post-warmup poll to its loan. Ran four
alternating-gap rounds and two steady-gap pairs per transport. Repeated the
steady pairs with two extra native admission/readiness markers. All 1,440
source frames passed both readers and the original cold diagnostic passed.

Poll return to the take marker carried a repeatable 18–20 µs median increase.
In the steady repeat, +8 µs was before loan admission and +10 µs from exposed
readiness to the take marker. Handoff-to-poll changed sign between batches.
The steady 10 Hz end-to-end median ratio moved from 1.07× to 1.18× despite
similar first-hop results. No latency optimization was applied. Next test
one blocking ready-descriptor dispatch change against the unchanged control
before attributing a 1.10× or parity result to it.
[Commands, stage definitions, evidence and target arithmetic](../rmw-agnocast/README.md#locate-the-first-hop-cost-after-a-longer-gap)

### A/B dispatch from the already-ready subscription descriptor

Implemented an opt-in RMW path that resolves each route FD to its registered
Agnocast callback ID at reader creation and hands the known POLLIN route to
the stock event handler. It drains deferred work and continuations using the
same executor machinery. Compared with zero-time inner epoll in the same
binary, preserving the blocking outer wait and DDS delegation. Reliability
flood, pressure/restart, retention, crash cleanup, host-cloud loan and cold
DDS diagnostics passed. Dispatch counts verified the new path on both crop
stages and both readers. All 2,640 frames from 44 runs passed both sinks.

At 10 Hz the first unprofiled result moved from 1.15× to 1.08× native median.
A separate repeat moved from 1.15× to 1.20×. B won three of eight same-round
median comparisons and used more child CPU in both batches. Both variants
measured 41.4 µs median from poll to take at 10 Hz. B retained the longer-gap
poll-to-loan penalty. This isolates redundant epoll discovery as an
insufficient explanation. Keep A as default and investigate the event handler
and downstream ROS dispatch separately before another optimization.
[Commands, controls, measurements and limitations](../rmw-agnocast/README.md#ab-the-ready-subscription-descriptor)

### Trace the existing receive handler and ROS dispatch at 10 and 50 Hz

Kept A as the control following the ready-descriptor A/B. Instrumented an
isolated Agnocast library at the eventfd read, deferred receive function,
receive ioctl and loan callback. Loaded it only in the first RMW crop.
Wrapped the RCL wait, capability check and take APIs there. Joined the
markers to each original cloud timestamp and required their ordering.
Added a repeat that separates rclcpp ready-selection and subscription
execution, and a light-probe control to quantify broad observer effects.

The eventfd read changed by +0.2 µs in alternating gaps and −0.2 µs in the
first steady comparison. The receive ioctl rose by 1.2–1.3 µs. Several
smaller costs accumulated on the native receive side. The first two profiles
both put about 6 µs of extra time between RCL wait return and the loan check.
The lighter steady profile still measured 30.1 µs additional time from
source stamp to first callback at 100 ms. These measurements narrow possible
optimizations while leaving CPU frequency and cache effects open.
[Build, profiles and evidence](../rmw-agnocast/README.md#split-the-default-receive-handler-and-ros-take-path)

Two detailed steady profiles put +2.4/+3.7 µs between rcl_wait return and
entering rclcpp ready selection, and +1.0/+1.5 µs inside selection itself.
An alternating-gap placement check then found the gap even when the first
crop returned from its wait on the same logical CPU as for the preceding
frame (49.0 vs 83.3 µs stamp-to-callback). CPU migration alone cannot
explain the result. Keep the current transport and executor behavior.
The next discriminating control is a fixed-work timing probe to test sensitivity
to the interval independent of ROS code. The six batches verified 2,880
source frames at both readers. The separate original cold diagnostic passed.

## 2026-11-21 — Does the idle-gap penalty persist into ordinary callback work?

Built the first-crop fixed-work probe with sequential colcon inside the
exported Lyrical root. Compared native Agnocast and blocking rmw_agnocast A
on the branched laptop graph, using 20 and 100 ms gaps in each run. Timed
two identical arithmetic blocks, repeated with zero iterations, then
repeated the original work batch. Verified both checksums, actual source
intervals, and all 1,440 frames at each reader. The separate 10 Hz cold
diagnostic passed with 60 distinct timestamps. The lowest available host
memory was 9,867 MiB during build and 10,321 MiB during measurement.

Long gaps increased time to callback entry in every RMW round, by 7.2 to
32.8 µs. The first block's pooled median thread time changed by −0.16 µs
and +0.14 µs in the work batches. The same observed CPU subset gave the
same qualitative result. Keep A and move the diagnostic earlier, to the
return from blocking poll, where a transient wake effect could still appear.
This experiment did not change transport behavior or measure sustained
end-to-end 10 Hz parity.
[Reproduction, empty control, native comparison and raw data](../rmw-agnocast/README.md#fixed-cpu-work-at-the-first-crop-callback)

## 2026-11-21 — Close the crop-only 10 Hz investigation

Used the installed Lyrical overlays, laptop Agnocast module and guarded
colcon runner to probe the first reader immediately after its blocking poll.
The 4,096 dependent arithmetic iterations took 5.3/5.2 µs of thread time
after 20/100 ms gaps. With the work, the median interval from its end to
take was 30.9/41.5 µs (empty control 30.6/42.6). An arithmetic warm-up
left the receive-path gap. Tested one scheduling change that can apply at
wake: a process-scoped utilization minimum of 512, inherited by the whole
candidate graph. Verified the effective minimum for each application. The
timed matrix used the ordinary sensor timer and disabled tracing.

Ran two independent, interleaved native/A/candidate matrices with both
steady rates. The candidate's 10 Hz final-sink median rose from 670 to 676
µs and from 652 to 668 µs. Its pooled 10 Hz p95 and CPU improved in both
batches, while 50 Hz p95 reached 1.85 ms in the repeat. Keep blocking A
and the default scheduler. The low-rate gap remains workload evidence; a
root cause and an end-to-end fix are still open. Close this line of
microbenchmark tuning and carry A forward to multi-LiDAR synchronization.

Both readers validated 960 frames across diagnostic runs and another 2,880
across the timed matrices. The original cold diagnostic delivered all 60
distinct samples. Sequential builds used the 1,200 MiB limit and runs the
512 MiB limit. Existing archived uninstrumented ready-FD and light hop
summaries reproduced byte-for-byte with the updated analysis scripts.
[Exact commands, paired medians, p95, CPU and raw observations](../rmw-agnocast/README.md#blocking-poll-probe-and-graph-wide-scheduler-hint)

## 2026-11-21 — Enter Universe through the wrapper's ROS path

The Core wrapper's build switch controls availability of the native API.
A native-capable executable can select rclcpp at runtime with ENABLE_AGNOCAST=0.
On that path RMW_IMPLEMENTATION selects the experimental middleware. Use
the normal rclcpp container and provide the heaphook in its process environment.
The wrapper's disabled launch branch preserves existing LD_PRELOAD and does
not add the hook. All local Agnocast participants need the matching module,
device and runtime libraries.

Ran the two-crop branched smoke through the generated crop and endpoint
executables in the compiled-with-native overlay. All five processes logged
rclcpp mode. The RMW reported CDR endpoints on /input, /stage1 and /output.
Both verifying readers received 60 frames at 10 Hz. The memory-guarded run
reported 11,834 MiB minimum host memory available. This verifies middleware
selection independently of the specialized scoped wait runner. This route
serializes the point cloud and provides a functional control.

From the experimental worktree, use a fresh output directory:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export BUFFER_RUNTIME_ONLY=1
out=$(mktemp -d build/rmw-agnocast/wrapper-entry-XXXXXX)
experiments/buffer/run-lyrical.sh timeout 65 bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/rmw-agnocast/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  python3 src/universe_crop_benchmark/run_case.py rmw-agnocast "$1/frames.csv" --branched --resources "$1/resources.csv"
' bash "$out"
```

The Universe concatenate_and_time_sync_node in this checkout registers with
rclcpp_components and uses regular rclcpp subscriptions and publishers. Start
with its normal executable, route resolved cloud topic names on both endpoints
and leave TF, motion inputs, status and services delegated to Cyclone. Verify
cloud contents and timestamps against Cyclone before enabling the host-cloud
representation and testing the scoped blocking wait on this executor. Its
default subscription options, output allocation and loan lifetimes need
separate verification for a zero-copy claim. Keep native-wrapper A/B on a
component that actually implements the native API.
[Smoke observations](../rmw-agnocast/wrapper-entry-results/)

## 2026-11-21 — Integrate the Universe three-LiDAR synchronizer

Built the real CPU concatenate_and_time_sync_node sources and rclcpp component
registration in an isolated colcon package. The laptop runs its exported
Lyrical userspace and Agnocast device. The build uses one worker, the
1,200 MiB build limit and ENABLE_AGNOCAST=0. Use the existing patched
rclcpp/RMW overlay and heaphook for the RMW cases. Checked the resolved
native input/output endpoints, validated delegated output_info and static
TF, and left bridging off in every mode.

Two source changes were necessary. The initial compile failed at the removed
message_filters/pass_through.h. Removed five unused includes from the public
synchronizer header in 0a4bcd6e. The Bazel snapshot and inspected AWF main
still carried them. On the executable's first functional runs all groups
were valid, followed by SIGSEGV at shutdown in both RMW layouts. One
diagnostic rerun reported a double free. The node stored shared ownership of
the collectors and each collector stored shared ownership of the node.
Changed that back-reference to weak ownership and retained the parent only
while executing its callbacks (a61d55cf). Subsequent runs checked the child
exit statuses as well as application output. This isolates the observed
failure to a real graph lifecycle path and does not require a kernel patch.
The CPU component is the tested instantiation of the shared collector template.
[Inspected AWF source](https://github.com/autowarefoundation/autoware_universe/tree/8361f0ef2dd4558864f0d00d8bfb9e036c7102af/sensing/autoware_pointcloud_preprocessor/include/autoware/pointcloud_preprocessor/concatenate_data)

The first scoped-run launcher inadvertently preloaded the hook into an
intermediate env executable. Its re-exec under the same PID produced an
Agnocast add-process error before discovery. Pass all settings in one env
invocation so only the actual process receives the hook. In the scoped
test, enter the fixed wait after the first cloud, once the node has created
its collectors. Verify native wake and delegated completion counters and
application progress through both complete and timed-out groups.

Use the build and matrix commands in the linked README on a fresh output
directory. The separate C++ fixture verifies each segment of every cloud
against known XYZIRC points and frame translations. Matched rates are
10/10/5 Hz with 1 ms inter-sensor timestamp offsets. Each timed run uses 60
half-MiB input clouds, producing 12 complete outputs and 12 intentional
partial outputs. Control modes are Cyclone and Zenoh. The candidate modes
use CDR, copying host-cloud, and copying host-cloud plus blocking A. Native
Agnocast requires a separate native data path for this rclcpp-only node.
Ordinary subscriptions do not opt into the loan-backed host view. The
next integration decision is where the actual synchronizer can consume that
view and where constructing transformed or concatenated data requires a new
output allocation.
[Reproduction, comparison and raw evidence](../rmw-agnocast/README.md#universe-multi-lidar-concatenation-and-synchronization)

Final passes verified 240 matched cloud/metadata pairs from 600 inputs.
Blocking A's complete-group medians were 4.38/5.15 ms and its intentional
partial-group medians were 42.15/42.44 ms. Both runs reported 57 native
wakes and 24 delegated completions. All ten graph invocations passed the
payload, TF, timeout and teardown checks. No consistent complete-group
median advantage over ordinary host-cloud was established.

## 2026-11-21 — Read the synchronizer inputs from retained Agnocast loans

Kept the experimental adapter in universe_sync_benchmark. The fixture applies
loan-input.patch to two build-directory copies when enabled and directly
compiles the tracked Universe sources when disabled. Compared the Universe
subtree against 1c78effe, which already includes the Lyrical header and
collector lifetime fixes. Keep direct Universe edits for demonstrated fixes.

The ordinary rclcpp subscriptions previously requested CPU buffers. The
RMW now accepts its named host-view backend in the Lyrical subscription
options and exports the header via ament. The three experimental subscriptions
request that backend. The consumer reads the retained vector at conversion,
after the collector has waited for its peers or for the 40 ms timer. A
matched CPU-copy control performs the identical XYZIRC byte conversion
under the same blocking A wait. Packed rows take a bulk copy into canonical
XYZIRC output. The padded-input test additionally exercises per-point stride
and skips end-of-row padding. Keep transformation and output ownership
identical in both cases.

Use the guarded build and run commands in the linked README. For the
unadapted colcon control run build-sync.sh under the same guarded runner
with AUTOWARE_ENABLE_AGNOCAST_HOST_VIEW=OFF and run the Cyclone graph before
rebuilding the enabled case. Build with one worker under the 1,200 MiB cap,
then run graphs one at a time under the 512 MiB cap. The pre-existing host-view
probe also passed address identity, retention, independent mutation, final
release, and the empty and padded cloud checks. The RMW-to-CPU input copy
and the algorithm's output construction are separate costs. The experiment
does not establish native Agnocast parity.
[Commands, per-run evidence and latency comparison](../rmw-agnocast/README.md#read-a-retained-input-loan-in-the-universe-synchronizer)

In the final isolated build all 22 timed graphs exited cleanly and verified
528 output groups and their metadata. The four view runs took all 240 input
clouds as retained views, and the four matched copying runs took all 240 as
CPU buffers. Complete-group median fell in all four pairs, from 3.89–4.16 ms
to 2.60–2.88 ms. Partial-group latency remained dominated by the 40 ms
collector timeout. The padded audit verified all 60 owner references expired
at teardown. Use the view for further experiments and keep the Universe
subtree at its last verified fixes while studying the output publication path.

## 2026-11-21 — One Universe CUDA transform edge on the laptop

The question was whether a GPU-resident LiDAR edge needs CUDA support in
rmw_agnocast before Autoware nodes can use standard PointCloud2. The colcon
fixture links the unchanged Universe concatenate transform and the production
blackboard publisher, subscriber, registry, and allocator sources. Two test
nodes call the kernel. A writer translates X by the frame sequence directly
into transport-owned GPU storage. A GPU reader adds three on a second stream.
The verifier checks every XYZIRC field of all 32,768 points after each frame.
An independent CPU observer in the mixed topology checks the writer's result.
The control exercises blackboard negotiation and asserts device address
identity. The composed rclcpp intra-process Buffer case also asserts identity.
The split case checks the CUDA backend type, imports its input and runs the
consumer kernel. Address equality across processes is not meaningful.

Use the exported Lyrical root and the CUDA Buffer overlay described in the
README. This laptop has an RTX 5070 Laptop GPU, driver 595.99.02 and CUDA 13.0.
The image's glibc math headers and nvcc disagreed on the exception specifications
of rsqrt and rsqrtf. The build script compiles just the unchanged .cu object on
the laptop with GCC 13.3, then builds the ROS C++ endpoints and the blackboard
sources with colcon in Lyrical. It leaves the toolkit and the Universe tree
intact. On another GPU select its architecture with GPU_ARCH. Run from the
experiment worktree, with the guard enabled throughout:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
bash src/universe_gpu_edge_benchmark/build.sh
export BUFFER_RUNTIME_ONLY=1 ROS_DOMAIN_ID=183
for mode in blackboard intra composed split mixed mixed split composed intra blackboard; do
  experiments/buffer/run-lyrical.sh bash src/universe_gpu_edge_benchmark/run.sh "$mode" || exit 1
done
```

All cases select rmw_zenoh_cpp. The blackboard uses its negotiated intra-process
notification. The Buffer cases exercise the rclcpp intra-process path, composed
nodes with that optimization disabled, and separate processes on one host. In
the mixed case only the CPU subscriber asks for CPU storage. Each graph sends
24 ordered 512 KiB clouds at 10 Hz. Timing starts before message construction
and ends after the consumer kernel completes, before verification readback.
CPU observer timing ends at callback access before the verification copy.
The p50 and p95 are nearest ranks 10 and 19 of the last 20 frames. Scheduling,
allocation and stream synchronization are included. The blackboard producer
synchronizes its stream before publish as required by this API. The Buffer
writer releases its output handle to record readiness. GPU clocks were not fixed.

Both orders passed. All 240 GPU deliveries and all 48 additional CPU
deliveries matched. GPU-only split median moved from 0.57 to 3.33 ms.
With a CPU observer the GPU median moved from 4.40 to 1.05 ms. The
intra-process Buffer median crossed the blackboard median between rounds.
The measurements establish interoperability and composed device ownership,
with insufficient repeatability for a latency ranking. The ordinary CPU
fan-out can stage payload bytes. Timings do not isolate IPC cost.

Close this one-edge milestone and resume the Universe CPU synchronizer
publication experiment. Keep the CUDA Buffer backend independent of
rmw_agnocast. Reopen native CUDA descriptor forwarding only for a deployment
requiring same-host split GPU nodes under that RMW. Qualify ownership from
enqueue through delayed take, allocation reuse, dropped samples and endpoint
teardown before relying on that route. This fixture does not run the entire
Universe GPU component or compare Agnocast and Cyclone GPU transports.
[Two-round results](../../src/universe_gpu_edge_benchmark/results.csv)

## 2026-11-21 — Move the CPU synchronizer's finished output into a publisher loan

Followed the Universe synchronizer's final unique-pointer publish through
rclcpp to the host-cloud RMW's const-message publish. That route constructs
HostCloud by copying the output vector. Tested a short native ROS publisher
loan at the same call site. A negative control moved a privately allocated
message into the loan. The candidate also reserved the completed output's
point storage in the shared writer pool before the existing append loop.
Kept the input view, blocking executor, TF and component code identical
across the three RMW cases. The edits apply only to the fixture's build
copies. The tracked Universe and RMW implementations required no change.

The private-loan control reported 24 publisher loans and 24 private copies.
The shared-output case reported 24 loans and zero private copies. Both
validated every point, TF and source metadata on padded input, including
the 12 intentional timeout groups. Both observed release of all 60 retained
input owners. At the packed test load the writer eliminates 30 MiB of
publication payload copies per 24 groups. The concatenation append and the
ordinary CPU subscriber's receive copy still run.

An exploratory batch verified the payloads but encountered a shell parse
error at teardown after the running launcher was edited. Discarded that
batch. Rebuilt the fixture and reran the full matrix with the launcher held
fixed. Timing runs use no stage timestamps. Separate diagnostic runs
measure reserve, append and publication on the same blocking executor.
[Reproduction and measurements](../rmw-agnocast/README.md#transfer-the-universe-synchronizer-output-through-a-publisher-loan).

Four paired latency runs favored ordinary output publication. The shared
route eliminated the final writer copy but added 1.03–1.49 ms to the median
for complete groups. Two stage profiles in reverse order and four paired
writer/sink trace graphs put the larger delay before entry to the RMW
publish call. Keep ordinary publication as the reference while splitting
input arrival and collector scheduling from conversion and transformation.
The initial trace launcher inadvertently preloaded the heap hook in an
intermediate env executable and process registration failed. Moving the
trace environment assignment before the preloaded child restored clean
startup. The four archived trace runs each matched all 24 writer and reader
timestamps. Across the final 14 timing graphs, six writer profiles, four
paired trace graphs and two padded audits, the sink verified 624 clouds and
their corresponding metadata.

## 2026-11-21 — Native Agnocast on the three-LiDAR synchronizer

Built a native comparator in a separate colcon prefix. Selecting the native
build applies a fixture-only transport patch and links the installed Lyrical
Agnocast library and mixed CIE. The native point-cloud topics carry typed
PointCloud2 loans. The ordinary ROS metadata and TF paths and the 40 ms ROS
collector timer are present on both sides of the comparison. Timings include
source publication and sink dispatch. The native sink retains the output
loan while the ordinary RMW sink receives a CPU message. Keep this distinction
when interpreting end-to-end results and comparing them with the crop graph.

The copied node header uses relative sibling includes, so the isolated native
target needs the original concatenate_data header directory as a fallback.
The first functional native graph verified all 24 outputs, but the last
collector loans outlived the native input subscriptions. At teardown the
kernel rejected a subscriber reference release. In the native build copy,
declare subscriptions before the collector list so the collectors are
destroyed first. Release sink loans before destroying the output subscription.
On padded input the thread-local audit ran when the CIE worker stopped and
saw two inputs still held. A separate process-lifetime weak-owner audit
observes release after component destruction. The native wire uses CPU
vectors directly. The local input facade allows the unmodified collector to
call Lyrical Buffer methods safely.
[Build, graph design and validation](../rmw-agnocast/README.md#native-agnocast-comparator-for-the-three-lidar-synchronizer).

All 12 final timing graphs exited cleanly and verified 288 output clouds and
metadata records. The additional padded native audit verified 24 outputs and
all 60 retained input owners expired after component teardown. Complete-group
rmw_agnocast/native median and p95 were 0.974× and 1.271×, respectively.
Partial-group median was 41.625 ms for the RMW and 52.048 ms for the native
mixed CIE. The comparison supplies a direct native baseline for this graph.
Keep the retained-input implementation and defer further tuning. All runs
used one guarded graph at a time, 512 MiB runtime and 1,200 MiB build caps.

## 2026-11-21 — Launch three Universe crops and a synchronizer with runtime RMW selection

Built the Universe crop component directly from the tracked source with
ENABLE_AGNOCAST=0 and the crop fixture's Buffer patches disabled.
The older endpoint executable in the crop fixture initially failed to build:
it called allocate_output_message_unique directly on an ordinary rclcpp
publisher. Switched that fixture call to the existing wrapper macro, which
selects the correct allocator in either build. The crop implementation required
no change. Built two synchronizer prefixes, one from the original source and
one with the previously measured input view. The generated sensing type-support
libraries reside in the earlier Universe sync overlay; sourcing that overlay at
runtime resolved the initial component/fixture loader failure.

ROS launch loads all three crop plugins into the standard container. The
separate synchronizer process consumes the three cropped topics; a separate
consumer verifies the concatenated payload and metadata using the original
source stamps. Each crop retains a different 16,384-point range, so a swapped,
missing or bypassed filter can be detected in the final data. Dynamic load
services, TF and metadata remain on ordinary ROS. Inspect each rmw_agnocast
launch for a host-cloud reader and writer on each of the seven cloud topics
and check all five application processes terminate cleanly. Installed
build-marker, configured sources, commands and checks are recorded with
the results. Use the two unmodified component implementations as the
runtime-selection control; compare ordinary and scoped-runner execution
with the identical adapted component binary.
[Reproduction and deployment details](../rmw-agnocast/README.md#launch-three-universe-crops-into-the-three-lidar-synchronizer).

Ten timing launches verified all 240 synchronized outputs and metadata
records, with three successful dynamic component loads and five clean
application exits per launch. The ordinary unadapted rmw_agnocast graph
passed using normal ROS publishing, subscriptions and launch. With the
retained-input adapter the complete-group median/p95 were 2.404/3.359 ms
under stock launch and 2.407/3.132 ms under the scoped runner. Keep stock
launch for the next representative workload and retain the runner for
diagnostics. The timing run minimum host MemAvailable was 11,695 MiB.

An additional stock launch passed after adding explicit launch failure
propagation for the verifier. Rebuilt and reran the original synchronizer-only
fixture in retained-input and native Agnocast modes. Both verified all 24
groups with 60 retained inputs and clean shutdown. The native regression uses
the shorter graph and is excluded from the launch timing table.

### 2026-11-21 — Top LiDAR arrives on either side of the synchronizer timeout

Used the preceding installed three-crop Universe graph, laptop and 40 ms naive
synchronizer timeout. Changed only the source and sink fixture. Each 100 ms
group retains its acquisition stamps at 0/1/2 ms for left/right/top. On
alternate top publications the source waits until 15 or 50 ms from group
start. It logs when it enters publish, upstream of the crop. Odd groups still
have no top sample. The sink checks membership, source stamps, transformed
points and timeout metadata, including a top-only output if the pair has
already timed out. No Universe implementation changes were needed.

From the worktree with the previous milestone's overlays installed:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  cmake --build build/universe-pipeline/obj/universe_sync_benchmark --target sync_fixture -j1
  cmake --install build/universe-pipeline/obj/universe_sync_benchmark'
bash experiments/rmw-agnocast/bench-arrival.sh build/universe-pipeline/new-arrival-pairs
SYNC_AUDIT=1 SYNC_TOP_JITTER=1 BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh \
  timeout -k 5 65 bash experiments/rmw-agnocast/run-pipeline.sh stock
```

Ran two rounds in reverse order, sequentially, with 512 MiB runtime scopes.
All 12 launches verified every cloud and metadata record. The 36 top inputs
released outside the timeout each produced a separate top-only output.
The independent stock audit recorded 60 loans, 60 releases and 15,728,640
bytes. Runtime peak memory across scopes was 329.67 MiB and minimum host
MemAvailable was 16,033 MiB. The [results and interpretation](../rmw-agnocast/README.md#top-lidar-arrival-jitter)
apply to this laptop, matcher and schedule. Next isolate slow-consumer
behavior with nominal sensor timing before combining both conditions.

### 2026-11-21 — Slow output consumer at nominal LiDAR timing

The question was whether a busy consumer changes synchronization, holds
Agnocast storage, or loses data before it can drain its queue. Kept the
previous launched graph, crop ranges, stock executors, 24 acquisition groups
and 10/10/5 Hz rates. Set SYNC_SLOW_SINK to make the existing single-threaded
sink sleep for 125 ms on every cloud callback, immediately after recording
entry latency. Metadata callbacks share the executor. The subscription depth
is 32. The baseline uses the same binary with the flag unset. Both conditions
retain delivered CPU cloud objects in the verifier until it checks every
transformed point, sensor membership, timestamp and metadata record.

On the laptop, reuse the previous milestone's working Lyrical root, kernel
module and colcon overlays. Build the fixture and experimental RMW sequentially:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  cmake --build build/universe-pipeline/obj/universe_sync_benchmark --target sync_fixture -j1
  cmake --install build/universe-pipeline/obj/universe_sync_benchmark'
experiments/buffer/run-lyrical.sh bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  colcon build --base-paths src/rmw_agnocast --build-base build/rmw-agnocast/load-obj \
    --install-base build/rmw-agnocast/load-install --executor sequential'
bash experiments/rmw-agnocast/bench-arrival.sh build/universe-pipeline/new-slow-pairs slow
```

A direct CMake install of rmw_agnocast overwrote the colcon library-path hook
registration. The first baseline failed to load librmw_agnocast.so. Installing
through colcon restored the hook. All timed trials used the repaired overlay.

For separate diagnostics, enable the existing synchronizer input audit and
send the sink's host-cloud handoff trace to a fresh file per launch. The
copying sink releases each pending loan when it copies the output and pops
the queue. The added trace timestamp is taken immediately after that pop.
Measure the interval from reader admission to that point, including copying
and scheduling. The sink's later sleep holds its local copy. These timestamps
do not measure the publisher's complete allocation lifetime.

```bash
mkdir -p build/universe-pipeline/slow-traces
for condition in baseline slow; do
  unset SYNC_SLOW_SINK SYNC_TOP_JITTER
  if [[ $condition == slow ]]; then export SYNC_SLOW_SINK=1; fi
  SYNC_AUDIT=1 SYNC_SINK_TRACE="/ws/build/universe-pipeline/slow-traces/$condition.trace" \
    BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 65 \
    bash experiments/rmw-agnocast/run-pipeline.sh stock
done
python3 experiments/rmw-agnocast/summarize-queue.py build/universe-pipeline/slow-traces/*.trace
```

All 12 timing launches passed. The 720 raw clouds yielded 288 verified
outputs, each paired with metadata. The slow consumer drained all queued
clouds after the finite source stopped. Peak concurrent reader loans in the
separate stock traces rose from one to five. Both audits released all 60
synchronizer input views. The largest timed scope peak was 327.89 MiB and
minimum host MemAvailable was 14,174 MiB. Compare the two rounds per mode
and the queue lifetime evidence in the [results](../rmw-agnocast/README.md#slow-downstream-consumer).
Next combine the tested arrival jitter and slow callback and check that the
late top-only outputs and their metadata survive the larger backlog.

### 2026-11-21 — Combined top-LiDAR jitter and slow output callback

Reused the installed Lyrical overlay and the three-crop Universe graph from
the slow-consumer milestone. All timing launches used the same acquisition
stamps and 15/50 ms alternating top-LiDAR release schedule. The control sink
returned immediately. The combined sink slept for 125 ms on each output
cloud callback after recording its entry time. We paired those conditions so
both sinks would see the same expected sequence of 30 clouds. Alternating
middleware and condition order in the second round reduced run-order bias.

With the preceding milestone's binaries and kernel module installed, run
from the colcon worktree. The runner starts one 512 MiB, swap-disabled scope
at a time and monitors host memory. The two extra stock launches enable
tracing separately from the timed runs.

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
base=build/universe-pipeline/combined-pairs
bash experiments/rmw-agnocast/bench-arrival.sh "$base" combined
for condition in jitter combined; do
  unset SYNC_SLOW_SINK
  if [[ $condition == combined ]]; then export SYNC_SLOW_SINK=1; fi
  SYNC_AUDIT=1 SYNC_TOP_JITTER=1 SYNC_SINK_TRACE="/ws/$base/$condition.trace" \
    BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 65 \
    bash experiments/rmw-agnocast/run-pipeline.sh stock >"$base/$condition.audit.log" 2>&1
done
python3 experiments/rmw-agnocast/summarize-queue.py --outputs 30 "$base"/*.trace
```

All 12 timed launches verified 360 clouds and their metadata from 720 raw
inputs. In the six combined launches, each of the 36 top clouds released
outside the matching window formed a separate output with its original stamp.
All six last callbacks started 1.358–1.366 s after acquisition. The slow-only
reference had six fewer callbacks and finished its last callback entry at
0.605–0.614 s. The two separate stock audits each released 60 input views
and accounted for 30 output loans. Minimum timed host MemAvailable was
14,358 MiB. See the [latency and queue results](../rmw-agnocast/README.md#combined-lidar-jitter-and-slow-consumer).
The depth-32 queue absorbed this burst; sustained overload beyond that depth
and native Agnocast on this complete graph remain open.

### 2026-11-21 — Overflow and recovery of the depth-32 Universe output reader

Kept the combined milestone's three crops, synchronizer, 40 ms matcher
timeout, 10/10/5 Hz input, alternating 15/50 ms top release offsets, and
separate cloud and metadata topics. Extended the fixture to 104 acquisitions
(260 raw clouds and 130 expected outputs). Both long-run conditions prepare
one acquisition's inputs before its scheduled start and free them after
publication to bound source memory. The synthetic Y coordinate cycles within
the existing crop bounds; point intensity still identifies the acquisition.
In the overload condition, the single-threaded sink sleeps for 125 ms on
each of its first 68 cloud callbacks. It records the clock at the end of the
last sleep and resumes normal processing while the sensors continue. The
control runs the identical binary and traffic with a fast sink throughout.

The verifier records cloud and metadata presence independently for every
expected output stamp. It checks every surviving cloud's sensor segments
and transformed bytes, every surviving metadata record's membership/offsets,
and agreement for matched pairs. The last 12 acquisition groups must all
arrive paired. The analysis checks duplicates, the jitter pattern, source
rate and a preselected freshness criterion: time since the last sleep until
the first callback after which every remaining cloud is under 100 ms old at
callback entry. That includes normal matcher waiting. One extra stock run
traces output evictions at the reader and input loan release independently
of the timed runs. No production queue policy changes.

Reproduce from the preceding milestone's installed laptop overlays. The guard
caps builds at 1200 MiB and each sequential launch at 512 MiB with swap disabled.

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  cmake --build build/universe-pipeline/obj/universe_sync_benchmark --target sync_fixture -j1
  cmake --install build/universe-pipeline/obj/universe_sync_benchmark
  colcon build --base-paths src/rmw_agnocast --build-base build/rmw-agnocast/load-obj \
    --install-base build/rmw-agnocast/load-install --executor sequential'
mkdir -p build/universe-pipeline/overflow
bash experiments/rmw-agnocast/bench-arrival.sh build/universe-pipeline/overflow/timing overflow
```

Two opposite-order rounds completed for all three middleware implementations.
All six fast controls verified 130 pairs. The six overload runs yielded
738 clouds and 780 metadata
records out of 780 of each, with every recovered tail paired and fresh.
The separate stock audit matched every evicted stamp to a missing cloud.
All 260 synchronizer input loans were released. The original 24-group stock
baseline and combined fixtures also passed after updating the verifier.
[Timing, resource usage and exact loss records](../rmw-agnocast/README.md#depth-32-reader-overflow-and-recovery).

### 2026-11-22 — Native Agnocast on the three-crop Universe graph

The earlier native synchronizer test omitted the crops. Reused the previous
five-process graph, input generator, distinct crop ranges, static transform,
synchronizer, verifier and sensor QoS. For the native case, build the wrapper
crop with ENABLE_AGNOCAST=1 and the existing native synchronizer adapter
with SYNC_NATIVE=ON in a separate overlay. Keep UNIVERSE_BUFFER_MATRIX=OFF
for both crop builds. The native crop host loads the same three component
classes into one Agnocast-only single-threaded executor, using the launch
file's common bounds, frames and remappings. The normal ROS host uses its
standard component container. Native synchronization and the sink use the
bundled mixed-capable CIE, with cloud topics on Agnocast and metadata and
TF on ROS. The sink materializes a local CPU payload before timestamping
callback entry, matching the copying RMW sink. The seven native cloud
routes must each report an actual reader and writer from the kernel graph
with bridges disabled. The fixture checks the transformed bytes, group
membership, acquisition stamps, metadata and recovery as in the preceding
experiment. This measures the deployed stacks, including executor costs.

Reproduce on the laptop with the preceding milestone installed:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  export ENABLE_AGNOCAST=1 CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21
  colcon build --base-paths src/universe_crop_benchmark src/universe_sync_benchmark \
    --build-base build/universe-pipeline-native/obj --install-base build/universe-pipeline-native/install \
    --executor sequential --cmake-args -DSYNC_NATIVE=ON -DUNIVERSE_BUFFER_MATRIX=OFF \
    -DAUTOWARE_ENABLE_AGNOCAST_HOST_VIEW=ON -DBUILD_TESTING=OFF \
    "-DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15" \
    -DCMAKE_BUILD_TYPE=Release "-DCMAKE_CXX_FLAGS_RELEASE=-O1 -DNDEBUG"'
```

Rebuild the stock fixture from the same checkout with colcon and its existing
stock cache. A direct CMake install during diagnosis replaced the generated
package.dsv and removed the library-path hook. In that state an older
synchronizer library was selected and native endpoint discovery failed.
Restoring both hooks with colcon fixed discovery. Exclude those setup
attempts from timing. For reuse, preserve the colcon-generated environment
with the following commands.

```bash
experiments/buffer/run-lyrical.sh bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  export ENABLE_AGNOCAST=0
  colcon build --base-paths src/universe_sync_benchmark \
    --build-base build/universe-pipeline/obj --install-base build/universe-pipeline/install \
    --executor sequential'
bash experiments/rmw-agnocast/bench-native-graph.sh build/universe-pipeline-native/pairs
bash experiments/rmw-agnocast/bench-native-graph.sh build/universe-pipeline-native/pairs/confirmation confirmation
python3 experiments/rmw-agnocast/summarize-native-graph.py build/universe-pipeline-native/pairs
```

For the native executor A/B, set SYNC_EXTENDED=1, SYNC_TOP_JITTER=1,
SYNC_SLOW_SINK=1, SYNC_AUDIT=1 and BUFFER_RUNTIME_ONLY=1. Run
`experiments/buffer/run-lyrical.sh timeout -k 5 65 bash experiments/rmw-agnocast/run-pipeline.sh native`
once with SYNC_SHORT_WAIT unset and again with SYNC_SHORT_WAIT=1. Only the
bundled mixed CIE's constructor wait changes (50 or 1 ms, in the native
synchronizer and sink). The sensor offsets, matcher timeout, crop executor,
queue depth and slow callback are identical.

The native default-wait run with working native discovery reproduced a
semantic difference at group 2. Its left/right-stamped output contained
49,152 points, a full three-sensor cloud, even though the 50 ms top
publication was outside the 40 ms matching window. This fails the
configured-timeout expectation. The native nominal run passed with the
same default. With a 1 ms wait, the matched overload run passed the
membership checks. Mixed CIE groups invoke an Agnocast timed wait before
servicing a ROS callback; both the synchronizer and sink emitted the mixed
group warning. This A/B identifies sensitivity to the native executor
configuration. It does not isolate the precise timer dispatch time.

The separate 1 ms audit observed 260 retained synchronizer inputs. The
per-thread conversion audit saw 258 expired views at its own teardown;
the final native owner audit saw 260 of 260 released. Keep both counters
and their observation points in the record. The RMW comparison uses the
stock executor throughout. With slow callbacks, compare usable pairs and
maximum age together: earlier recovery can follow more aggressive loss.

All 26 measured launches passed their respective checks. Six alternating
nominal launches per primary implementation supplied 60 post-warm-up
complete-cloud samples each. Cyclone DDS, Zenoh and native default-wait
nominal controls contributed two launches per mode. Under overload both
timed 1 ms native runs delivered 57 matched pairs, with 96 clouds and 72
metadata records. Both stock RMW runs delivered 123 pairs, with 123 clouds
and 130 metadata records. All implementations paired the last 12 groups.
The [comparison table and per-launch measurements](../rmw-agnocast/README.md#native-agnocast-on-the-full-three-lidar-processing-graph)
record the engineering milestone and resource ranges.

### 2026-11-22 — Two downstream region filters on the synchronized cloud

Extended the five-process, three-LiDAR Universe graph with two separate
Universe CropBoxFilterComponent executables in the base_link frame. Both
subscribe to the entire synchronized /output, alongside the original sink,
and publish /region/near and /region/far. Each executable scans every point.
The synthetic regions keep X in [12000,18000) and [16000,23000) respectively.
These ranges are chosen to verify different overlapping subsets of the test
coordinates. They do not represent production vehicle distances. The sink
compares each region, in order, against the independently filtered bytes of
the already verified synchronized cloud. It checks frame, stamp, fields, row
stride, point count, and delivery of both outputs for every acquisition.
The end-to-end measurement is the later of the two region callback entry
times measured against the oldest contributing acquisition stamp. Data
validation runs after collection. The one verifier consumes three cloud
streams and metadata; its scheduling and receiver copies are included.

Reuse the preceding milestone's Lyrical overlays and Agnocast module. Rebuild
only the verification package, using each overlay's cached colcon configuration.

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  for ws in universe-pipeline universe-pipeline-native; do
    if [[ $ws == universe-pipeline-native ]]; then export ENABLE_AGNOCAST=1; else export ENABLE_AGNOCAST=0; fi
    colcon build --base-paths src/universe_sync_benchmark --build-base "build/$ws/obj" \
      --install-base "build/$ws/install" --executor sequential
  done'
mkdir -p build/universe-pipeline-regions
out=build/universe-pipeline-regions/pairs
bash experiments/rmw-agnocast/bench-native-graph.sh "$out" regions
bash experiments/rmw-agnocast/bench-native-graph.sh "$out/double-rate" regions-fast
python3 experiments/rmw-agnocast/summarize-regions.py "$out"
```

Use the native mixed-executor wait of 1 ms established by the preceding
native comparison. Native discovery must see one writer and three readers
on /output and one reader and writer on each region topic. Ordinary ROS
and native use the same crop implementations. The timed runner reverses
order, checks actual source cadence, and runs a single graph per 512 MiB
scope with swap disabled and host memory monitoring. Keep all cloud and
metadata streams local and the bridge off. The 20/20/10 Hz condition changes
only the inter-acquisition interval from 100 to 50 ms. Jitter is tested
separately at 10/10/5 Hz, using the previous 15/50 ms top release pattern.

All 48 timed launches passed, verifying 1,200 fused clouds and metadata
records plus 2,016 filtered outputs. The joint region completion stock/native
median / p95 ratio was 1.01× / 0.92× at 10 Hz and 1.01× / 0.90× at 20 Hz.
Peak scope memory across the timed runs was 471.3 MiB and minimum host
MemAvailable was 9,408 MiB. [Per-middleware results](../rmw-agnocast/README.md#two-region-filters-downstream-of-three-lidar-synchronization).

## 2026-11-22 — Overloading one downstream region crop

Can one slow region consumer delay the other or stop upstream fusion? Reuse
the preceding seven-process local graph, with left/right/top at 20/20/10 Hz,
32 acquisition groups per launch, 32,768 points per input and the 40 ms
synchronizer timeout. Build both the ordinary ROS and native Agnocast
versions. Keep the native mixed executor's 1 ms wait and disable bridges.

The launch sets BENCH_STALL_THIS_CROP only in the near region process for
the impaired condition. A build-directory copy of the Universe crop sleeps
150 ms inside each of its fifth through tenth filter callbacks and logs
the beginning and end using the same ROS system clock as the source.
This occupies the callback worker while using little CPU. The far crop,
synchronizer and shared verification process keep running. Both conditions
use identical binaries. The verifier matches each returned region by source
stamp and checks every selected point against the fused payload. It requires
all fused clouds, metadata and far outputs, and the first four and final six
near outputs. Missing intermediate near stamps are recorded individually.

From the preceding colcon milestone, with the matching host kernel module
loaded, rebuild the two benchmark packages in each existing overlay:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  for ws in universe-pipeline universe-pipeline-native; do
    if [[ $ws == universe-pipeline-native ]]; then export ENABLE_AGNOCAST=1; else export ENABLE_AGNOCAST=0; fi
    colcon build --base-paths src/universe_sync_benchmark src/universe_crop_benchmark \
      --build-base "build/$ws/obj" --install-base "build/$ws/install" --executor sequential
  done'
mkdir -p build/universe-isolation
out=build/universe-isolation/pairs
bash experiments/rmw-agnocast/bench-native-graph.sh "$out" isolation
bash experiments/rmw-agnocast/bench-native-graph.sh "$out-repeat" isolation-repeat
cp "$out-repeat"/*.log "$out/"
python3 experiments/rmw-agnocast/summarize-isolation.py "$out"
```

The result directory must be fresh. Each paired launch changes only the
near stall, alternating order between rounds. For each impaired run, select
complete acquisitions whose source timestamps fall inside its measured
stall interval. Use those same sequence numbers from the paired healthy
launch to calculate the far branch's median and nearest-rank p95. This
selection includes slow arrivals even if they arrive after the stall ends.
The summary also reports the timed-out two-sensor acquisitions separately.
Recovery is the time from the final sleep ending to the first subsequent
near delivery after which all observed near deliveries are under 100 ms
old. Source timestamps identify losses independently of this freshness metric.

All 40 timed launches passed, as did a separate stock regression launch
at 20/20/10 Hz with the previous 24-group fixture. The first four pairs
put the impaired rmw_agnocast far p95 at 7.82 ms. Four additional pairs
with the same settings put the pooled estimate at 7.10 ms. The original
fourth impaired run was slow before, during and after the near stall.
All eight native and eight rmw_agnocast impaired runs reproduced their
respective near delivery patterns. Peak runtime scope memory was 444.9 MiB,
minimum runtime host MemAvailable was 9,188 MiB and the sequential colcon
builds reported at least 8,144 MiB available. See the
[comparison and interpretation](../rmw-agnocast/README.md#isolation-of-the-healthy-crop-when-its-sibling-stalls).

## 2026-11-22 — Fresh observations during CPU-busy and sleeping crop callbacks

Investigate whether the extra two near-region losses cost a consumer fresh
observations. Reanalyse the preceding 40 launches and run a separate
paired experiment on the same laptop, Lyrical overlays, kernel module and
seven-process graph. Select the same six near callbacks for 150 ms of work
each. With BENCH_BUSY_NEAR set, their benchmark-only hook repeatedly reads
the steady clock until each wall-time deadline. Measure thread CPU time
around each interval with CLOCK_THREAD_CPUTIME_ID. Ordinary control runs
leave the stall hook inactive. The scheduler can use all normally available
cores. This models a worker consuming one core, without forcing it to share
a core with the far branch. The Universe source snapshot is unchanged.

The verifier is the consumer. It accepts both complete and partial fused
groups. There is no detector or tracker deadline configured for these
synthetic region topics. Use 100 ms as an illustrative budget shared with
the previous recovery check. At each arrival, infer callback time from
source stamp plus logged age. A fresh delivery has age at most the budget.
Measure the longest interval between consecutive fresh deliveries spanning
any part of the stall, including the flanking deliveries. Separately, at
each instant the latest available observation is the newest acquisition
stamp received so far. Its age increases between arrivals. Integrate the
time that age exceeds the budget over the measured stall and record the
maximum just before an arrival or at stall end. Missing outputs never
refresh this clock. Align each control window to its own first acquisition.

Repeat the preceding journal entry's guarded colcon build command with
`--base-paths src/universe_crop_benchmark` in both cached overlays. The
existing source, sink, launch and synchronizer binaries need no changes.
With LYRICAL_ROOT exported as above, run:

```bash
report=experiments/rmw-agnocast
out=build/universe-isolation/busy
BENCH_BUSY_NEAR=1 bash "$report/bench-native-graph.sh" "$out" isolation
python3 "$report/summarize-isolation.py" "$out" --busy --freshness-ms 100
python3 "$report/summarize-isolation.py" "$report/pipeline-isolation-results" --freshness-ms 100
```

The runner alternates condition order and uses a fresh bounded scope per
launch. Each impaired run must contain six thread CPU readings. The
analyzer retains the previous route, payload verification marker, cadence
and shutdown checks. To evaluate a different downstream budget, supply it
in milliseconds. Each gap measurement requires a qualifying delivery on
both sides of the interval.

Both stock and native crop builds passed sequentially with at least 9,229 MiB
host memory available. All 24 runtime launches passed. Peak scope memory was
487.6 MiB under the 512 MiB limit, and minimum host MemAvailable was
8,410 MiB. Both impaired Agnocast stacks went about 915 ms between fresh
near arrivals, and the far branch received every expected cloud. Replaying
the archived sleep logs with the original analyzer arguments reproduced
the original summary exactly. A synthetic out-of-order arrival check
confirmed that an older arrival does not reset the latest observation age.
[CPU and freshness results](../rmw-agnocast/README.md#freshness-of-the-near-region-under-overload).

## 2026-11-22 — Replay near-cloud losses through Universe Euclidean clustering

Determine whether the extra near-cloud losses can change which objects
a real perception consumer detects. Build the unmodified EuclideanClusterNode,
EuclideanCluster and conversion sources from autoware_euclidean_cluster.
The small colcon package uses the same utility header layout as the crop
benchmark. It builds only this component from the perception package.
The node uses its production YAML (2D, tolerance 0.7 m, 10–1000 points
per cluster), subscribes to PointCloud2 and publishes DetectedObjectsWithFeature.
Use the source message packages from this checkout with the existing Lyrical
underlay. Run the builds sequentially under the laptop memory guard:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  colcon build --base-paths src/core/autoware_msgs/autoware_perception_msgs \
    src/universe/external/tier4_autoware_msgs/tier4_perception_msgs \
    --executor sequential --build-base build/perception-replay/obj \
    --install-base build/perception-replay/install --cmake-args -DBUILD_TESTING=OFF \
    -DCMAKE_CXX_STANDARD=17 -DCMAKE_POLICY_VERSION_MINIMUM=3.5'
experiments/buffer/run-lyrical.sh bash -ec '
  source build/perception-replay/install/local_setup.bash
  export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21
  colcon build --base-paths src/universe_detection_replay --executor sequential \
    --build-base build/perception-replay/obj --install-base build/perception-replay/install \
    --cmake-args -DCMAKE_BUILD_TYPE=Release \
    "-DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15" \
    "-DCMAKE_CXX_FLAGS_RELEASE=-O1 -DNDEBUG"'
BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 180 \
  bash experiments/rmw-agnocast/run-cluster-replay.sh
```

For each of 32 acquisitions, generate a persistent 12-point landmark and
12-point targets visible for three consecutive acquisitions. Sweep all
30 possible target onsets in the same scene. Targets are separated by
4 m. Replay only the acquisitions each near branch delivered, in recorded
arrival order. Every input retains its recorded stamp. Wait for each output
and verify its header, complete list of centroids and feature-cloud sizes.
All replays use Cyclone DDS to reach the same node. Delivery differences
come from the previously measured native, RMW, Cyclone and Zenoh traces.
There is no additional queue overflow during replay. The on-time estimate
uses recorded input arrival minus the target's first acquisition stamp and
excludes cluster computation and output transport. It is an upper bound
on the number of detections available within 100 ms in a live graph.

Both build steps passed, with at least 8,718 MiB host memory available.
All 64 traces and 1,816 inputs passed twice with identical per-trace results.
The 32 controls detected every target. With the near branch impaired, native
alone detected onset 9, while the three ordinary-ROS paths alone detected
onsets 13 and 14. All four missed onset 15. Exactly 13 of 30 targets had
a cluster supported by an input arriving within 100 ms of appearance for
every impaired trace. This replay establishes a geometric detection effect.
Tracking identity, motion prediction and live scheduling remain open.
[Per-trace results](../rmw-agnocast/cluster-replay-results.txt).

## 2026-11-22 — Track identity and confirmation after near-branch losses

Use the production Universe multi-object tracker to follow the cluster replay
one stage further. Start with the preceding Lyrical perception and Agnocast
overlays. Build the local message/utility dependencies and muSSP, then the
full tracker executable with ordinary ROS endpoints. The previous detector
was stateless. Here every trace starts a separate tracker process and
retains its state from acquisition 0 through 31.

The first muSSP compile failed to find the C++ standard header vector.
Its CMake clears CMAKE_CXX_FLAGS and discards Clang's GCC installation hint.
Build that dependency with GCC. Clang 21 rejected the geometry utility's
GCC-only diagnostic pragma under -Werror; allow unknown warning options
to remain warnings in this colcon experiment. The tracker then failed on
Boost hash lookup and deprecated TF headers. Apply the Boost include and
odometry TF changes from the main worktree's 019919f2, and select the
installed .hpp TF buffer/listener headers where .h wrappers emit errors.
The script builds a copy so the Universe source subtree stays pristine.

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-track-replay.sh
BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh \
  bash experiments/rmw-agnocast/run-track-replay.sh
```

The fixture runs the preceding Euclidean cluster node on all 32 source
scenes. It fits the measured rectangular XY extent of each planar cluster,
supplies a 0.1 m height, and preserves its label and centroid. This fixture
adapts cluster features to polygon-shaped DetectedObjects. Use a static
identity map-to-base_link transform and the tracker's shipped lidar_clustering
channel and association matrix. The other eleven inputs are disabled.
Prediction and confidence checks use the stock measurement-triggered
configuration. The sink reads confirmed TrackedObjects. A second stationary
landmark at y = 8.1 m has detections at groups 0–3, 9–11 and 25–31 to
exercise identity after occlusion. This visibility pattern deliberately
probes the observations only native retained. The original persistent
landmark and all 30 transient windows supply independent comparisons.

For each trace, shift the acquisition and arrival timestamps together to the
current epoch. Release detections in observed arrival order on local Cyclone
DDS, waiting for each matching tracker output before the next release.
Record any scheduling slip, first confirmed receipt relative to first
acquisition, UUID continuity and longest interval between outputs containing
the persistent landmark. These measurements include tracker processing and
replay transport. Cluster execution is outside the timed region. All paths
use the same tracker binary and replay transport.

Two runtime issues surfaced before the comparison. On the healthy trace,
checked libstdc++ aborted inside muSSP's topologicalSort_counter_order.
The backtrace passed through PolarAssociation::assign. The traversal recognizes
a missing parent on function entry but indexed the visited vector at that
parent before recursing. Check for the missing parent at the lookup as well;
keep the current vertex in the ordering. Rebuilding the solver copy with
this guard allowed the same healthy trace to finish with bounds checks active.

The healthy tracker then published two UUIDs at the same persistent landmark.
InputStream::getObjectsOlderThan exports through an inclusive timestamp but
only removed entries strictly older than that timestamp. An entry at the
boundary could be processed again with its old association. The baseline
published duplicates in the healthy, native-stalled and RMW-stalled controls.
Changing removal to use the same inclusive boundary eliminated those duplicate
outputs in the three matched runs. The baseline already includes the solver
fix. Use REPLAY_CONSUME_STAMP=0 for its build and the default for the corrected
comparison. The local correction has been exercised on a single ordered
channel. For the related upstream implementation see the
[AWF input manager](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_multi_object_tracker/src/processor/input_manager.cpp).
Neither fix changes rmw_agnocast or the Bazel tree.

The corrected 4 m scene ran all 64 archived traces (1,816 matched tracker
outputs). Every trace retained one UUID on the continuously visible landmark
from initial confirmation through group 31. Every trace reacquired the
long-occluded landmark with a new UUID at or after group 25. Native stalled
traces put confirmed tracks at 25 transient positions, versus 23 for the
other three stacks; all four reached 12 within 100 ms. At this spacing,
UUIDs sometimes moved between different target positions, including in the
healthy control. Consequently these figures describe coverage of positions.

Repeat trial 1 at 8 m spacing to separate association from delivery. The
coordinate change translates each cluster-derived detection along X, keeping
the measured shape. All five replays had zero UUIDs shared across positions.
Native reached 25 of 30 distinct targets, the other impaired inputs 21,
and the healthy control 30. These counts match the number of visibility
windows with at least two delivered detections. Maximum release slip in
the full 4 m matrix was 7.63 ms; the 100 ms measure includes replay slip.
The full tracker build had at least 2,886 MiB host memory available.
The full matrix had at least 4,937 MiB available under the runtime guard.

Use the existing exported Lyrical root and run the following controls
sequentially. The trace arguments select the inputs independently of the
tracker's shared Cyclone DDS runtime.

```bash
r=experiments/rmw-agnocast
export BUFFER_RUNTIME_ONLY=1 REPLAY_TARGET_SPACING_M=8
for group in 18 20 22 24 25; do
  REPLAY_RETURN_GROUP=$group experiments/buffer/run-lyrical.sh bash "$r/run-track-replay.sh" \
    "$r"/pipeline-busy-results/1-{stock-healthy,stock-slow-near,native-slow-near}.log
done
for hide in 0 1; do
  REPLAY_RETURN_GROUP=18 REPLAY_HIDE_GLIMPSE=$hide experiments/buffer/run-lyrical.sh \
    bash "$r/run-track-replay.sh" "$r"/pipeline-{busy,isolation}-results/2-{stock,native}-slow-near.log
done
```

For groups 20, 22 and 24, hiding the glimpse also changed native's UUID,
while rmw_agnocast reacquired with a new UUID in both scenes. Repeat the
second command with REPLAY_RETURN_GROUP=20 for the matched group-20
confirmation on trial 2 from each stall workload. At group 18 native kept
the ID even with the glimpse hidden. Thus the schedule difference alone
can affect identity at some return times. The causal observation benefit
was reproduced at group 20 on both workloads. The continuously visible
landmark remained confirmed throughout each run after its initial
confirmation. See the [comparison and archived evidence](../rmw-agnocast/README.md#delayed-observations-and-multi-object-track-identity).

## 2026-11-22 — Near reader history depth and track identity

Test whether retaining more queued clouds on the near branch recovers the
established track in the preceding group-20 occlusion replay. The production
crop normally uses max_queue_size for both its input and output. To isolate
the reader, build a second source file (filter.cpp) into the benchmark's
existing non-Buffer-matrix build copy. Only the near process has
BENCH_STALL_THIS_CROP. When BENCH_NEAR_DEPTH is also set, the ordinary
point-cloud subscription requests KEEP_LAST depth 5, 8 or 16. The near
publisher still requests 5. Each log records both settings. The fusion
publisher, far branch, tracker and middleware implementations are unchanged.

Repeat the preceding guarded crop build, using its cached configurations:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  for ws in universe-pipeline universe-pipeline-native; do
    if [[ $ws == universe-pipeline-native ]]; then export ENABLE_AGNOCAST=1; else export ENABLE_AGNOCAST=0; fi
    colcon build --base-paths src/universe_crop_benchmark --build-base "build/$ws/obj" \
      --install-base "build/$ws/install" --executor sequential
  done'
mkdir -p build/universe-depth
out=build/universe-depth/pairs
r=experiments/rmw-agnocast
bash "$r/bench-native-graph.sh" "$out" depth
REPLAY_TARGET_SPACING_M=8 REPLAY_RETURN_GROUP=20 BUFFER_RUNTIME_ONLY=1 \
  experiments/buffer/run-lyrical.sh bash "$r/run-track-replay.sh" "$out"/depth-*/*.log > "$out/tracker.log"
rg '^trace=' "$out/tracker.log" > "$out/tracker.txt"
python3 "$r/summarize-depth.py" "$out"
```

Use a fresh output directory, with the preceding corrected tracker installed.
All four transports get the same six 150 ms CPU-busy near callbacks, at
20/20/10 Hz. Run one graph at a time, inverting middleware and depth order
in round two. Use the wider transient-target spacing, fixed acquisition and
arrival offsets, and the three-frame glimpse at 9–11. Temporal outcomes are
specific to this visibility window. Near maximum delivered age measures age
on receipt. Peak latest-observation age measures the age a consumer sees
between receipts. The fresh gap uses a 100 ms budget. Far latency covers
complete acquisitions made while the near callback was impaired.

Across both rounds, rmw_agnocast, Cyclone DDS and Zenoh delivered 24, 27
and 32 of 32 near clouds at depths 5, 8 and 16 respectively. They retained
zero, two (9 and 11), and three glimpse observations. Tracker replay lost
the returning object's UUID only at depth 5. Native delivered 26/32 and
retained all three glimpses and the UUID at every requested depth. At depth
8 native and rmw_agnocast both confirmed 25/30 transient targets, but
native missed targets 12–16 and rmw_agnocast missed 8 and 10–13.

To isolate the effect of seeing the returning object during the glimpse,
repeat the six rmw_agnocast replays with only that object's detections
removed from groups 9–11:

```bash
REPLAY_HIDE_GLIMPSE=1 REPLAY_TARGET_SPACING_M=8 REPLAY_RETURN_GROUP=20 BUFFER_RUNTIME_ONLY=1 \
  experiments/buffer/run-lyrical.sh bash "$r/run-track-replay.sh" "$out"/depth-*/*-stock-slow-near.log > "$out/hidden.log"
rg '^trace=' "$out/hidden.log" > "$out/hidden.txt"
```

All six controls assigned a new UUID after return, including the two
depth-16 runs with complete cloud delivery. Retaining observations during
this visibility window explains the identity recovery in this fixture.
The oldest delivered near cloud on rmw_agnocast rose from 407–408 ms to
556–557 ms and then 655–656 ms. All 24 replays confirmed 12/30 transient
targets within 100 ms. Depth 8 was the smallest tested setting to preserve
identity. Depth 16 recovered the entire bounded burst. Neither improved
timely confirmation. Each far branch delivered all 32 groups. Maximum
measured graph memory was 485.7 MiB and minimum available host memory
during the graph matrix was 3737 MiB.

[Per-run transport and tracker measurements](../rmw-agnocast/pipeline-depth-results/summary.txt)
and [hidden-glimpse controls](../rmw-agnocast/pipeline-depth-results/hidden.txt).

## 2026-11-22 — Rejecting stale near-crop inputs at depth 8

Keep the three-LiDAR CPU overload, reader depth 8, writer depth 5, and
100 ms freshness budget from the preceding experiment. Compare processing
every callback with dropping clouds whose acquisition stamp is already
more than 100 ms old at callback entry. Both policies sample age at the
same point. Both run the six 150 ms busy intervals on near callbacks 5–10,
including rejected callbacks, before invoking the real filter or returning.
This placement models unavoidable interference on the callback thread.
It avoids crediting the policy with eliminating the injected overload.
An input that was fresh when admitted can still leave the crop stale.

Repeat the two guarded sequential colcon builds above. With the same
Lyrical root and overlays, run:

```bash
r=experiments/rmw-agnocast
out=build/universe-freshness
bash "$r/bench-native-graph.sh" "$out" freshness
REPLAY_TARGET_SPACING_M=8 REPLAY_RETURN_GROUP=20 BUFFER_RUNTIME_ONLY=1 \
  experiments/buffer/run-lyrical.sh bash "$r/run-track-replay.sh" "$out"/*/*.log > "$out/tracker.log" 2>&1
rg '^trace=' "$out/tracker.log" > "$out/tracker.txt"
python3 "$r/summarize-freshness.py" "$out"
```

Run both orders serially. Recovery is elapsed wall time from the end of the
sixth busy interval to the first received near cloud aged at most 100 ms.
The fixture checks fused clouds, metadata, and far-branch payloads. Replay
uses the same tracker and timed releases for each recorded graph trace.
The summary also cross-checks explicit discards against the missing input
stamps to distinguish application drops from queue loss.

All 16 graphs passed. All 512 fused cloud/metadata pairs and 512 far
outputs were present. Near-thread busy CPU totaled 898.7–899.9 ms per
graph. The guard recorded up to 492.2 MiB for a graph, with at least
3034 MiB available on the host during graph runs and 3046 MiB during builds.

On rmw_agnocast the first fresh delivery came 2.27–2.33 ms after the end of
the stall with keep and 1.10–1.15 ms with reject. Oldest received age fell
from 555 ms to 153 ms, while delivered near frames fell from 27 to 16.
Native fell from 26 to 16, Cyclone DDS and Zenoh from 27 to 16. In every
transport transient confirmations fell from 25 to 14 out of 30. Timely
confirmations stayed at 12. Reject missed all transient onsets 4–19.

The returning object retained its UUID in all 16 replays. Under rejection
there were no delivered inputs from groups 5–20, including the glimpse.
This differs from hiding the object in otherwise delivered inputs in the
preceding experiment. UUID continuity across that silence is compatible
with a long interval between tracker outputs. For the continuously visible
landmark on rmw_agnocast the largest gap between reported observations rose
from 161 ms to 751 ms. This replay does not establish tracker-internal
lifecycle behavior under other inputs.

Keep the depth-8 backlog policy for this fixture. The paired reduction in
recovery time buys no additional timely confirmations. A subsequent
executor-isolation experiment should distinguish competing callbacks from
work that must execute on the cloud callback's own thread.

[Per-run metrics and missed targets](../rmw-agnocast/pipeline-freshness-results/summary.txt) ·
[Tracker timing and identities](../rmw-agnocast/pipeline-freshness-results/tracker.txt).

## 2026-11-22 — Competing callback on the three-LiDAR near crop

Run the depth-8 near crop on the same 20/20/10 Hz graph with an independent
timer in a separate mutually exclusive callback group. Create the timer and
group before spin, keep both alive with the subscription, and arm the 5 ms
timer after the fifth near callback enters. Its first armed invocation burns
900 ms of wall time once. It logs its actual thread CPU time and the start
and end of the window. The crop logs each subscription callback entry. This
single contiguous interval models another task occupying the executor.
It differs from the previous six delays inside the cloud callback. Keep
the queued inputs in both conditions.

For ordinary ROS endpoints compare the stock single-threaded crop with the
same component in the pinned Agnocast library's mixed-capable CIE. Change
only the near executable, leaving the far branch and upstream executors
alone. Include native Agnocast using its existing Agnocast-only CIE as a
reference. Build both cached overlays sequentially under the memory guard:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  for ws in universe-pipeline universe-pipeline-native; do
    if [[ $ws == universe-pipeline-native ]]; then export ENABLE_AGNOCAST=1; else export ENABLE_AGNOCAST=0; fi
    colcon build --base-paths src/universe_crop_benchmark src/universe_sync_benchmark \
      --build-base "build/$ws/obj" --install-base "build/$ws/install" --executor sequential
  done'
r=experiments/rmw-agnocast
out=build/universe-competitor
bash "$r/bench-native-graph.sh" "$out" competitor
REPLAY_TARGET_SPACING_M=8 REPLAY_RETURN_GROUP=20 BUFFER_RUNTIME_ONLY=1 \
  experiments/buffer/run-lyrical.sh bash "$r/run-track-replay.sh" "$out"/*/*.log > "$out/tracker.log" 2>&1
rg '^trace=' "$out/tracker.log" > "$out/tracker.txt"
python3 "$r/summarize-competitor.py" "$out"
```

Lyrical's rclcpp timer function traits rejected a mutable lambda during the
initial build. Give the timer a const-callable closure and put its one-shot
flag in captured storage. The timer callback group's mutual exclusion
serializes access to that flag. An atomic counter connects the two groups.

As an attribution control, the ordinary ROS build also registers the same
crop in stock rclcpp MultiThreadedExecutor with exactly two workers. Run
the commands above again with out=build/universe-workers and pass workers
as the graph runner's second argument. This runs two new single/two-worker
pairs on rmw_agnocast, reversing order in the second pair. Each graph
uses the same timer, callback groups, source rates, queue and verification.

All 18 live graphs delivered the full 32 fused cloud/metadata pairs and all
32 far outputs. The competing timer consumed 899.5–900.0 ms of thread CPU.
All eight single-threaded runs had zero near callback entries inside the
busy interval and delivered 22/32 near outputs. The tracker confirmed 20/30
transient targets, 13/30 within 100 ms, and assigned a new UUID on return.
All ten concurrent runs recorded 18 near callback entries during the interval,
delivered 32/32 and kept the returning UUID. Tracker replay confirmed 30/30
within 100 ms. Maximum graph scope peak was 474.6 MiB, and minimum available
host memory during the graphs was 8369 MiB.

Across the four paired single-threaded rmw_agnocast runs, near receipt-age
p95 was 304.34–308.59 ms. With the bundled CIE it was 42.23–42.52 ms,
and with two rclcpp workers 42.47–43.10 ms. Within the mixed full/partial
fixture, the partial groups include a 40 ms collector timeout. Two workers
were sufficient on this laptop with one independent busy callback. This
leaves open the behavior under multiple runnable callbacks, CPU contention,
and competing work that holds a lock required by the hot path.

The graph runner was edited while the first invocation was finishing. Bash
reported a trailing parse error after writing all 14 complete graph logs.
Validated every recorded graph independently, checked the final runner with
bash -n, and ran tracker replay on all 14 traces. The separate four-graph
worker invocation and its tracker replays completed end to end.

[Executor matrix](../rmw-agnocast/pipeline-competitor-results/summary.txt) ·
[Two-worker control](../rmw-agnocast/pipeline-workers-results/summary.txt).

## 2026-11-22 — Saturating two executor workers on the near crop

Use the same three-LiDAR graph, depth-8 reader, and paced tracker fixture
as the preceding competing-callback test. Give each of two 5 ms timers its
own mutually exclusive group and one 900 ms busy invocation after the fifth
cloud callback. The two ordinary executor configurations use exactly two
or three workers. The bundled CIE assigns a worker per callback group.
Native uses its existing Agnocast-only CIE. No priority tuning was applied.
Compare rmw_agnocast, Cyclone DDS and Zenoh in both run orders.

Use the preceding two-overlay build recipe (crop and sync packages).
Check lscpu -e=CPU,CORE,SOCKET and select three allowed logical CPUs on
distinct physical cores. Apply the mask only to the near crop at launch.
Both timer callbacks report their effective masks. Upstream nodes and the
far reference keep their ordinary placement. A first launch inherited
the Agnocast heap hook in taskset, then initialized it again after exec
in the crop and failed process registration. Set the preload only on the
final crop executable. Rerun the entire matrix in a fresh output directory.

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export BENCH_NEAR_CPUS=2,3,4
r=experiments/rmw-agnocast
out=build/universe-saturation-paired
bash "$r/bench-native-graph.sh" "$out" saturation
REPLAY_TARGET_SPACING_M=8 REPLAY_RETURN_GROUP=20 BUFFER_RUNTIME_ONLY=1 \
  experiments/buffer/run-lyrical.sh bash "$r/run-track-replay.sh" "$out"/*/*.log > "$out/tracker.log" 2>&1
rg '^trace=' "$out/tracker.log" > "$out/tracker.txt"
python3 "$r/summarize-competitor.py" "$out"
```

Count cloud entries strictly inside the intersection of the two busy
windows. Require more than 800 ms of common time and identical three-CPU
masks on both timers in every run. Compare frame deliveries, near and far
receipt ages, longest gap between fresh near arrivals, transient-target
confirmations within 100 ms, and continuity of the returning object's UUID.

All 20 graphs passed, each with 32 fused cloud/metadata pairs and 32 far
outputs. The two busy windows overlapped for 896.2–900.0 ms, and both
timers reported CPUs 2,3,4 throughout the matrix. The CPU values measure
per-thread execution over wall-time bursts (852.4–900.0 ms each). The
highest graph scope peak was 493.5 MiB and minimum graph host headroom
was 5251 MiB. The heavier two-overlay build retained at least 6497 MiB.

With rmw_agnocast, two workers executed zero cloud callbacks during the
overlap, delivered 22/32 near clouds and had near receipt-age p95 of
305.43–306.60 ms. Three workers and bundled CIE both executed 18 callbacks
during the overlap, delivered 32/32, and had p95 of 42.84–43.00 ms and
42.15–44.90 ms respectively. The tracker confirmed 13/30 transient targets
within 100 ms for two workers and 30/30 for either concurrent configuration.
The returning UUID changed only with two workers. Cyclone DDS and Zenoh
had the same delivery and tracker counts. Native Agnocast CIE also delivered
32/32 and confirmed 30/30 on time. One Cyclone CIE run processed 17 cloud
callbacks strictly within the intersection while delivering all frames.

For this workload the third available worker explains the observed recovery.
Keep ordinary rclcpp pools as the baseline. CIE remains optional for
per-group scheduling. This experiment did not reserve cores, set thread
priorities or validate standalone CIE. The local selection decision and
upstream compatibility check are in the executor-selection section of the
rmw_agnocast README.

[Per-run measurements](../rmw-agnocast/pipeline-saturation-results/summary.txt) ·
[Tracker replays](../rmw-agnocast/pipeline-saturation-results/tracker.txt).

## 2026-11-22 — Local retained and copying PointCloud2 readers with a late DDS recorder

Qualify one live publisher, one ordinary CPU reader, one local reader retaining
a whole payload through an Agnocast host view, and an outbound DDS recorder.
Use the preceding Lyrical overlays, /dev/agnocast, heap hook and publisher
loan support. Add a fixture to agnocast_rmw_loan_probe. Its writer publishes
256 KiB clouds at 20 Hz with one UINT32 intensity field and a sequence-dependent
payload. Every callback checks the shape and all payload bytes. Compare the
producer's data address with the CPU and retained reader addresses for the
same sequence. Retain the first view through at least two recorder lifetimes
and verify its bytes again on each subsequent callback. All readers use a
single executor thread per process; this experiment does not inject CPU load.

A fixture-only environment flag instruments the existing host-cloud writer
deleter. It reports the sample stamp after destroying the shared vector and
freeing the host-cloud object. The publisher's loan/private-copy counters
and reader backend/address checks describe payload ownership at the native
edges. They do not count DDS serialization or storage-plugin copies.

Keep one writer and CPU reader alive. Start the existing outbound route bridge
after the baseline. Start four successive view readers. For each reader join,
stop, then restart an unhooked Cyclone recorder on /mirror while the producer
continues. A separate DDS observer measures callback latency in the same
20-frame window as each local reader. In the bag run, launch rosbag2 with
SQLite3 and zero recorder cache and deserialize every stored record, checking
its full payload, source timestamp and consecutive sequence number. Stop the
holder gracefully in odd cycles and send SIGKILL in even cycles. After 35
more CPU-reader frames check reclamation of the held sample, all old sample
stamps, outstanding payload count and publisher shared-mapping RSS.

Run builds and experiments sequentially. Use a fresh output directory and
run each Python invocation from the repository root:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-loadable.sh
BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout 180 bash -ec '
  source build/agnocast-lyrical/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  out=build/mixed-reader-reproduction
  mkdir "$out"
  r=experiments/rmw-agnocast/mixed-readers.py
  for mode in native cyclone; do python3 "$r" "$out/$mode" "$mode"; done
  /opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd > "$out/router.log" 2>&1 &
  router=$!
  trap "kill $router; wait $router || true" EXIT
  sleep 1
  python3 "$r" "$out/zenoh" zenoh
  kill "$router"
  wait "$router" || true
  trap - EXIT
  python3 "$r" "$out/mixed" rmw --bags'
```

The native, Cyclone and Zenoh controls use one producer and one reader at
the same rate and payload size. Native uses its typed message loan and
Agnocast-only single-threaded executor; the ROS references use the ordinary
CPU path with loaning disabled. These single-reader latency samples are
context for the mixed case, rather than matched native bridge trials.

Two independent disk-recording runs delivered 550/550 clouds each to the
always-on local CPU reader. The host-view payload addresses matched the
publisher's addresses for every received sequence; the default CPU reader
always had a distinct address. The writer reported 550 loans and zero
private payload copies in each run. All 16 SQLite bags contained consecutive
sequences within their recording intervals (204 + 206 stored clouds),
with verified source stamps and bytes. Gaps between recording intervals
are expected for this volatile route. First-run single-reader controls each
delivered 45/45; after five warmups their median/p95 in milliseconds were
native 0.050/0.062, Cyclone 0.433/0.576, Zenoh 0.305/0.389, rmw_agnocast
CPU reader 0.112/0.147 (repeat CPU baseline 0.103/0.118).

Across the 16 simultaneous 20-frame windows, pooled publication-to-callback
median/p95 were 0.107/0.137 ms for the local CPU copy, 0.088/0.121 ms for
the retained view, and 0.581/0.811 ms for the ordinary DDS timing observer.
Record time is taken at callback entry before verification. DDS observer
timing excludes SQLite persistence. Reference runs have a different graph
and native avoids the local CPU materialization.

All eight retained sample stamps were absent from publisher reclamation
events while held, then present after reader exit. Both graceful shutdown
and SIGKILL occurred four times. Every drain checkpoint found five live
payloads (the writer history depth) with zero old outstanding samples.
Publisher payload-mapping RSS at the four checkpoints was 3092 KiB in
trial one, and 3092, 3348, 3348, 3348 KiB in trial two. These count live
payloads and one mapping, not every allocation in the process. Minimum
available host memory in the two guarded disk runs was 5643 and 5613 MiB.

Repeated the same four-cycle test first with a DDS timing observer alone
(476/476 local), then added actual rosbag2 persistence. Raw logs, final
SQLite bag metadata and both disk trial summaries are archived. Full
generated bag files stay in the ignored build directory; the runner reads
each database back before reporting success. The experiment exercises
reader death while the publisher survives. Publisher or bridge failure,
dynamic component unloading and multiple hosts remain distinct cases.

[Trial one](../rmw-agnocast/mixed-reader-results/trial-1/summary.txt) ·
[Trial two](../rmw-agnocast/mixed-reader-results/trial-2/summary.txt).

## 2026-11-22 — Materializing non-CPU PointCloud2 input on the Agnocast host route

Lyrical's generated C++ byte buffer provides CPU vector access and an
explicit to_vector() operation. For a non-CPU implementation the latter
calls the backend's to_cpu() method. The host-cloud writer previously
rejected such inputs on both rmw_publish and rmw_publish_loaned_message.
This is a local transport decision. Lyrical release notes list Fast DDS
and Zenoh for Buffer-aware transport; the preceding Cyclone 4.1.5 results
document a failed non-CPU shmem publication even though CPU data works.

Use to_vector() when constructing a copied HostCloud. Retain the direct
move for loaned CPU storage already owned by the writer. For converted
buffers, check the resulting vector against the publisher's shared mapping.
If the backend returned private storage, copy into a shared vector and
verify ownership before handing the frame to another process. The writer
counts successful backend materializations and additional host copies
separately from the existing CPU publisher-loan/private-copy counters.
Ordinary readers receive CPU storage and an opted-in reader retains the
host view. The publisher uses the buffer interface without linking a CUDA
backend into rmw_agnocast or transmitting device descriptors.

Use the existing built Lyrical Buffer-matrix crop/endpoint from
build-universe-lyrical.sh, the GPU device, the Agnocast kernel module,
and the patched rclcpp/probe overlays. Run the guarded build once and
the six runtime cells sequentially in a fresh directory:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-loadable.sh
out=build/host-fallback-check
mkdir "$out"
for mode in mixed fixed; do
  for backend in cpu shmem cuda; do
    BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout 65 bash -ec '
      source build/agnocast-lyrical/install/local_setup.bash
      source build/rmw-agnocast/install/local_setup.bash
      source build/rmw-agnocast/load-install/local_setup.bash
      export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
      flags=(--host-cloud)
      if [[ $1 == fixed ]]; then flags=(--payload-scope); fi
      if [[ $2 != cpu ]]; then flags+=(--source-buffer "$2"); fi
      python3 src/universe_crop_benchmark/run_case.py "$1" "$3/$1-$2.csv" "${flags[@]}"' \
      bash "$mode" "$backend" "$out" > "$out/$mode-$backend.log" 2>&1 || exit 1
  done
done
```

Only the source receives the non-CPU backend selection. Each receiver
checks the crop result, including point bytes and order. The mixed row uses
ordinary publication and CPU consumers. The fixed row uses scoped publisher
loans and host-view subscribers on both edges. This checks fallback on the
first edge and normal CPU output on the second.

All six cases delivered 60/60 verified frames. Each CUDA and shmem source
reported 60 backend materializations and zero extra copies to relocate the
result into the shared pool. The scoped CPU controls reported 60 loans and
zero private payload copies on both edges. These counters exclude copies
made by a backend internally, CPU-reader materialization and crop processing.
The lowest available host memory in the final runtime matrix was 22202 MiB.
The experiment covers the optimized PointCloud2 route. Generic Buffer
messages, CUDA descriptor forwarding and compatibility in Cyclone's own
serialization path are separate work.
[Raw runs](../rmw-agnocast/host-fallback-results/).

## 2026-11-22 — Component load, unload, reload and shutdown with a blocked executor

Use the actual Universe CropBoxFilterComponent and its existing benchmark
package registration. Keep the writer, independent raw reader and independent
crop-output reader alive throughout each run. The stock Lyrical component
container uses ordinary LoadNode, UnloadNode and ListNodes services. For
rmw_agnocast these control services are delegated to Cyclone. Only /input
and /output are selected for Agnocast transport. Compare default notification,
per-call direct mixed wait, the separately scoped fixed wait, Cyclone DDS,
and Zenoh. Use the same ordinary CPU cloud representation at the application
interface, QoS, crop bounds and single-threaded container executor in each row.

Extend the endpoint fixture with a file-controlled publication limit. An
atomic rename advances the limit without introducing a DDS command that could
wake the crop. Each cloud contains 32,768 16-byte points, with a sequence in
the intensity field. The independent input and output readers validate all
point bytes against the fixture. The driver waits for endpoint discovery,
samples the container main thread's sleeping state and wait channel, publishes
one frame and waits for both readers before allowing any further data. It then
runs at 20 Hz and loads three successive instances on the same topics. Each
of two unloads must return success and remove the instance from the manager
and the ROS graph. Traffic continues through unload and reload. Check a
contiguous window after each load and an output-silent window after each
unload, allowing transitions around service completion. Finally stop input,
signal the still-loaded container, require clean exit within five seconds,
check graph cleanup and publish five more witness frames without crop output.

For the RMW rows the persistent writer samples the Agnocast kernel's topic
counts for the input best-effort/reliable routes and the output best-effort
route. This separately checks transport membership after reload, unload and
process shutdown. A best-effort RMW subscription listens on both reliability
routes in this prototype.

Only the scoped row uses lifecycle_container. It uses the same ROS component
manager and executor; a test ListNodes call after warmup starts a fixed wait
scope. The fixture stops and joins the helper before adding/removing a node
from the executor, and before teardown after spin returns. Each generation
must show a separate scope with actual native wakes and one stop interrupt.
This is an explicit lifecycle boundary. It does not make arbitrary timers,
DDS entities or subscriptions safe to mutate within a live fixed scope.

Using the same Lyrical root, Agnocast module and overlays as the preceding
Universe runs, build serially:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  bash experiments/rmw-agnocast/build-loadable.sh
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  colcon build --base-paths src/universe_crop_benchmark --build-base build/universe-pipeline/obj \
    --install-base build/universe-pipeline/install --executor sequential'
out=build/lifecycle-reproduction
mkdir "$out"
for mode in stock direct scoped cyclone zenoh; do
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 60 bash -ec '
    source build/agnocast-lyrical/install/local_setup.bash
    source build/rmw-agnocast/load-install/local_setup.bash
    source build/universe-sync/install/local_setup.bash
    source build/universe-pipeline/install/local_setup.bash
    export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
    if [[ $1 == zenoh ]]; then export RMW_IMPLEMENTATION=rmw_zenoh_cpp; fi
    python3 experiments/rmw-agnocast/dynamic-graph.py "$1" "$2/$1"' \
    bash "$mode" "$out" >"$out/$mode.txt" 2>&1 || exit 1
done
```

The driver starts its own Zenoh router for the Zenoh row. Repeat with a
fresh output directory and reversed mode order.

Both run orders passed in all five modes. In each of the ten runs the raw
witness received 78/78 unique frames in order, including five after container
exit. Each crop verifier received 59 frames, including the isolated frame 0
and every frame in the three steady windows (2–18, 27–43, 52–68). The crop
was intentionally absent for part of the stream. All six Agnocast runs
recorded native counts of 2/2/1 with the crop loaded and 1/1/0 after removal.
Each scoped run recorded three helper completions and one stop interrupt per
scope. Process shutdown measured 263.8–264.0 ms for the Agnocast modes,
263.8–263.9 ms for Cyclone and 113.5 ms in both Zenoh runs. These times
include the driver's process-exit observation interval. The lowest sampled
host MemAvailable was 19,926 MiB.

The normal manager with direct wait handled these live graph changes. Keep
that configuration in the Universe pilot. Fixed wait passed with manager
cooperation at each executor change. This fixture does not establish safety
for arbitrary graph mutation inside a fixed scope. The experiment covers
orderly unload and shutdown on one laptop with one writer. It does not
measure callback latency or recovery from a killed container.

[Run summaries, frame sequences and endpoint logs](../rmw-agnocast/pipeline-lifecycle-results/)

## 2026-11-22 — Restart the explicit outbound Cyclone bridge under live crop traffic

Determine whether restarting one failed relay restores an already recording
DDS reader while a standard Universe crop continues to process native local
traffic. Use the previous lifecycle overlay, kernel module and endpoint.
Keep one ordinary host-cloud writer (512 KiB PointCloud2 at 20 Hz), a direct
wait crop, its independent verifying sink, and a stock Cyclone SQLite bag
recorder alive for 150 frames. Mirror /input to /mirror with route_bridge.
Select SensorDataQoS and loopback discovery. Register both recording and
local endpoints before publication. At sequences 35 and 95 send SIGKILL to
the relay, observe twelve more frames, and spawn a fresh relay with identical
arguments. Compare against the same graph with an uninterrupted relay.
Repeat the pair in reverse order. The driver acts as the supervisor.

Share the existing host-cloud destruction callback between ordinary and
loaned publication to audit reclamation on the ordinary publisher path.
Enable stamp logging in the endpoint fixture and release logging only in the
writer. Correlate every live publication with its destruction stamp at six
checkpoints per run, including during both outages. The writer samples the
kernel's best-effort/reliable input reader counts and output writer count.
Validate every cropped point in the local sink. After recorder shutdown,
deserialize every SQLite record, compare all 32,768 points with the original
sequence-dependent pattern and compare its header stamp to the writer log.
Use the bag receive timestamp for recovery time, referenced to the driver's
wall clock immediately before spawning the new process. Reconstruct local
sink callback arrival time from the source stamp and sink latency. This
measures the interval between verified crop outputs at the sink.

Run from the colcon worktree with its exported Lyrical root, loaded Agnocast
module and existing Universe and loadable RMW overlays:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
  bash experiments/rmw-agnocast/build-loadable.sh
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  colcon build --base-paths src/universe_crop_benchmark --build-base build/universe-pipeline/obj \
    --install-base build/universe-pipeline/install --executor sequential'
out=build/reproduce-bridge
mkdir "$out"
for trial in healthy-1 restart-1 restart-2 healthy-2; do
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 55 bash -ec '
    source build/agnocast-lyrical/install/local_setup.bash
    source build/rmw-agnocast/load-install/local_setup.bash
    source build/universe-sync/install/local_setup.bash
    source build/universe-pipeline/install/local_setup.bash
    export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
    python3 experiments/rmw-agnocast/bridge-restart.py "$1" "$2"' \
    bash "${trial%-*}" "$out/$trial" >"$out/$trial.txt" 2>&1 || exit 1
done
```

Both restart trials reproduced the same two recording gaps, 35→49 and
95→109, losing 13 frames per kill. The unchanged recorder stored 124/150
frames per run. Both healthy controls stored all 150. Four relaunch-to-first-
record intervals were 98.674, 91.361, 99.247 and 97.546 ms after a deliberate
roughly 0.6 s outage. Verified local deliveries were 150/150 in all four
runs. Maximum local output intervals were 50.502 and 50.304 ms during the
two restart trials and 52.094 and 50.920 ms in the controls. Each input
reader count went from two to one during the outage and back to two, with
one local output writer throughout the checkpoints. All 24 checkpoints had
five recent live writer payloads and no older outstanding payload. Lowest
sampled host MemAvailable during runtime was 19,088 MiB.

A supervisor can restore this same-host outbound recording route by
restarting only the relay. This best-effort profile permits a recording gap.
The experiment exercises neither automatic failure detection nor the reverse
DDS-to-native direction. The comparison uses the same Cyclone recorder in
both rows to isolate the restart. The prior lifecycle matrix covers Zenoh.
Raw SQLite bags stay in the ignored build tree. Archived bag sequence and
receive timestamps, crop samples, writer release and route logs permit
independent inspection of all reported timing and count results.

[Per-run evidence](../rmw-agnocast/bridge-restart-results/)

## 2026-11-22 — Replace the only native writer on an inbound bridge

Keep the stock Cyclone writer and its independent stock Cyclone witness on
/mirror. Forward that topic to /input with the existing r2a route_bridge
and run an ordinary Universe crop with the direct blocking wait. Keep the
crop and its /output verifier alive through both relay deaths. Use the
outbound experiment's Lyrical overlays, memory guard, CPU point layout,
crop bounds, 20 Hz publisher and SensorDataQoS. The DDS witness checks
all raw point bytes. The local sink checks all surviving cropped bytes.

First stream frames 0–79. Kill the bridge after crop frame 30 and relaunch
after the DDS witness gets frame 42. Check for one gap, ordered unique
deliveries and recovery before the source pauses at 79. Measure relaunch
to first valid crop output from the driver's wall-clock time before spawning
the bridge to the sink callback time (source stamp plus sink latency).
Then kill the bridge while the source is paused, observe zero native writers,
and launch the identical route. Wait for one native writer on the best-effort
host-cloud input route and a new DDS subscription endpoint on /mirror.
Sample the crop main thread sleeping in poll three times. Release only frame
80. Require both witness and crop output before permitting frame 81. Hold
another 250 ms and check for extra outputs. Finish at sequence 99. The
healthy control follows the same publication schedule with one uninterrupted
bridge. Run both orders serially.

Inspect the native publisher count with the vendored topic_info.cpp ioctl
wrapper, independently of DDS graph expiry after SIGKILL. Its full package
CMake build failed at ament_target_dependencies on Lyrical. The single
translation unit used for this observation builds directly in the guarded
root with no ROS API dependency. No middleware or Universe change was
needed. On the first diagnostic run, a cross-process equality assertion on
Cyclone ingress message-info GID bytes failed despite a continuous writer
and correct deliveries. The three relay processes saw three different byte
strings. The final driver checks the DDS writer from the same live graph
observer before and after replacement and keeps the bridge logs for inspection.

Reproduce from the experimental worktree with the same overlays and loaded
kernel module as the preceding outbound experiment:

```bash
mkdir -p build/inbound
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh g++ -shared -fPIC \
  src/core/agnocast/src/agnocast_ioctl_wrapper/src/topic_info.cpp \
  -o build/inbound/libagnocast_ioctl_wrapper.so
out=build/reproduce-inbound
mkdir "$out"
for trial in healthy-1 restart-1 restart-2 healthy-2; do
 BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 55 bash -ec '
 source build/agnocast-lyrical/install/local_setup.bash
 source build/rmw-agnocast/load-install/local_setup.bash
 source build/universe-sync/install/local_setup.bash
 source build/universe-pipeline/install/local_setup.bash
 export LD_LIBRARY_PATH=/ws/build/inbound:$LD_LIBRARY_PATH
 export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
 python3 experiments/rmw-agnocast/bridge-restart.py "$1" "$2" --inbound' bash "${trial%-*}" "$out/$trial" >"$out/$trial.txt" 2>&1 || exit 1
done
```

All four DDS witness traces contain frames 0–99 exactly once. Both healthy
controls delivered 100/100 locally. Both restart trials delivered 87/100.
The only gap was 31–43 inclusive, all during the continuous restart
interval. Frame 44 reached the verified crop sink 101.056 and 100.080 ms
after spawn. During the idle restart the native writer count again fell to
zero and returned to one. The already running crop processed isolated
sequence 80 with 4.063 and 4.190 ms from DDS source stamp to local output
callback. Healthy controls measured 1.942 and 3.079 ms on that frame. Two
observations per condition do not establish a latency distribution.
The next nineteen frames were complete in every run. Minimum sampled host
MemAvailable during the four runs was 19,306 MiB.

This supplies the missing writer-replacement result for same-host best-effort
PointCloud2. Together with outbound restart, it supports implementing a
supervisor around the explicit relay. Automatic restart policy, topic
selection, multi-host behavior and reliable/durable QoS remain open.

[Frame sequences, stamps and relay logs](../rmw-agnocast/bridge-ingress-results/)

The unchanged outbound healthy mode of the shared driver also passed its
regression run with 150/150 verified local and recorded frames.

## 2026-11-22 — Supervise a configured bridge with ROS launch

Use the standard Lyrical LaunchService and ExecuteProcess to own a single
explicit PointCloud2 route. Set respawn=True, respawn_delay=0.25 s and
respawn_max_retries=3. These are experiment settings. The operator selects
the direction and topics at startup. Only the relay child receives the
Agnocast allocator preload and middleware selection. The driver starts the
deployment once, kills specific child PIDs, and stops the launch service
with SIGINT. ROS launch handles child exit, replacement and shutdown. Its
ProcessStarted and ProcessExited handler timestamps and PIDs provide an
independent record of each generation. An exit timestamp denotes observation
of the exit by launch, and a start timestamp denotes its start event.

Use the prior inbound/outbound colcon overlays, kernel module, standalone
ioctl observation library and unchanged Universe crop. A writer supplies
100 numbered 512 KiB PointCloud2 messages at nominal 20 Hz. An independent
DDS endpoint validates the raw cloud and a local sink validates the cropped
cloud. On ingress the DDS endpoint witnesses the source and the crop output
measures recovery. On egress the local crop witnesses the source and the DDS
endpoint measures recovery. The sensor-data QoS DDS endpoint checks every
point and records callback time. The preceding outbound study separately
qualified SQLite bag recording. Keep all application endpoints running
through shutdown to expose accidental respawns.

Kill the first relay after frame 10 and kill its replacement four frame
periods into recovery. Observe the kernel route count return to baseline
and subsequently to baseline plus one on each crash. In the active stop
case signal the supervisor after verified frame 60. In the pending stop
case first kill its third child, observe the exit and endpoint removal,
then signal the supervisor before its retry delay expires. Three retries
permit a fourth generation if cancellation fails. Require three distinct
PIDs, ordered supervisor events, no surviving child, native counts back at
baseline, no bridge endpoint in the persistent DDS graph and a complete
witness through frame 99. Allow up to 30 s for DDS discovery to clear
dead participants. Check sequence and content throughout, including that
the first forwarded frame after each restart was generated after spawn.

Reproduce after preparing build/inbound/libagnocast_ioctl_wrapper.so as in
the preceding entry. From the experimental worktree run:

```bash
out=build/reproduce-supervision
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
mkdir "$out"
for trial in outbound-active inbound-pending inbound-active outbound-pending; do
 extra=()
 if [[ $trial == inbound-* ]]; then extra=(--inbound); fi
 BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 65 bash -ec '
 source build/agnocast-lyrical/install/local_setup.bash
 source build/rmw-agnocast/load-install/local_setup.bash
 source build/universe-sync/install/local_setup.bash
 source build/universe-pipeline/install/local_setup.bash
 export LD_LIBRARY_PATH=/ws/build/inbound:$LD_LIBRARY_PATH
 export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
 python3 experiments/rmw-agnocast/bridge-restart.py "$@"' bash "${trial#*-}" "$out/$trial" "${extra[@]}" >"$out/$trial.txt" 2>&1 || exit 1
done
```

Repeat in reverse order for round B. The second round additionally records
the kill-to-launch-exit-event interval for every crash. Across both rounds
all 16 automatic replacements succeeded. Each crash lost six frames at the
bridged consumer, with no duplicate, stale or reordered delivery. The
independent witness verified 100/100 in every run. The bridged consumer
verified 49 unique frames through sequence 60 before intentional shutdown.
All four active stops had a clean relay exit. All four pending stops
cancelled the scheduled fourth generation, including both directions.
Native endpoint counts returned to baseline and the DDS graph cleared
the bridge endpoint in each case.

Round B ranges across eight replacements were 2.526–3.656 ms from sending
SIGKILL to the observed exit event, 251.080–251.517 ms from exit event to
replacement start event, and 86.738–93.490 ms from start event to the
first valid consumer callback. Exit event to first frame was 337.899–344.656
ms. Last-good to first-recovered interarrival was 349.900–351.072 ms.
These are single-laptop observations with one explicit route and a fixed
delay. Process respawn handles observed crashes. Hung but live relays,
automatic topic selection, cross-host recovery and retry-budget exhaustion
remain outside this test. Use ordinary deployment supervision for the
explicit-route pilot; revisit route selection separately.

[Both run orders and raw evidence](../rmw-agnocast/bridge-supervision-results/)

## 2026-11-23 — Simultaneous ingress and egress on the launched three-LiDAR graph

Exercise two explicit supervised routes together with the existing stock
rclcpp three-crop container, Universe synchronizer, local sink and static TF.
Use the retained-input build with ENABLE_AGNOCAST=0 and runtime rmw_agnocast.
For the dual-route cases remap the source's top publisher to /dds/top.
This topic is outside AGNOCAST_RMW_TOPIC, so the existing source creates
a delegated Cyclone DDS publisher in the same process that publishes the
two local sensors. An r2a relay forwards it to /raw/sync/top. An a2r relay
mirrors /output to /dds/synchronized. A stock Cyclone SQLite rosbag2
recorder subscribes to both DDS topics. The local-only control publishes
all three streams over the native host-cloud route. Cyclone and Zenoh
local-only comparison measurements are in pipeline-launch-results.

Keep the original 24 acquisition groups, with left/right at 10 Hz and top
at 5 Hz on even sequences. The collector timeout is 40 ms. Wait for sink
readiness and the recorder subscriptions. After the seventh local output,
kill only the selected relay. Its own launch supervisor respawns it with
a 250 ms delay. Check child start/exit histories for both routes. First
run local-only, both healthy, ingress fault and egress fault, then reverse
that order. Use the same pilot sink instrumentation in the control.

For an ingress outage the verifier permits a left/right-only group on an
even sequence. It derives group size from the local cloud, then independently
checks the exact transformed point content, sequence of every point, sensor
identity, source offsets, timestamps, OK and TIMEOUT statuses and collector
success flag. Other conditions keep the scheduled source membership. Store
each verified local cloud in CDR after collection. After clean recorder
shutdown, read every bag record, verify all 12 top input sequences and stamps,
and compare each entire deserialized mirrored PointCloud2 with its local
counterpart. Reject gaps outside the failure interval, duplicates and
reordering. Match the first recovered complete group's source timestamps
against the source log. The two sides retain the original +1 and +2 ms
fixture stamp offsets for right and top. Local CDR files and bags stay under
the ignored build directory.

Reproduce on the reference laptop from the colcon worktree with the
Agnocast module loaded and the existing Lyrical overlays:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-pipeline.sh
out=build/reproduce-dual
modes="local healthy ingress egress"
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
mkdir "$out"
for mode in $modes; do
 BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 75 bash -ec '
 source build/agnocast-lyrical/install/local_setup.bash
 source build/rmw-agnocast/install/local_setup.bash
 source build/rmw-agnocast/load-install/local_setup.bash
 source build/universe-sync/install/local_setup.bash
 source build/universe-pipeline/install/local_setup.bash
 export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
 python3 experiments/rmw-agnocast/dual-route.py "$@"' bash "$mode" "$out/$mode" >"$out/$mode.txt" 2>&1 || exit 1
done
```

Repeat with a fresh output directory and reversed modes. The guarded runs
use a 512 MiB runtime memory limit and no cgroup swap. The driver reports
per-trial median and nearest-rank p95 including cold samples. For comparison
against the earlier pipeline-launch-results convention, pool the two rounds
after dropping groups 0–3 of each. CPU is child user plus system seconds
through shutdown including graph verification, local snapshots, supervisors
and recording where active; offline bag readback is excluded. These are
whole-run costs, including startup, and do not isolate relay CPU.

Both run orders reproduced the same sequences. Healthy local and recorded
outputs were 24/24. Killing egress left all 24 local groups intact with the
usual 12 complete and 12 partial; the bag missed only groups 7 and 8. Its
separate top-input topic contained all 12 frames. Killing ingress left
all 24 synchronized outputs present on both paths. Group 8 then contained
only left and right with top marked TIMEOUT. Group 9 was its scheduled
two-sensor group. Group 10 was the first complete group after respawn.
Its three metadata stamps matched the group-10 source base time plus 0,
1 and 2 ms, and every transformed point carried sequence 10. The retained
synchronizer logged 59 input views for the ingress fault and 60 in every
other condition, with zero converter copies. Check the full per-trial
scope before interpreting these converter counts as pipeline copy costs.

For healthy operation, pooled post-warmup complete-cloud median/p95 at
the local sink were 2.629/3.646 ms local-only and 3.274/5.016 ms with both
routes and recording. Partial-cloud times were 41.793/42.389 and
41.756/42.642 ms respectively. At the recorder they were 3.790/5.693 ms
complete and 42.449/43.328 ms partial. CPU seconds for local-only were
1.719/1.560 and for both healthy routes 2.481/2.485. These small paired runs
show a measurable deployment cost and give limited precision on p95.
As earlier local-only historical controls, the same graph under Cyclone
measured 2.868/3.270 ms complete and Zenoh 2.765/3.594 ms; see the linked
baseline for configuration and CPU. The current study targets the explicit
Cyclone-DDS bridge. The ordinary stock launch without pilot variables also
passed its original 24-group verification after rebuilding the fixtures.

Use the explicit supervised route profile for this colcon pilot. The
ingress outage caused a valid partial observation rather than a stale
three-sensor result. The egress outage affected only the exported stream.
This covers one same-host graph and one failed route at a time. Cross-host
behavior, simultaneous relay failure and a downstream consumer's response
to a missing LiDAR remain separate questions.

[Dual-route samples and process logs](../rmw-agnocast/dual-route-results/) ·
[Earlier local-only control matrix](../rmw-agnocast/pipeline-launch-results/summary.txt)

## 2026-11-23 — Match a top-LiDAR omission against actual ingress failure through tracking

Use each previous dual-route round's healthy and ingress-fault SQLite bags.
Deserialize the synchronized outputs. Check encoded source identity, sequence,
channel and transformed xyz in the selected sensor segments. Map 12 selected
channels per sensor to a small shared rectangular landmark and another 12
top channels to a landmark eight metres away. This is a controlled visibility
scene constructed from the recorded clouds. The comparison control removes
only the healthy top segment at group 8 locally in replay. Compare projected
cloud bytes and sensor lists against the fault before clustering.

Use the existing built Universe Euclidean cluster and tracker overlays,
the fixture's rectangular shape estimates and static map transform. For
each group use the recorded fault stamp intervals shifted once to current
time; all three trackers receive precisely the same header stamps. A first
attempt at simulated time hit negative time during tracker startup. Three
independent tracker instances under a single guarded scope avoided that
startup artifact. Clustering is shared and requests are processed sequentially.
Random track UUIDs are checked within each tracker, with cross-condition
comparison by landmark and group. Reproduce both after the dual-route runs:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
for round in A B; do
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 90 \
    bash experiments/rmw-agnocast/run-track-replay.sh coverage "build/dual-$round" || exit 1
done
```

Both trials had the same per-frame result. The shared landmark was detected
in all 24 groups. The top-only landmark was normally detected on 12 even
groups and was missed at group 8 in both omission and ingress replays.
First track confirmation remained at groups 1 and 2. In both affected
conditions the top track disappeared from output at groups 8–9 and returned
with its previous UUID at group 10, about 200 ms after group 8. The healthy
track remained present across these frames. Neither target switched identity.
This result concerns these two established static landmarks and the deployed
tracker parameters. [Per-frame results](../rmw-agnocast/coverage-replay-results/)

A second control exercised the actual local-only graph. Set SYNC_OMIT_TOP=1
for the earlier dual-route driver's local case and select a fresh directory.
The source omits its top publication only at group 8. The local sink still
checks every point and timeout status. Repeat the replay with the local
capture directory as its final argument, e.g.
`run-track-replay.sh coverage build/dual-A build/coverage-omit-A` under the
same Lyrical guard. For each group compare the entire per-sensor payload
segments of the local control with the fault bag, independent of segment
order and absolute run time. Verified equality in both rounds. The physical
source omission, replay omission and real bridge failure had the same
group-level result and per-target tracking histories. Source graph samples
and repeated tracker traces are in the same archive.

## 2026-11-23 — Sustained three-LiDAR perception with concurrent full-cloud recording

Use 600 acquisitions per run (one minute at 10 Hz, top at 5 Hz). Generate
32,768 XYZI/return/channel points per active sensor on demand. Run the three
real Universe crop filters and synchronizer including the 40 ms timeout.
The sustained sink checks every transformed point against its original sensor,
sequence and channel, then republishes the completed PointCloud2 on
/perception/cloud. The ongoing cluster adapter and SQLite recorder both
subscribe to that topic. Retain only the current output in the sink. This
avoids the short verification fixture's unbounded-for-this-purpose map of
completed groups. All cases verify 600 bag timestamps and sequences in
record order after shutdown. Acquisition stamps and callback timing are
also saved separately from the bag.

Use the same shared and top-only synthetic landmarks established in the
coverage replay. The adapter extracts small fixed patches from each existing
sensor segment and projects them to the two rectangular landmarks. Real
Universe Euclidean clustering and multi-object tracking run on the resulting
scene concurrently with the LiDAR graph. Check detections against group
membership; track both landmarks, checking within-run UUID continuity
and output stamp. The Python adapter and its request/response callbacks
contribute to end-to-end timing. Full-size clouds travel through crops,
synchronization, the fan-out topic and recording. Clustering operates on the
selected patches, not a full-density driving scene. All cases use the same
shape fixture. The native arm converts the shared output into a local CPU
message at the verifying sink. All arms forward an ordinary ROS cloud to
the common observation/recording leg.

Use the earlier native and non-native colcon overlays and the cluster/tracker
builds from the preceding replay. The native implementation uses bundled
CIE with the existing 1 ms wait control and Agnocast's native reliability
behavior. The stock arm uses the retained-input synchronizer adaptation
on rmw_agnocast with ordinary ROS executors; Cyclone and Zenoh use the same
ordinary graph. SYNC_AUDIT retains only weak owners for the teardown checks.
A first native preflight timed out: the executable came from the native
overlay but its shared synchronizer implementation resolved from another
overlay after a direct CMake install replaced a colcon environment hook list. Select the active universe_sync_benchmark package's own lib
directory first in LD_LIBRARY_PATH. Confirm actual native callback creation
and the final loan counters from the launched processes. This is an overlay
selection correction in the experiment runner.

From the worktree, with the Lyrical root, native kmod and the two previously
configured colcon build directories, rebuild the changed fixture in each:

```bash
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash -ec '
 source build/agnocast-lyrical/install/local_setup.bash
 source build/rmw-agnocast/load-install/local_setup.bash
 source build/universe-sync/install/local_setup.bash
 export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21
 for name in universe-pipeline universe-pipeline-native; do
  export ENABLE_AGNOCAST=0
  if [[ $name == *-native ]]; then export ENABLE_AGNOCAST=1; fi
  colcon --log-base "build/$name/log" build --base-paths src/universe_sync_benchmark \
    --executor sequential --build-base "build/$name/obj" --install-base "build/$name/install"
 done'
for round in 1 2; do
 out="build/reproduce-sustained-$round"
 mkdir "$out"
 modes="native stock cyclone zenoh"
 if [[ $round == 2 ]]; then modes="zenoh cyclone stock native"; fi
 for mode in $modes; do
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 6 140 \
    bash experiments/rmw-agnocast/run-sustained.sh "$mode" "$out/$mode" >"$out/$mode.txt" 2>&1 || exit 1
 done
done
```

For each run exclude the first twenty acquisitions from the latency summary;
report median and nearest-rank p95 separately for complete and timeout groups.
Time from the left source stamp to the live track callback. CPU seconds sum
child user/system time through shutdown and measured driver CPU during the
stream, excluding bag readback. Sample scope anonymous bytes every 50 groups
and at the last group; the whole-scope peak includes reclaimable recording
file cache and is influenced by the 512 MiB cap. It is not an RSS measurement.

Both trials for all four transports delivered 600/600 outputs to clustering
and tracking. Both landmarks retained their IDs once established. Native
Agnocast, rmw_agnocast and Zenoh also recorded 600/600 in both trials. The
second Cyclone bag retained 537/600, missing 188–222 and 519–546, ordered
and with valid retained content. The live perception reader received those
groups. The recorder log did not identify a cause. The initial bag verifier
used the row position as the expected sequence and stopped on a width
mismatch at the first gap. Read back independently by looking up each bag
header stamp in samples.csv, then verify actual sequence and width. Treat
this trial as a failed recording check and retain it in the control matrix.
A normal run with missing bag frames exits nonzero after reporting them.
After such a run, continue the remaining independent modes in fresh dirs.
The archived original failure and the readback result are both preserved.

Complete-group source-to-track pooled median/p95 were 4.606/5.433 ms native,
4.976/6.838 ms rmw_agnocast, 6.689/8.360 ms Cyclone and 5.316/7.492 ms
Zenoh. Partial groups include the collector timeout and were 43.748/44.605
ms native and 43.954/45.233 ms rmw_agnocast. The paired complete-group
rmw/native ratios were 1.072/1.097 and 1.088/2.556. In the second stock
run, the slowest 16 full groups all fell inside 222–254. In that window
both source-to-cloud and subsequent perception latency contributed. There
is no causal attribution to transport, scheduling or recording from these
timestamps. The bag gap in the Cyclone arm occurred in a separate run.
Whole-run CPU was 8.40–9.12 s native, 8.37–8.51 s rmw, 9.90–10.67 s
Cyclone and 10.97–11.42 s Zenoh. After group 100 sampled anonymous memory
was 213.5–216.3 MiB native and 226.6–229.7 MiB rmw. Lowest sampled host
MemAvailable in the matrix was 12,588 MiB. All scopes used the same cap;
file cache from recording brought peaks close to 512 MiB.

Stock reported 1,500 input views and all 1,500 owners released in each run.
Native also reported 1,500 input views, with 1,498 released at its converter
thread audit and all 1,500 released at its native owner audit on teardown.
Cyclone and Zenoh each reported 1,500 CPU inputs. These counters measure
ownership and conversion at synchronizer input, not downstream copy count.
See the [sample-level archive and summary](../rmw-agnocast/sustained-results/summary.txt).

After rebuilding both fixture packages with colcon, the original stock and
native launch modes each passed their 24-cloud and metadata regression
with sustained mode disabled. Open an opt-in Bazel pilot milestone in the
experimental roadmap; keep a clean-environment build and the variable tail
visible as follow-up work. No Bazel files were changed.

## 2026-11-23 — Repeat the sustained complete-group latency tail

Repeat the one-minute workload on the same laptop and installed colcon
overlays at bf92cdd1. Focus on native Agnocast and the ordinary rclcpp
rmw_agnocast retained-input profile. Keep SQLite recording, ownership
audits, both landmarks, 600 groups, and the 512 MiB runtime memory guard
from the four-transport comparison. Use four additional pairs, one process
group at a time. Alternate native-first and rmw-first. Use every completed
run and report validation failures. Read back each bag and check IDs,
tracking delivery and native loan release with the existing fixture logs.

Before looking at the fresh latency results, select three diagnostics:
absolute complete-group p95 at least 10 ms; paired rmw/native p95 at least
2×; and at least 12 complete groups above 10 ms in a sliding window of 20
complete groups (about four seconds). These thresholds compare the shape
of the original incident and are not product gates. Exclude the first 20
acquisitions and keep even sequences, yielding 290 complete samples per
run. Use nearest-rank p95 and keep pairs separate. Report the count of all
complete frames above 10 ms and the maximum four-second count for each
mode. Also compute source-to-cloud and cloud-to-track p95 independently;
they need not come from the same frame. No extra tracing or tuning was
enabled. The previous two pairs serve only as historical context.

Run in the colcon worktree using the overlay prerequisites in the previous
entry. Use a fresh destination. The guard checks available memory before
starting, samples it during the run and stops if it falls below 2 GiB.

```bash
set -eu
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
dest=build/sustained-tail-repeat
mkdir "$dest"
for pair in 1 2 3 4; do
 mkdir "$dest/$pair"
 modes="native stock"
 if ((pair%2==0)); then modes="stock native"; fi
 for mode in $modes; do
  dir="$dest/$pair/$mode"
  rc=0
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 6 140 bash experiments/rmw-agnocast/run-sustained.sh "$mode" "$dir" >"$dir.txt" 2>&1 || rc=$?
  echo "$rc" >"$dir.status"
  if [[ $rc == 75 ]]; then exit "$rc"; fi
 done
done
python3 experiments/rmw-agnocast/summarize-tail-repeats.py "$dest"
```

All eight fresh runs completed. Each delivered and recorded all 600 groups
and released all 1,500 audited synchronizer input owners by teardown.
The fresh complete-group rmw/native p95 ratios were 1.022, 1.102, 0.979
and 0.986. Fresh rmw p95 ranged from 5.317 to 5.893 ms. Of its 1,160
post-warmup complete groups one exceeded 10 ms (11.015 ms); native had
two isolated exceedances. No fresh run met any of the three burst or
p95 criteria. In the original outlier, 22 complete groups exceeded
10 ms and one 20-group window contained 20 exceedances. One of the
six observed rmw runs therefore showed the earlier signature, all on
one laptop. These minutes do not estimate the incidence of rare
episodes or identify their cause. Retain the original trace. Proceed
with pilot reproduction; a longer monitored soak would be more
informative for rare events than tuning against that single burst.
[Pair summaries and raw samples](../rmw-agnocast/tail-repeat-results/summary.txt)

## 2026-11-23 — Reproduce the configured colcon pilot from fresh build outputs

Check whether the pilot can be assembled without the earlier experiment's
worktree or its accumulated colcon install trees. This is a fresh build
on the same laptop. The host scheduler, filesystem cache, loaded Agnocast
kernel module (2.4.1), GPU device mounts and exported Ubuntu 26.04.1 /
ROS Lyrical userspace remain shared. This isolation can expose missing
build or deployment inputs; it cannot assign a cause to the previous
latency burst. No Fast DDS runs are part of this profile.

Create a detached worktree at 9623ee4de74bf878f4d88bbd812f38ba98712dfd.
Confirm that install/ is absent. Inside the existing bwrap runner the fresh
checkout is mounted at /ws and is the only workspace mount. Use only the
read-only OS/ROS underlay, an offline Rust compiler distribution and Cargo
vendor sources, the point_cloud_msg_wrapper 1.0.7-6 release archive, and
the two ROS package-schema files with their XML catalog. Copy those inputs
into build/reproduction/inputs. Do not copy compiled workspace libraries,
kernel userspace clients, Cargo targets, previous install/build trees or ROS
bags. The heap hook is rebuilt from the tracked Cargo manifest and lockfile.
The optional native build and GPU buffer backends are outside this ordinary
ROS graph pilot. The scope's build limit is 1,200 MiB; runtime is 512 MiB.
Set LYRICAL_ROOT to the existing exported filesystem. From a fresh checkout:

```bash
mkdir -p build/reproduction
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-rclcpp.sh
```

Copy the three scripts from the [pilot recipe](../rmw-agnocast/clean-colcon/)
into the detached checkout's build/reproduction directory. Stage the
six named inputs there under inputs/ (catalog.xml, both XSDs,
point_cloud_msg_wrapper.tar.gz, rust-toolchain/ and vendor/). Cargo's
vendor directory contains the crates from the heap hook's Cargo.lock.
Check the input fingerprints against results/environment.txt. Each call
below starts a separate guarded scope and sources just its required overlays.
Run once per fresh output directory, from the detached checkout.

```bash
set -e
w=build/reproduction
for phase in transport pipeline; do
  experiments/buffer/run-lyrical.sh bash "$w/clean-pilot.sh" "$phase"
done
for phase in provenance local healthy ingress egress; do
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 150 \
    bash "$w/verify.sh" "$phase" "$w/run-$phase"
done
for phase in perception tracker; do
  experiments/buffer/run-lyrical.sh bash "$w/clean-pilot.sh" "$phase"
done
BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 150 \
  bash "$w/verify.sh" sustained "$w/run-sustained"
```

All build stages and runtime checks passed. The lowest observed host
MemAvailable was 10,565 MiB during the tracker build. Package lookup and
dynamic linkage resolved the patched rclcpp, Agnocast userspace and graph
components from the new outputs. The Cyclone delegate resolved from the
Lyrical underlay. All four short runs delivered 24 local outputs. The healthy
mirror bag had all 24. Restarting ingress removed the top contribution at
group 8 and recovered full membership at 10. Restarting egress left 7 and
8 out of the mirror bag and resumed at 9.

The sustained graph delivered and recorded all 600 clouds, verified all
596 steady track updates, and released 1,500 of 1,500 synchronizer loans.
Using the preceding repeat experiment's definition (even sequences from
20 onward, nearest-rank p95), complete-group source-to-tracked latency had
median 4.989 ms and p95 6.014 ms. Two of 290 groups exceeded 10 ms, with
at most two in any window of 20. The prior outlier had 20 in one window.
This fresh-build trial has no paired native denominator.

Both exceedances (group 378 at 10.691 ms and 382 at 15.126 ms) completed
in the same one-second sample interval. It also had the largest CPU PSI
increase of the 64 intervals at both levels. The host accumulated 101.386 ms
of CPU some-stall time and the benchmark scope accumulated 4.739 ms. The
next-largest increases were 11.200 ms and 1.863 ms respectively. These
are elapsed intervals when at least one runnable task was waiting for CPU.
They do not identify the task or the scheduler delay on a frame's critical
path. The old burst has no contemporaneous PSI record. Host interference
remains plausible and its contribution to the original 2.556× p95 is unknown.

This reproduces the opt-in application pilot from source on the provisioned
laptop. Independent OS provisioning, another host and the full Universe graph
remain outside the evidence. Archive includes build and route summaries,
library resolution, raw frame timings and pressure samples.
[Fresh-checkout evidence](../rmw-agnocast/clean-colcon/results/)

### 2026-11-23 — Inter-host bridge and logger design

Inspected the versioned relay, serialized RMW take and publish paths, upstream
plugin loader and all ros2agnocast CLI registrations. The pilot relay takes
idle native samples, and serialized publication into the native ingress needs
a route-specific check. Start with explicit DDS export and recorder lifecycle
on the laptop, then qualify generic types, stock CLI, network boundaries and
middleware-owned startup. Physical inter-host qualification awaits a second
host. Bazel remains deferred. Documentation-only; prior runs supply the
baseline and no new runtime behavior is claimed. [Design and acceptance tests](../rmw-agnocast/BRIDGE_PLAN.md)

### 2026-11-23 — Attach the native export reader only while a DDS recorder is matched

On the existing Lyrical laptop pilot, keep the typed PointCloud2 export publisher
advertised at /dds/synchronized. In an explicitly launched a2r relay with
AGNOCAST_BRIDGE_DEMAND set, use its DDS publisher matched callback in the
single-threaded executor to create one native /output subscription on first
match and destroy it at zero. Match changes between positive counts reuse the
subscription. Require distinct topic names for this mode. Existing ingress
and same-name route controls use the original eager reader by default.

Use the 24-group three-crop/synchronizer graph with a continuously attached
local verifier. The source waits at each four-group boundary for the driver,
then resumes 100 ms pacing. A stock Cyclone topic listing sees the export
before traffic. Run four groups each with no recorder, A only, A+B, B only,
none, and a newly started recorder C. Read each SQLite bag to completion and
compare each message to the decoded cloud saved by the local verifier for
that source timestamp. Demand-mode readiness is the matched callback after
subscription creation. The phase barriers deliberately exclude discovery
races; a live producer can publish during attachment.

From the experimental worktree with the built Lyrical pilot prerequisites:

```bash
set -e
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-loadable.sh
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-pipeline.sh
mkdir -p build/recorder-lifecycle
for trial in demand-A always-A always-B demand-B; do
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 80 bash -ec '
    source build/agnocast-lyrical/install/local_setup.bash
    source build/rmw-agnocast/install/local_setup.bash
    source build/rmw-agnocast/load-install/local_setup.bash
    source build/universe-sync/install/local_setup.bash
    source build/universe-pipeline/install/local_setup.bash
    export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
    python3 experiments/rmw-agnocast/recorder-lifecycle.py "$@"' bash \
    "${trial%-*}" "build/recorder-lifecycle/$trial"
done
BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 90 \
  bash experiments/rmw-agnocast/run-loadable.sh route-bridge
```

Both alternating pairs delivered 24/24 locally and identical expected bags
(A 4–11, B 8–15, C 20–23, inclusive). Each demand relay received 16 clouds
and published 16. Each eager control received 24 and published 16. With
two recorders attached, four source samples produced four relay publications
and eight verified bag entries. CPU is user+system for the relay process
from /proc, sampled before shutdown at clock-tick resolution. These short
runs establish avoided payload work, not a sustained CPU saving.
[Run outputs and match counters](../rmw-agnocast/recorder-lifecycle-results/)

After the final rebuild, the Path route contract passed its four ingress/egress
and bridge on/off controls. A final cloud lifecycle run reproduced all bag
sequences and counters. Builds and runtime cases ran sequentially under the
existing 1,200 MiB and 512 MiB limits respectively.

### 2026-11-23 — Continuous three-LiDAR publication across recorder stall and restart

The source publishes 60 synchronized groups at nominal 10 Hz after one initial
start signal. Files written by the local verifier at each fourth delivery let
the driver time its actions without gating the source. Generate the 2–3 raw
clouds for each group on demand to fit the existing 512 MiB runtime scope.
Use the explicit demand-driven PointCloud2 export on loopback. Start a stock
Cyclone SQLite recorder after four local deliveries. After 12, suspend its
entire process group with SIGSTOP, confirm its stopped state, and resume with
SIGCONT after 28. The running control observes the same markers. Stop the
recorder normally after 36 deliveries and start a fresh recorder after 44.
Use SensorDataQoS and disable the bag write cache. The fault freezes the DDS
reader and writer-to-disk process together; it does not isolate disk speed.

Compare the relay's publish-return trace to both deserialized bags by source
stamp and exact equality to the local cloud. Distinguish unexported samples
during discovery or recorder absence from forwarded samples missing in the
bag. Match time comes from the relay's matched callback after creating the
native subscription. SQLite bag timestamps describe the recorder timestamp,
not durable commit time. A partial group's source stamp may precede the match
while its synchronized output completes afterwards. At each native view take,
count live weak owners on the synchronizer callback thread; report its maximum
and the release count at teardown. This observes concurrent retained inputs
at those points, not the precise release time of each loan.

From the provisioned experimental checkout with the previous pilot installed:

```bash
set -e
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-pipeline.sh
mkdir -p build/recorder-live
for trial in running-1 stalled-1 stalled-2 running-2 running-3 stalled-3; do
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 80 \
    bash experiments/rmw-agnocast/run-live-recorder.sh "${trial%-*}" \
    "build/recorder-live/$trial" >"build/recorder-live/$trial.txt" 2>&1
done
```

The first four audited trials used the same overlays and harness with the
pressure sampler omitted. The last pair includes one-second host and scope
pressure counters. The earlier 24-cloud paced demand test also serves as
a regression check. [Continuous recorder evidence](../rmw-agnocast/live-recorder-results/)

All six audited runs delivered and validated 60/60 locally. Every synchronizer
observed a peak of three live audited input owners at take and released all
150 by teardown. The running recorders captured every forwarded cloud.
In each of the three suspended runs, the relay forwarded sequences 14–27,
the bag omitted all fourteen, and recording resumed at 28. Local delivery
continued during the entire 1.6 s pause. All six restarted recorders captured
a contiguous suffix through 59. Across twelve attachments, process launch
to matched callback took 190–260 ms and match to first bag timestamp took
2–140 ms. Match time includes local reader creation. During the 16-group
comparison window, per-run complete-group p95 was 2.53–3.29 ms for running
controls and 2.60–3.90 ms with suspension (eight complete samples per run).
This small sample does not establish latency equivalence. Two earlier
control/fault pairs without the live-owner counter gave the same loss pattern.
Use this route for best-effort observation. A lossless logger needs an explicit
delivery, buffering and recovery policy, with overload tested separately.

### 2026-11-23 — Compare direct rosbag2 with DDS export in a single recorder batch

Use the previous live 60-group 10 Hz workload, serializer, stock ros2 bag
record process, SQLite and stop/restart schedule on the same Lyrical laptop.
For direct recording omit the gateway, select native /output only in the
recorder, and give it the heap hook and host-cloud configuration. For the DDS
case keep the explicit demand-driven export and use ordinary Cyclone recorders.
As a negative control run ordinary Cyclone against the graph-visible /output
with the export absent. Compare healthy and 1.6 s process-group suspension
in alternating orders. Repeat the suspended comparison with an explicit
best-effort volatile KeepLast(32) recorder override to test sensitivity to
reader depth. All runs are serial, pressure monitored, 512 MiB runtime
scopes with no swap, and stop on the host memory guard.

Source and build prerequisites are the rebuilt colcon pilot above. To reproduce
the complete batch from the experimental worktree:

```bash
set -e
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-loadable.sh
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-pipeline.sh
bash experiments/rmw-agnocast/batch-local-recorder.sh build/local-recorder-comparison
```

The original RMW admitted native samples and evicted queued clouds at depth
five while both direct bags stayed empty. Native handoff traces had no take
timestamps. The installed rosbag2 Python transport links the Lyrical event
executor. That executor registers a new-message callback; previously the RMW
delegated registration to the Cyclone proxy, which receives no native payload.
The normal native receive thread now notifies the registered callback after
enqueuing a loan and releasing the queue mutex. Registration, replacement
and clear are serialized; arrivals before registration are counted up to
history depth. Ordinary DDS registrations still use Cyclone. The opt-in
direct-wait microbenchmark path has no background receive thread and reports
unsupported for native event callback registration.

For direct recording verify serialized takes against bag rows, compare each
decoded cloud with the local output by source stamp and look for gaps inside
each recording interval. The DDS relay also traces returned publications.
Keep shutdown-boundary losses visible. One pre-fix healthy DDS run missed
group 35; its publish returned 0.097 ms after the harness began stopping
the first recorder. The original stricter check counted this as a failure.
The current healthy check allows a missing forwarded sample only when the
publish return fell between the stop request and the next recorder launch.
The local synchronizer weak-owner audit covers input loans. The direct
handoff trace measures application-side admission to serialized take/release;
Agnocast can retain samples before admission, including while the process
is stopped. Report post-resume recovery separately.

After the callback correction, stock rosbag2 wrote the direct clouds but all
SQLite reception timestamps were zero. The native take path initialized
rmw_message_info_t and filled only the writer GID. Store a system-clock
receive time beside the loan at native queue admission and return it on each
take-with-info. No native wire-layout change is needed. The publisher source
timestamp remains unavailable from this envelope. Read back and check the
SQLite timestamp of every captured cloud against its source header and the
current wall clock. Four initial final-build runs reached readback but the
new Python check referenced an unnamed intermediate. Name the stamp before
looking it up and rerun the affected conditions; retain those original status
codes separately. Whole-process CPU is child user+system reaped by the driver
and includes startup and shutdown of both successive recorders, plus the
relay for DDS. This is a short deployment comparison, not a steady-state CPU
or serialization microbenchmark.

The configured native writer normally uses the synchronizer's
maximum_queue_size of five. A reader-only depth increase left five direct
clouds recoverable. For the final two pairs we also set the synchronizer
queue size to 32 and the typed relay's SensorDataQoS depth to 32. This changes
the synchronizer's input and output QoS together. The source phase and local
verifier were identical. In the first all-depth-32 direct run, source-to-bag
time for the oldest recovered cloud reached 1.55 s. The recovered cloud data
therefore persisted across the recorder suspension. These times include
pre-admission history and differ from the short RMW handoff-to-release trace.
Keep the larger history opt-in; its buffering cost grows with cloud size.

All 21 accepted runs verified 60 local clouds each, peaked at three observed
synchronizer input owners and released all 150. Healthy recording captured
16/16 groups in the comparison window on each path. Under suspension the
default direct path retained the last five, while DDS captured the first
two. Reader depth 32 alone repeated those results. With depth 32 configured
at both ends direct recorded 16/16 in both trials and best-effort DDS kept
2/16 in both. The negative control recorded zero. Median healthy logger-path
CPU was 0.648 s direct and 0.797 s via DDS, including both successive recorder
lifetimes and, for DDS, the relay. The original loan/death contract, both
directions of the typed Path bridge and the host-view take checks passed.
[Matrix, frame audits and validation](../rmw-agnocast/local-recorder-results/summary.md)

### 2026-11-23 — Runtime message-type fallback at the native/DDS boundary

From the provisioned colcon worktree with the patched Lyrical pilot, rebuild
rmw_agnocast and its probe package. Run the batch on one laptop with the usual
loopback-only Cyclone profile. Each test gets a fresh directory, a separate
512 MiB runtime scope, and a 40 s timeout. The build uses the 1,200 MiB scope.

```bash
set -e
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/build-loadable.sh
bash experiments/rmw-agnocast/batch-type-fallback.sh build/type-fallback
for test in route-bridge cloud-cdr host-cloud; do
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh timeout -k 5 85 \
    bash experiments/rmw-agnocast/run-loadable.sh "$test"
done
```

Use `route_bridge DIRECTION TYPE INPUT OUTPUT [QOS]` within the existing
gateway environment. TYPE accepts a fully qualified installed ROS message,
the existing path/cloud aliases, or auto. For auto, query source publishers
and require one observed type name stable for 200 ms within five seconds.
Pin the route for its process lifetime. This selects by graph name, not
type hash or observed data delivery. QOS can be default, sensor or reliable.
Defaults retain reliable KeepLast(4) except for PointCloud2's SensorDataQoS.
A sensor-data route can be selected explicitly for any installed type.
Egress can still attach its native subscriber when a DDS reader matches.
Multi-host transport, live type rebinding, services and schema distribution
are separate questions.

Generic rclcpp subscriptions take serialized samples and generic publishers
call rmw_publish_serialized_message. The old RMW delegated serialized publish
to Cyclone even for a selected native publisher. The new native implementation
deserializes ordinary objects directly into an initialized Agnocast loan,
cancels it on decode failure, preserves CDR bytes in the configured native
Buffer/CDR layout, and materializes a CPU PointCloud2 for the host-cloud
layout. DDS endpoints still use Cyclone. Native layout settings and installed
C++ type support must agree. The CDR path assumes the supplied serialized
sample represents a valid message of its registered type. No backend address
is exported by the tested CPU fixtures.

Each positive run starts independent typed producer and consumer processes.
Use different input/output names, plus an extra subscription on the output
name using the opposite transport. A reader checks all 48 messages field by
field, in order, including empty and populated variable-length data. The
opposite-transport reader must receive zero. Ingress therefore catches
accidental publication to the DDS proxy. PoseArray and Image have no compiled
adapter in the relay. Image uses the explicit Buffer/CDR native route and
PointCloud2 uses the host-cloud layout. The largest cloud is 512 KiB.
A live DDS CLI checks list, verbose info and echo for the generic PoseArray
export while another route fails to load missing type support.

For Path and both cloud sizes, use paired adapter orders and compare callback
and source-to-reader times after eight warmups. The callback clock starts
after subscription take and ends after publishing. Source-to-reader includes
the take and the boundary crossing. Generic callbacks do not decode a header
for profiling; their service trace is aligned by checked sequence. Process
CPU includes discovery, startup and teardown. Each run mixes empty, one-item
and larger messages at nominal 50 Hz. These measurements describe this
workload; they do not give a constant per-byte overhead.

All 35 final cases passed. Thirty routed cases verified 1,440 source
messages at their intended destination and zero at the opposite-transport
witness. The other five cases tested absent writers, ambiguous type names,
unconfigured Buffer storage and incompatible offered reliability in both
directions. The missing-package check ran alongside a healthy export.
Stock Cyclone topic list, info and echo worked on that export. Explicit
sensor QoS enabled Image in both directions. Keep type and QoS selection
separate: discovering a type does not establish reliability compatibility.

For automatically discovered Path, select serialized forwarding. Pooled
end-to-end median/p95 in milliseconds for native-to-DDS was 1.114/1.446
serialized and 1.417/1.780 typed. In reverse it was 1.407/1.762 and
1.415/2.042 respectively. Callback median also fell in both directions.
The explicit typed Path case skips the type-discovery node, so whole-process
CPU includes different startup work. The typed PointCloud2 adapter retained
lower end-to-end medians at both sizes and in both directions. For the
512 KiB maximum export its median was 0.657 ms versus 0.780 ms serialized.
These are local CPU payloads; the batch supplies no GPU or physical-network
latency claim. The lowest sampled host MemAvailable across the 35 final
cases exceeded 15 GiB.
[Per-message timings and run outcomes](../rmw-agnocast/type-fallback-results/summary.md)

The existing bidirectional Path contract and the CDR and host-cloud
regressions passed. For the three-LiDAR recorder lifecycle, run the previous
24-group demand case once with its typed relay and again with
AGNOCAST_BRIDGE_FORCE_GENERIC=1. Both delivered 24 local groups, published
16 clouds for the recorder sessions and verified the same 20 bag entries
across the three bags. [Regression outcomes](../rmw-agnocast/type-fallback-results/regressions.txt)

### 2026-11-23 — Stock Cyclone recorder on a dedicated Docker bridge

Run on the default Docker Engine with the provisioned colcon pilot and the
two locally retained Lyrical images. The ros-base image supplied rosbag2,
SQLite, sensor_msgs and geometry_msgs. Cyclone was absent. The migration
baseline had its original Cyclone 11.0.1, rmw_cyclonedds_cpp 4.1.5 and
iceoryx dependency debs in /tmp/cyclone-debs. Use it only as an archive
source. Install those stock packages offline over the pinned ros-base and
record the resulting image ID. No workspace installation is mounted on the
peer. The preflight checked /opt/ros/lyrical as the only ament prefix,
absence of /dev/agnocast and LD_PRELOAD, separate network/IPC namespaces,
1500-byte MTU and a 384 MiB container memory limit. Host runs use the
512 MiB runtime scope. Lowest sampled host MemAvailable in the final batch
was 15,526 MiB.

```bash
sg docker -c 'bash experiments/rmw-agnocast/network-peer/prepare.sh'
sg docker -c 'python3 experiments/rmw-agnocast/network-peer/batch.py build/peer-test'
```

Generate two unicast Cyclone configurations from the assigned Docker
addresses. Bind the host to its dedicated bridge and peer to eth0. The
existing loopback-only test profile cannot reach this peer. Use domain 84.
An initial rerun of stock topic echo contacted a daemon configured for the
previous ephemeral bridge. Its node creation failed via XML-RPC. Using
--no-daemon makes the probe use this run's interface and peers. Stock String
messages passed in both directions. The stock peer then published 48 varied
PoseArrays. The generic gateway imported them and a native typed reader
verified every element and sequence.

Run one graph per case. Start the recorder after group 3; read all SQLite
rows back and compare to the exact locally verified cloud matched by source
stamp. Keep the same peer process and IP across the two Docker disconnect
and reconnect trials. An ordinary subscriber to the unbridged /output
discovered it and recorded zero samples. With an advertised export but no
recorder the gateway took and forwarded zero samples. Healthy bags recorded
all 52 and 53 forwarded clouds respectively. Active healthy bridge traffic
was 35.36–35.87 MiB TX including discovery, compared with 1.62 MiB idle.
All six graphs verified 60/60 local clouds and released 150/150 loans.
During each outage the gateway published 53, the peer recorded 37, lost
16–31 and recovered at 32 through 59. First recovered bag timestamps came
52–58 ms after Docker began restoring the connection. This exercises
a brief outage with an existing match; lease expiration remains open.
Frame and network data use the laptop clock. Physical NIC and independent
clock behavior require a second machine.

A fresh prepare-only instance also exchanged PointStamped messages in both
directions. The prepared image and the idle awpilot0-stock container on the
awpilot0 bridge were left available for subsequent experiments. The runbook
covers startup, direct operator commands, cleanup and transfer to a real host.
[Peer recipe](../rmw-agnocast/network-peer/README.md) · [Frame audits and results](../rmw-agnocast/network-peer/results/summary.md)

### 2026-11-23 — Qualify remote logger recovery on the prepared peer

Reused the idle stock Lyrical awpilot0-stock peer and existing colcon binaries.
Ran recovery.py from the colcon worktree via the default Docker Engine under
sg docker. Each trial starts the three-LiDAR graph, a separate demand-driven
route_bridge and a stock sqlite3 recorder. Per-process Cyclone XML selects
a one-second lease and 200 ms discovery announcements. Neither the prepared
peer defaults nor its image need to change. The 60 groups run at 10 Hz.
The operator command, timing boundaries and grouped cases are in the
[peer runbook](../rmw-agnocast/network-peer/README.md#exercise-discovery-expiry-and-process-restarts).

Restarted the stock recorder and the explicit gateway independently. Also
disconnected and reattached the peer, suspended and resumed only the recorder,
and started a fresh recorder after network reattachment. Match logs report
when the gateway attaches or drops its local reader. The verifier joins
SQLite rows from both recorder segments by source stamp to local serialized
PointCloud2 samples, checks every field, sequence order, and absence of
duplicates, and requires all 150 synchronizer loans released. Compare the
per-case transport and application counters in the
[recovery report](../rmw-agnocast/network-peer/results/recovery.md).

A short outage with a surviving DDS match and an outage that expires the
lease produced different results. A fresh recorder after Docker reattachment
restored recording. One repeat missed the gateway's zero-match notification
and continued taking unused local clouds. Keep endpoint discovery, data
delivery and idle gateway cost as separate acceptance checks. The first
exploratory harness ended observation when the source exited; the final
lease case also monitors the endpoints for 12 seconds after reconnection.

### 2026-11-23 — Diagnose and fix the missed gateway detach

Reused the stock peer, its private Docker network, and the guarded Lyrical
colcon overlay from the recovery experiment. Disassembly of the installed
Cyclone RMW and its DDS header identified a reset-on-read matched status.
The stock publisher control paused executor dispatch during expiry and read
the count before or after dispatch. Both middleware selections lost the
zero-match callback only in the query-first arm. The real gateway had the
same competing read in the native cloud callback. Letting the demand-mode
matched callback own the status removes that race.

Run the [reproduction commands](../rmw-agnocast/network-peer/README.md#diagnose-a-missed-matched-callback)
with the prepared peer idle. The colcon build completed both packages.
Run recovery.py again with link and lease in a fresh output directory to
repeat the native cloud checks. Each bag row is compared to the local
PointCloud2 by source stamp and content. Compare the native take counts at
zero and subsequent rematch or process exit to verify detachment. A peer
with the original interface restored resumed recording. Docker interface
replacement still required fresh discovery in a new recorder process in the
tested setup. [Control matrix and graph evidence](../rmw-agnocast/network-peer/results/match-status.md)

### 2026-11-23 — Follow the manual bridge tutorial in fresh shells

Started the provisioned laptop's Lyrical runtime and prepared awpilot0-stock
peer with fresh Bash processes. Used the shell blocks from steps 1–3 of the
[user tutorial](../rmw-agnocast/TUTORIAL.md), launching both directed gateways
on the native host. The stock peer published PoseArray on /demo/in. Its stock
echo read tutorial_42 and x=42.0 on /demo/out through the local native topic.
A five-second recorder invocation produced nine CDR PoseArray messages. Bag
info reported /demo/out and four seconds between first and last sample. Both
gateways received SIGINT during cleanup. Minimum host MemAvailable was
15,509 MiB. This exercised the existing colcon install in fresh shells;
fresh-machine provisioning and physical two-host deployment remain untested.

### 2026-11-23 — Migrate an existing stock ROS example from a fresh middleware build

Replaced the provisioned-shell walkthrough with a developer migration tutorial.
Its starting point is a working Lyrical Cyclone DDS project. It now includes
dependency selection, the source build, kernel/device checks, a per-project
rebuild, per-process topic selection, a native take check, launch configuration,
directed bridge commands and rollback. The build and migration steps are in
the tutorial itself. Commands are individual shell commands.

Verified in the laptop's Lyrical userspace with fresh build, install, log,
and Cargo output directories under build/migration-guide. Before sourcing the
distribution setup, cleared inherited workspace prefix, library and Python
paths. Used the tutorial's eight package paths and CMake options, one
compiler job and sequential colcon. All eight packages finished in 7 min
23 s. Used the two cached package schemas and Cargo's locked, vendored inputs
from the provisioned laptop. Built the heap hook from the checkout. The
existing device and loaded version 2.4.1 module were reused. Apt/rosdep
provisioning and the optional DKMS installation were not performed on this host.

Built ROS examples commit cc721964a79192e46db0111c0ba9f6a831fc9395 from
source over the new overlay. Both minimal publisher and subscriber packages
finished with the default compiler in 1 min 23 s. Ran their ordinary
publisher_member_function and subscriber_member_function executables first
under rmw_cyclonedds_cpp and then under rmw_agnocast with /topic selected in
each direction. The baseline subscriber logged 17 messages. In the migrated
run all 19 subscriber callbacks had a matching completed native take in the
handoff trace. The observation windows differ; these counts verify delivery.
The plain container peer timed out after three seconds listening directly on
/topic. After manual export it read 'Hello, world! 10' on /dds/topic and a
four-second recording contained seven std_msgs/msg/String CDR samples.
Minimum available host memory during the two builds was 14,323 MiB. The
peer and host shared the laptop kernel; physical two-host deployment remains
unverified. [Self-contained migration tutorial](../rmw-agnocast/TUTORIAL.md)

### Verify reuse of the packaged Agnocast 2.4.1 runtime

Compared the hook and kmod directories with import b1249a6f (upstream
a6034b52). The only diff was a new hook Cargo.lock. The installed host
packages were agnocast-heaphook-v2.4.1 and agnocast-kmod-v2.4.1, both
2.4.1-1. Used the package-owned /opt/ros/jazzy/lib/libagnocast_heaphook.so
(SHA256 cedeec37b527823fa1340e5b5ad3250562d2382ad37cbb1b367077471a502634)
by copying the binary into the Lyrical runner's visible workspace. With
the matching module already loaded and ENABLE_AGNOCAST unset, ran the
ordinary ROS minimal publisher/subscriber binaries from the preceding
migration example on /topic. Observed 15 Hello, world! callbacks and 15
completed native handoffs. Neither runtime component nor the application
was rebuilt for this check. The tutorial now assumes a clean first application
build and reuses the packaged native runtime. Fresh DKMS installation and
package availability for a native Resolute host remain unverified.

### Correct the RMW architecture target

The intended local RMW uses shared memory by default and has no dependency on rmw_cyclonedds_cpp, including for fallback. Source inspection confirmed that the prototype has an explicit ELF dependency, delegated endpoint creation and waits, and selected native payload routes. Relabeled the walkthrough as prototype evidence and recorded an isolated first acceptance test in the bridge plan. Documentation-only correction; no runtime validation was performed.

## 2026-11-23 — Detach the host-local RMW from Cyclone DDS

The previous pilot delegated unselected topics and RMW operations to Cyclone.
Keep 1a7d9b42 as the reference for its Autoware, bridge and timing results.
The replacement owns its context, native topic endpoints, matching and blocking
waits. It uses Agnocast by default for supported topics. Other operations return
an explicit failure. The two old gateway targets assumed a mixed local RMW and
were retired from the build. A separate two-sided bridge remains to be built.

Follow the build and two-process commands in
[the standalone experiment](../rmw-agnocast/standalone/README.md).
The scratch Lyrical prefix excluded Cyclone DDS and its RMW package files.
Generic rcl configuration still selected the distro's Cyclone default on the
first configure. Set the CMake RMW_IMPLEMENTATION cache to the installed Zenoh
provider during bootstrap. The runtime selected rmw_agnocast. The ELF dependency
check found neither provider. Userspace also initially attempted to start the
legacy bridge manager. Suppressing its automatic helpers in standalone mode
allowed both native processes to run with the bridge environment unset.
The installed kernel module and packaged heaphook were reused.

On the laptop the sequential guarded build of agnocastlib, rmw_agnocast and
the probe completed with at least 14406 MiB host memory available. On separate
fresh topics both ordinary and borrowed publication delivered the expected
8192-byte string. Starting without the hook produced an initialization error.
In domain 84, a stock Cyclone echo timed out during successful native delivery.
In reverse, a stock Cyclone echo received the stock writer's control string
while the native reader observed zero callbacks and zero publisher matches
over three seconds on the same topic. The local topic test disables rosout,
parameters and the type-description service. Default node startup, graph and
serialized operations, bridge delivery and Autoware performance remain open.

## 2026-11-23 — Batch take and QoS compatibility in the standalone RMW

Implemented rmw_take_sequence and rmw_qos_profile_check_compatible locally.
A batch reuses the ordinary copy and metadata path under one queue lock so a
concurrent take cannot split it. Validation checks all destination slots before
consuming any sample. The compatibility query uses the same QoS normalization
and admission rules as endpoint creation and checks offered/requested
reliability. The existing native routes implement that directional match.

Reproduce with the build and check.sh commands in the standalone README. In
the Cyclone-stripped Lyrical prefix the sequential colcon build and three
two-process trials passed (ordinary, borrowed and batch). The batch reader
checked three ordered dynamic strings, a two-sample take, publisher metadata,
insufficient capacity and unchanged sequence sizes on an empty take. The QoS
probe checked reliable to best effort, the reverse mismatch and a transient
local profile with a one-byte diagnostic buffer. Both link and process map
checks passed. Minimum observed host MemAvailable was 14596 MiB.

The next default-node blocker is rosout. The installed Lyrical qos_profiles.h
sets its profile to reliable transient-local KeepLast(1000) with a ten-second
lifespan. Include late-reader replay and expiry alongside the C-writer to
C++-reader layout test. The QoS compatibility query alone does not implement
these policies or the corresponding QoS event callbacks.

## 2026-11-23 — Default rosout publisher to native C++ subscribers

The default rcl logging publisher uses the C layout of rcl_interfaces/msg/Log,
including four runtime C strings. The RMW now copies the initialized fields to
a C++ Log when publishing from this C type. C++ readers use the ordinary native
path. This adapter is specific to the C Log writer. It advertises no C loans.

Lyrical's default rosout QoS requests reliable transient-local KeepLast(1000)
with a ten-second lifespan. Native Agnocast exposes transient-local history but
ignores lifespan. The RMW routes by offered durability and reliability, lets
Agnocast replay retained history, and stamps each shared sample with the
publisher's monotonic expiry (zero for unlimited). Readers check expiry both
on admission and before delivering queued samples. The changed shared layout
uses v2 routes to isolate older binaries. A volatile reader subscribes to both
durability routes. Its performance on an Autoware graph needs remeasurement.

Using the Cyclone-stripped build and check.sh in the standalone README, the
ordinary, loaned and batch trials passed. The rosout writer emitted warnings
eleven seconds apart using RCLCPP_WARN before the late reader started. That
reader verified name, level, text, stamp, file, function and line, and printed
late rosout fresh=1 expired=0. A second subscription joined before expiry,
delayed its take for eleven seconds with the publisher still matched, and
printed queued rosout after expiry=0. Minimum host MemAvailable was 14599 MiB.

In the same stripped runtime, launching the project-install binary
examples_rclcpp_minimal_publisher/lib/examples_rclcpp_minimal_publisher/publisher_member_function
with default options reached rmw_create_service and failed with its explicit
unsupported error. Service request/reply and executor readiness are the next
default-node milestone.

## 2026-11-23 — Grouped standalone RMW APIs and migration checks

Qualify the ordinary application and tools path in the Cyclone-stripped
Lyrical prefix. Use the matching Cyclone release only as a source reference
for optional operations. The installed manifest says rmw_cyclonedds_cpp 4.1.5.
The upstream 4.1.5 tag resolves to 74e8047eb717953b31155323bfe137e81caa423e.
Its rmw_node.cpp explicitly returns unsupported for publisher/subscription
allocation init/fini, both DynamicData takes and initialization of a dynamic
serialization provider. These seven functions are deferred here. The installed
Fast DDS DynamicData provider was excluded. nm -D --defined-only on the two
RMW libraries yielded identical sets of 97 exported rmw_ names. Symbol equality
is an ABI inventory. Functional coverage is recorded below and in the
[standalone API table](../rmw-agnocast/standalone/README.md).

The service path uses generated CDR callbacks in C and C++ with Fast CDR.
Private native request routes contain the service type hash and responses go
to the requesting client's GID. The RMW wait set tests client and service
queues under the same lock as subscriptions. Each public graph entity owns a
file lock in its effective UID, IPC namespace and domain. One record describes
a logical endpoint across its native QoS routes. inotify wakes node graph guards
and updates matched, incompatible-type, incompatible-QoS and automatic
subscriber liveliness events. The graph registry holds metadata only. Native
topic objects carry publication identity, sequence, source timestamp and
expiry. Readers assign reception sequence and time on enqueue. C-layout
applications use generated CDR to convert to/from the canonical C++ object.
Existing loans on C++ typed topics continue to use Agnocast.

Follow the standalone README from the repository root to build agnocastlib,
rmw_agnocast and the C++ probes sequentially, then run its check.sh inside
the stripped prefix. The ordinary, borrowed, batched and late/expired /rosout
checks passed. Two concurrent default-option clients completed requests with
opposite Boolean inputs to one server. Each received its own string response.
Graph checks found a single server and its logical type despite private reply
routes. The endpoint probe observed each requested match, incompatible QoS
and incompatible type event, then verified filter admission, callback count,
serialized payload, both sequence numbers and empty network-flow results.

For the stock application check, run check-stock.py from the same README.
The prebuilt unmodified C++ minimal publisher ran with default node options.
An rclpy node received its string and obtained use_sim_time through a standard
parameter service. Stock ros2 bag record wrote the topic using SQLite3.
The check decoded each stored CDR record against the original text. It also
killed the child talker and looked up graph counts and node names again.
Combining recording and abrupt writer exit exposed an invalid kernel reference
release on reader teardown with unread samples. The original member order
destroyed native subscriptions before the RMW queue. Keep native subscriptions
alive through destruction of both queued and outstanding reader loans.

Agnocast exposes no per-reader publish acknowledgement. Reliable acknowledgement
wait, finite deadlines/leases and transport loss counters remain gaps relative
to Cyclone. Seven of its eleven event kinds have native implementations. The
current filter accepts scalar comparisons, and serialized size is bounded-type
only. The graph watcher reports discovered snapshots. Short-lived intermediate
states can coalesce. The v3 native topic layout requires mutually updated
processes. Cross-host gateway and whole-pipeline load results remain separate.

After the teardown fix, the full grouped C++ suite passed. Two consecutive
stock application/recording/crash runs each decoded 12 samples and exited
successfully. The minimum available host memory across these three final
runs was 12523 MiB. No kernel module, heaphook, Bazel or Universe changes
were required.

Moved the working feature and network-flow queries beside the native topic
implementation, and the logger severity setting beside the other middleware-wide
operations. unsupported.cpp now contains seven unconditional stubs. Rebuilt
with the sequential stripped-prefix recipe in the standalone README and reran
check.sh successfully. Comparing sorted rmw_ exports from nm -D --defined-only
before and after gave the same 97 names.

## 2026-11-23 — Fixed-size subscription allocation and native deadline events

Moved rmw_init_subscription_allocation and rmw_fini_subscription_allocation
from unsupported.cpp into the typed topic implementation. Initialization walks
generated C++ introspection to prepare a list of primitive spans, including
nested objects and fixed arrays. Each typed take validates the plan against the
subscription and copies into the caller-initialized message. Dynamic fields,
Buffer members and C-layout conversion remain outside this allocation scope.

For an unkeyed topic with a finite deadline, track the interval from publication
or admission with a steady clock. Timer expiry increments total and delta
counters and signals the standard RMW wait set even in the absence of data.
Requested timers disarm when graph discovery sees no compatible writer. The
new v4 topic header carries the offered period. The graph, compatibility query
and reader admission compare offered and requested periods. Private service
routes reject finite deadlines. Upgrade both peers to the new layout.

Use the sequential build and check.sh commands in the standalone README. The
new deadline_check probe uses a nested geometry_msgs/PoseWithCovariance with
its fixed 36-element array. It checks field equality, rejects a String allocation
and counts taking-thread C++ operator new calls. It excludes an unlimited
writer from a finite reader, checks events during two silent intervals, and
checks steady traffic and writer departure. The other standalone cases cover
ordinary, loaned, batched and serialized transport, rosout, graph and services.
No Fast DDS runtime, DynamicData provider or kernel change is required.

The full isolated suite and two additional deadline/allocation runs passed.
Each run alternated 32 typed single and batch takes and observed zero ordinary
C++ operator new calls on the taking thread after one empty call through each
dispatch entry point. A cold run including first-time dispatch recorded one
allocation. C allocator calls and background threads were outside the counter.
With 180 ms offered and 250 ms requested, each run saw both callbacks wake
the executor during silence, stop incrementing during regular publication,
and fire after the next pause. The reader stopped accruing misses after the
last compatible writer exited. Lowest observed host MemAvailable across these
three runs was 18437 MiB. Deadline matching is enforced at receiver admission;
behavior under heavy incompatible traffic in the underlying native queue and
the cost of graph-backed matched-count queries need load qualification.

## Standalone migration walkthrough and three-LiDAR startup check

At 761e6029, use the five source packages in the [migration walkthrough](../rmw-agnocast/TUTORIAL.md), the released 2.4.1 hook and kernel module, and the same RMW on both ends. Earlier tutorial steps selected individual topics in a Cyclone-backed process. They describe different middleware. The current local graph also serves stock recorders directly. The independent network gateway remains open.

Reused the laptop's patched rclcpp, qualified standalone installation, stock examples and Cyclone-stripped Lyrical userspace. In separate processes with the tutorial environment the C++ minimal subscriber received Hello, world! 0 and 1. Ran the following check in the standalone runtime shell with the hook set:

```bash
python3 experiments/rmw-agnocast/standalone/check-stock.py /ws/build/migration-guide/project-install/examples_rclcpp_minimal_publisher/lib/examples_rclcpp_minimal_publisher/publisher_member_function
```

Python received a C++ sample and completed the parameter request. The stock SQLite recorder wrote 12 decodable CDR messages and killing the talker removed its graph entries. Lowest host MemAvailable during this check was 18673 MiB. These runtime checks reused installed artifacts. The consolidated five-package source build and host package installation were not repeated for the tutorial edit.

For the three-LiDAR replay, launch the actual synchronizer first. In the Cyclone-stripped Lyrical shell from the standalone README, with the prebuilt Universe sync workload available, run:

```bash
source build/agnocast-lyrical/install/local_setup.bash
source build/universe-sync/install/local_setup.bash
source build/migration-guide/install/local_setup.bash
source build/standalone/qualified-install/local_setup.bash
export RMW_IMPLEMENTATION=rmw_agnocast
ulimit -c 0
timeout 12 env LD_PRELOAD=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so build/universe-sync/install/universe_sync_benchmark/lib/universe_sync_benchmark/concatenate_and_time_sync_node --ros-args --params-file src/universe/autoware_universe/sensing/autoware_pointcloud_preprocessor/config/concatenate_and_time_sync_node.param.yaml -p 'input_topics:=[/sync/left,/sync/right,/sync/top]' -p is_motion_compensated:=false -p publish_synchronized_pointcloud:=false -p timeout_sec:=0.04
```

Source the managed-transform-buffer overlay before the workload. Apply the hook directly to the component after the timeout launcher. The node selected its naive matching strategy, then aborted creating its publisher with “standalone Buffer layout not implemented” (exit 134, minimum host MemAvailable 18808 MiB). The RMW rejects Buffer-bearing layouts before constructing a native endpoint. No traffic was injected and output completeness, median/p95, CPU under load and publisher allocations are unmeasured. The [historical synchronizer baselines](../rmw-agnocast/sync-native-results/summary.txt) include native Agnocast, Cyclone and Zenoh. The byte-view row used the previous mixed RMW. Qualify a cross-process Buffer representation with a two-process PointCloud2 payload/lifetime check before timing this pipeline.

Verified the two step 5 commands using stock `ros2 run` in the same Cyclone-stripped Lyrical environment. Both CLI processes inherited the released hook and standalone RMW. The listener received Hello, world! 0, 1 and 2 on domain 171. Minimum host MemAvailable was 18413 MiB. The tutorial now uses the standard launcher for both nodes.

## Reproduce standalone ownership and workload performance before upstreaming rclcpp

Reran the unmodified middleware and applications at 5f72b6ad using the provisioned colcon overlays. The [workload report](../rmw-agnocast/standalone/workload-results/README.md) includes commands, sample counts, CPU and memory scope, latency definitions and all timed frames. An initial attempt to run the historical native comparator with standalone ROS selected waited on its native bridge registrar and timed out. Restored its original native control environment, kept Cyclone physically absent from the standalone runs, and alternated four successful pairs.

Return-on-last-release, the depth-two restart/pressure case, and the standalone ROS suite reproduced. A 10 Hz loaned Path delivered 240/240 frames on each transport with verified object and nested addresses. Standalone/native was 3.24× median and 2.57× p95. The native, Cyclone and Zenoh three-LiDAR controls all completed twice. Standalone reproduced the Buffer publisher failure before traffic. Preserve this baseline before changing either the receive path or cloud representation. Instrument the Path receiver handoff to localize the extra time and qualify a retained PointCloud2 across processes before repeating the Universe comparisons. No Bazel or upstream changes.

## Isolate build configuration in the standalone Path latency gap

Inspected flags.make for both libraries. The standalone qualification build omitted optimization while the native comparator used an optimized Agnocast library. Rebuilt the same standalone sources with Clang -O2 -DNDEBUG in a separate prefix and retained both binaries for paired measurements. The [workload report](../rmw-agnocast/standalone/workload-results/README.md#correcting-the-path-build-comparison) records the guarded build, benchmark commands, individual frame data and limitations. All 720 frames in four three-arm rounds passed. Median/p95 in µs were 44.43/63.07 native, 149.64/211.29 qualification and 77.15/132.62 Release. Treat the earlier 3.24× result as qualification-build performance only.

Separate trace trials split elapsed time at the native queue timestamp, wait return and loan take. On Release, the queue timestamp to wait return took a median 23.61 µs. This interval includes the blocking handoff; attributing it to scheduling alone would require another intervention. Native controls loading the same Release userspace library also remained faster. The optimized build passed standalone/check.sh including ordinary, loaned, batched and serialized traffic, graph, services, deadline and warmed allocation checks. Lowest available host memory during that check was 15914 MiB. No RMW code change or three-LiDAR measurement in this experiment.

## Compare standalone default Release with -O2 and native

Built the unchanged Agnocast userspace library and RMW in a new isolated Release prefix with no explicit optimization override. Both effective compile commands selected -O3 -DNDEBUG. Ran all six orders of the three 10 Hz Path arms serially under the memory guard. Every one of the 1080 frames passed. Native, standalone O2 and standalone O3 pooled median/p95 were respectively 43.40/64.10, 77.85/125.67 and 84.55/145.77 µs. Default Release did not reach the 1.2× reference. Keep -O2 for comparisons with prior results and investigate the blocking receiver handoff next. [Commands, measurements and sampling method](../rmw-agnocast/standalone/workload-results/README.md#does-default-release-close-the-single-hop-gap)

## Change which thread dispatches a ready Path subscription

Reused the verified -O2 standalone build at 64289ec3 and changed only the Path benchmark. Both fixed-reader arms took and dispatched the same loan via rclcpp. Executing on the native arrival thread saved 18.58 µs in pooled median compared with waking a blocked application thread; the median improved in all four paired rounds. Inline was 1.21× native median and 1.05× native p95 in this series. A stock one-worker EventsCBGExecutor reached 1.69× native median in a separate counterbalanced comparison. The intervention supports a substantial handoff cost; inline omits general executor scheduling. No production RMW behavior changed. See the [reproduction, measurements and next blocking-wait test](../rmw-agnocast/standalone/workload-results/README.md#isolate-the-receiver-thread-handoff).

## Adopt plain Release and replay both Path handoff matrices

Changed the default for new local performance builds to plain CMake Release. The native reference build recipe clears its old Release flag cache while retaining its GCC compiler-memory settings. Verified that reconfiguring a minimal cached GCC build replaces -O2 with -O3 -DNDEBUG. The timed native reference used the same Clang Release Agnocast library and patched rclcpp as standalone. The tutorial also uses plain Release. The replay reused the optimized transport build and rebuilt rclcpp and the probe, with every locally timed target verified at -O3.

The fixed-reader comparison reproduced the handoff cost across all four rounds. Inline measured 50.58/90.00 µs median/p95 against native 45.82/69.80 µs. In six general-executor rounds the events executor gave a similar median and higher pooled p95 than the ordinary executor. Keep native comparisons within each series. The benchmark-only inline result motivates the blocking executor-side receive experiment. [Commands, CPU, latency and all 2040 checked frames](../rmw-agnocast/standalone/workload-results/README.md#replay-the-receiver-handoff-with-plain-release).

## Build the standalone AWF callback-isolated executor for the Path comparison

Imported AWF callback_isolated_executor main at 06713baf54be962afe041b2b256671310489fd32 as a squashed subtree. The stock Lyrical configure failed in cie_thread_configurator at the removed ament_target_dependencies command. Use the imported CMake targets from rclcpp, rclcpp_components, generated messages and the thread configurator. Select const-reference shared pointer arguments for executor overrides on rclcpp major 32 or newer as in the Agnocast Lyrical port. These changes preserve the upstream executor scheduling algorithm.

The three CIE packages and both component-container executables built sequentially against the matched Release rclcpp, using Clang 21. The standalone Path probe links callback_isolated_executor only for the CIE experiment. Its standalone CIE arm shuts down the reader process's ROS context after the final callback, so the parent's spin can join the child executors. Upstream package tests and other distributions were outside this latency experiment.

## Compare standalone and bundled CIE with Release rmw_agnocast

The standalone CIE publisher failed before traffic because its callback-group announcement requested KeepAll. Confirmed the same QoS in bundled CIE source. Limited the diagnostic fixture override to the two metadata publisher names, retaining reliable transient-local delivery with depth 16. Both standalone-RMW CIE arms then delivered and retained every Path through the ordinary typed loan interface. Four balanced rounds measured median/p95 in µs of 46.34/71.79 native, 76.02/125.07 ordinary ROS, 84.04/137.02 standalone CIE and 77.93/120.54 bundled CIE. Callback isolation does not close the receiver handoff gap on this workload. For a supported general deployment, settle the metadata-history contract separately. [Commands, qualifications and per-frame evidence](../rmw-agnocast/standalone/workload-results/README.md#callback-isolation-on-the-single-hop-path-workload).

## Block in rmw_wait on native subscription descriptors

Added an opt-in directly polled subscription to the Cyclone-free RMW. Its ordinary rclcpp executor waits on the native descriptors alongside an eventfd for other context notifications. The executor thread acquires the sample and rclcpp retains callback-group dispatch. The existing inline fixture skipped that scheduling step. Both standalone comparison arms use the same plain Release build.

In all six balanced Path rounds, direct wait lowered median and p95 against the receiver-thread control. Pooled median/p95 in µs were 45.60/80.02 native, 85.47/132.02 receiver thread and 78.90/116.42 direct wait. All 1080 payloads and matched addresses passed. A separate mixed wait-set probe exercised finite timeout, guard, simultaneous ready guard and subscription, take without wait, service request, deadline and shutdown. Keep the mode opt-in. Async new-message callbacks on the selected topic and production-scale scheduling still need work. [Reproduction commands, measurements and scope](../rmw-agnocast/standalone/workload-results/README.md#blocking-rmw_wait-on-native-notification-descriptors).

The same Release RMW passed the existing standalone/check.sh suite with the opt-in unset, including copied, loaned, batched and serialized delivery, services, graph events, deadlines and allocation checks. The build recorded at least 12009 MiB of host memory available, the timed matrix 12124 MiB and functional validation 12816 MiB.

## Measure the standalone RMW on the Universe crop and nominal three-LiDAR graphs

The Cyclone-free graph had previously stopped before traffic on a Buffer layout. Added a copy of CPU PointCloud2 into the existing HostCloud shared representation, then restored the CPU message at take. The next launch identified a second Buffer-bearing endpoint, ConcatenatedPointCloudInfo, which includes a byte sequence for matching strategy configuration. Added serialized metadata on its own Agnocast route. Both types disable application loans and content filtering. A check of typed and raw ROS operations from Python exercised all four publish/take combinations. It and the standalone regression suite passed in the distribution with Cyclone removed. The new RMW built with the memory-guarded one-job plain Release colcon recipe. Universe source remained unchanged.

Two opposite-order matrices verified 480 crop frames and all 240 synchronized clouds with associated metadata. On the original two-edge crop, standalone/native was 2.64× median and 1.80× p95. On full three-LiDAR groups it was 2.10×/2.09× with the receiver thread, or 2.01×/1.73× with direct wait only on the final output. Partial groups were dominated by the configured 40 ms timeout. Native used 60 synchronizer input views per launch; standalone processed 60 copied inputs. Keep these results as the standalone CPU copy baseline. Restore and independently verify receiver views and publisher loans before attributing the historical performance difference to middleware detachment. [Commands, matrices, raw measurements and limitations](../rmw-agnocast/standalone/workload-results/README.md#cyclone-free-universe-cloud-transport).

## Restore standalone PointCloud2 subscriber views and publisher loans

Reused the existing reader-local HostCloudView backend and the historical writer mapping check in the Cyclone-free RMW. An explicitly accepting typed subscriber can retain point bytes by holding its Agnocast sample, native registrations and node through final release. The ordinary executor still owns callback dispatch. An opt-in CPU publisher can borrow a PointCloud2, fill it and publish. The wire object moves only a vector owned by the writer mapping; the private-vector case copies. No Agnocast kernel, heap hook or Universe implementation change was needed.

The two-process view and loan contracts passed address identity, independent mutation of a cloned message, history eviction, ROS shutdown and final release on a different thread. The loan contract included cancellation and exactly one private-copy fallback. The existing ROS suite and the C and serialized cloud probes passed. Four counterbalanced crop rounds verified 960 frames. Copy, view, and loan-plus-view medians were 0.913, 0.479 and 0.442 ms, against 0.357 native. Borrowing improved median and raised p95 in all four paired rounds. Two opposite-order three-LiDAR rounds verified 288 clouds and metadata. Changing only the synchronizer to views reduced complete-group median from 6.331 to 5.596 ms, while also loaning its output gave 6.254 ms. Native was 2.437 ms. Leave both mechanisms opt-in; the remaining source and crop edges still copied on that graph. [Reproduction, resource limits, raw frames and control tables](../rmw-agnocast/standalone/workload-results/README.md#retained-cloud-views-and-publisher-loans-in-the-standalone-rmw).

## Isolate retained input views at all three Universe crops

Reused the same buffer-capable crop library in a single ROS component container for both standalone conditions. Explicit typed subscriptions changed only their accepted point-byte backend. The view build checks the backend at each crop invocation; the sink verified all three sensors' point contents, transforms and metadata. The synchronizer kept retained inputs and ordinary publication throughout. Four opposite-order pairs and a four-pair repeat gave complete-group medians of 5.568 ms for CPU inputs and 5.581 ms for views. Native measured 2.508 ms in four control launches. A single slow view launch raised pooled p95 to 11.328 ms; the four-pair repeat gave 6.972 ms versus 7.081 ms for CPU inputs. Every one of the 576 timed outputs and 48 additional diagnostic outputs passed. The same-frame interval from the start of third publication to sink entry measured 4.850 ms with crop views versus 1.764 ms native. Keep crop views optional. Next localize the remaining delay at crop and synchronizer callback boundaries. [Reproduction, stage profiles, control matrix and raw samples](../rmw-agnocast/standalone/workload-results/README.md#retained-inputs-at-the-three-universe-crops).

## Require O3 for subsequent colcon performance measurements

The previous three-LiDAR comparison reused existing -O1 crop and synchronizer overlays. Early PCL builds switched from GCC to Clang to stay inside the 1200 MiB cap. The journal provides no comparison establishing that Clang requires -O1. Both crop-input arms used the same binary, but the absolute results belong to that mixed-optimization configuration.

Updated the experimental build recipes that specified lower optimization to select -O3. Added a native mode to build-pipeline.sh for rebuilding the native fixture under the same policy. The standalone Universe timing launchers now check the last optimization option in generated flags.make files for the relevant application targets and Release transport overlays. The three-LiDAR controls resolve their local Agnocast and rclcpp libraries from the checked overlays. Distribution packages retain their packaged build settings. Keep builds sequential under the existing memory guard; record a memory failure before considering any exception.

Verified shell syntax and that check-universe-o3.sh lidar --crop-inputs rejects the existing -O1 crop fixture before launch. This updates the policy for future runs. No workloads were rebuilt or timed for this change. Prepare the fixtures for the next matrix in the guarded Lyrical shell using experiments/buffer/build-universe-lyrical.sh, then experiments/rmw-agnocast/build-pipeline.sh, then the same pipeline build script with the native argument. Use commit 362c81e9 to replay the historical crop-input configuration.

## Localize the O3 three-LiDAR gap to the crop debug publishers' matched count

Rebuilt the measured local Universe fixtures at -O3 with Clang 21, under the existing sequential memory guard. Timed identical typed crop binaries with the ordinary ROS executor on Cyclone and standalone. Four alternating-order rounds measured complete median/p95 of 5.779/7.380 ms standalone and 3.101/3.718 ms Cyclone. Native Agnocast and Zenoh controls measured 2.538/3.650 and 2.847/3.223 ms. The separate stage traces showed that left/right crop callbacks occupied 3.411 ms of the 3.451 ms standalone interval between third publish return and top crop entry. Cyclone's corresponding intervals were 0.406/0.461 ms.

Inspected FilterBase and BasicPublishedTimePublisher after seeing delivery to the synchronizer overlap the tail of the standalone crop callback. Each crop publishes then queries the matched count for its unused debug output. Standalone takes a graph snapshot from filesystem leases on each such query. Timed only those three count calls and compared normal queries with a fixture-only reuse of zero, retaining live checks at the start and end. Live counts took a median 1.642 ms standalone versus 0.33 µs Cyclone. Suppressing the repeated queries reduced complete median/p95 from 5.817/6.748 to 2.505/3.428 ms on standalone. All 720 output groups passed across the stage and intervention series. Keep dynamic graph correctness as the acceptance condition for a future matched-count optimization. [Commands, raw data, stage definitions and memory results](../rmw-agnocast/standalone/workload-results/README.md#o3-three-lidar-stage-comparison-and-matched-count-intervention).

## Restore three-LiDAR performance with live matched counts

Repeated file opens and lease inspections on the crop callback path accounted for most of the standalone regression. Implemented a per-node snapshot of public publisher and subscription records. Both matched-count APIs synchronously poll a dedicated nonblocking inotify queue before using the snapshot and filter by topic, type and offered/requested QoS. Registration precedes the initial scan. Publishing or deleting a lease invalidates the snapshot. Process death closes the writable lease and generates a close-write event; the next scan drops unlocked records. Queue overflow invalidates the snapshot, and an unavailable watch falls back to fresh scans. The discovery worker retains its own event queue. The wire protocol, application API and executor are unchanged.

The stripped Lyrical suite passed, including an added two-process test that warms both count paths, checks incompatible QoS and types, joins a remote peer, creates and removes a second local match, and verifies counts immediately after graceful exit, SIGKILL and restart. The O3 build had 10562 MiB minimum available, the functional suite 10185 MiB and the sequential 26-launch timing matrix 10059 MiB. The three-LiDAR graph delivered all expected clouds and metadata. The standalone complete-group median/p95 fell from 5.779/7.380 to 2.516/3.416 ms with real queries enabled. Native measured 2.447/3.639 ms in the new rounds. Stable-graph count queries dropped from a median 1642 µs to 3.732 µs. The laptop result clears the 1.2× engineering milestone for this workload. Sustained churn, watch exhaustion and queue overflow were not benchmarked or fault-injected. [Reproduction commands, controls and raw samples](../rmw-agnocast/standalone/workload-results/README.md#live-matched-counts-on-the-three-lidar-graph).

## Replay the standalone functional checks, Universe graph and standalone CIE Path

Tested 01deed91 with the stripped Lyrical functional and ownership suites, stock app and bag recorder, then repeated the nominal O3 Universe matrix. Added --replay-cie to bench-path.sh to alternate the native and standalone-CIE readers with the fixed poll-install RMW. The historical --compare-cie harness selected the older o3-install RMW. Verified current Release flags and overlay selection, keeping the native control and CIE probe binary matched.

All functional checks passed. The nominal Universe graph delivered 528/528 groups and reproduced 1.04× native median and 1.00× p95. The single-hop 10 Hz Path delivered 480/480 frames and reached the requested pause point: 1.76× native median and 1.56× p95, with all four round pairs above 1.2× on both metrics. The existing bridge requires the mixed prototype. No standalone bridge qualification or performance inference follows from that historical fixture. [Commands, remaining rows, and raw data](../rmw-agnocast/standalone/workload-results/README.md#regression-replay-of-standalone-revision-01deed91).

## Trace the 10 Hz Path receiver handoff with standalone CIE

On the same fixed O3 standalone RMW, compared the native reader, the ordinary standalone CIE reader and the same CIE with /path_latency selected for blocking direct wait. Enabled native epoll and completed-loan timing in a private reader library. Joined RMW queue and RCL wait/take times to the actual message address and callback entry; a second batch split the wait at the blocking primitive and rmw_wait return. Both batches included uninstrumented controls in both launch orders. All 1,440 frames passed across 24 launches.

Native took a median 1.02 µs from native loan acquisition to callback; ordinary CIE took 34.18 µs. In the detailed trace, queue admission timestamp to the CIE worker returning from its condition wait took 21.73 µs. Direct acquisition by the worker brought uninstrumented median from 78.88 to 63.43 µs, versus native at 42.85 µs. One of four paired median comparisons reversed. The p95 remained well above native on both CIE paths. Trace timings localize the interval; native traced p95 also included a large pre-epoll tail. Keep the runtime default pending more evidence. [Commands, individual frames, attribution limits and next A/B](../rmw-agnocast/standalone/workload-results/README.md#where-the-10-hz-standalone-cie-path-spends-its-time).

## Dispatch the exact ready native subscription in the standalone blocking wait

Implemented a reader opt-in for the existing poll-topic mode. Cache each private registration by notification fd at reader startup. On POLLIN, receive from each signalled route under the reader acquisition lock using Agnocast's normal receive and continuation functions. rclcpp still dispatches public callbacks. Verified independent take, guard/data, RPC, deadline, shutdown, and two coalesced bursts spanning multiple kernel receives. The normal and new paths both passed the stripped wait suite.

Two six-order uninstrumented batches on the 10 Hz Path with standalone CIE measured 63.45/102.07 µs median/p95 for the original blocking path and 60.46/96.90 µs for ready-route dispatch. Native measured 40.09/59.00 µs. The four trace launches confirmed removal of the inner epoll lookup on every treatment frame and a lower ppoll-to-loan median in both orders. All 2,400 frames passed their ownership and payload checks. The confirmation batch had a median benefit of only 0.48 µs, so keep the switch experimental. The remaining queue-to-wait-return interval is a candidate for a wait-set bookkeeping A/B. [Commands, raw evidence, run caveat and resource measurements](../rmw-agnocast/standalone/workload-results/README.md#acquire-the-loan-from-the-route-reported-by-ppoll).

## Test notification descriptor lifetime in the mixed blocking wait

Added two opt-in reader modes to the colcon prototype. AGNOCAST_RMW_REUSE_WAIT_FD=1 registers one descriptor lazily for the mixed wait set's lifetime. The drain value clears outstanding notifications before each mixed wait checks readiness. The functional probe counted descriptor ownership across repeated waits and destruction, injected idle notifications, and passed guard/data, coalesced routes, service, deadline and shutdown checks in the stripped runtime.

On the 10 Hz O3 Path with standalone CIE and ready-route acquisition, two all-order batches measured 61.48/100.45 µs median/p95 with per-wait descriptors and 67.23/138.28 with retained descriptors. Native measured 43.25/66.45. Reuse shortened the traced queue-to-rcl_wait-return median from 12.07 to 5.92 µs. It also generated one extra context-only poll per timed frame. Draining on entry eliminated that poll and measured 59.97/92.71 µs versus 67.25/132.25 for plain reuse in a separate six-order batch. Native measured 44.41/211.17 there. Keep the default and compare it directly with drained reuse. The follow-up excludes an interrupted batch and includes a successful retry after one unexplained native loan-release failure. [Commands, frame data, poll counts and limitations](../rmw-agnocast/standalone/workload-results/README.md#reuse-the-mixed-wait-sets-notification-descriptor).

## Compare drained descriptor reuse directly and split the Path latency at publication

Ran two balanced 10 Hz batches followed by an interleaved 10/50 Hz comparison on the laptop with the Release O3 Path probe. Added writer-only timestamps around the shared Agnocast publish_core call and matched them to the reader loan. All 6,000 frames passed across 100 sequential launches. At 10 Hz drained reuse lowered median/p95 from 64.07/125.81 to 58.02/98.78 µs in the primary series. Native measured 44.49/73.34 µs. The 50 Hz crossover retained a 10.16 µs median gap and a 2.02× native p95. Trace medians place the largest positive difference between the writer returning from publish_core and the reader observing wake. A second difference remains between acquiring a loan and entering the callback. Keep the drained path opt-in and isolate reader wake timing next. [Commands, frame data and attribution limits](../rmw-agnocast/standalone/workload-results/README.md#drained-waits-at-10-and-50-hz-on-loaned-path).

## Replay the three-LiDAR Universe graph with standalone CIE

Added an optional O3 standalone AWF CIE launcher for the existing synchronizer component and reused the Path fixture's bounded CIE announcement override. Ran 16 ordered, memory-guarded launches at 20/20/10 Hz. All 384 expected groups and metadata passed. Complete-group default standalone/native ratios were 0.91× median and 0.97× p95. Exact-route blocking with drained reuse on the top input gave 0.93× and 1.00×. The single-hop p95 penalty did not reproduce end to end. Whole-launch CPU was 2.522 seconds for standalone default against 1.840 for native. Retain the default and defer further wait tuning for this graph. [Fixture settings, commands, measurements and limitations](../rmw-agnocast/standalone/workload-results/README.md#standalone-cie-on-the-three-lidar-synchronizer-at-double-rate).

## Comprehensive replay stops on the two-edge Universe crop median

Resumed after the double-rate three-LiDAR pass. Added a standalone AWF CIE crop fixture executable reusing the existing announcement QoS override and verified the effective O3 flag. Ran the ordinary transport matrix and both stock and CIE ownership matrices in the guarded Lyrical environment. Verified all 2,400 frames. With CIE, retained views took 0.510 ms median against 0.364 ms native and exceeded the 1.2× milestone in each of four paired rounds. Loaned outputs took 0.477 ms median. Their high pooled p95 was concentrated in one launch. Stock retained views also reproduced the median gap in every round. Pause the remaining scheduling and graph-churn workloads at this deviation. [Reproduction commands, comparison tables, data and limitations](../rmw-agnocast/standalone/workload-results/README.md#two-edge-universe-crop-regression-after-the-standalone-cie-synchronizer-replay).

## Tune the standalone CIE two-edge crop and trace the source publication

Compared ordinary publications with retained views, conventional publisher loans, payload-scoped borrowing, exact-route blocking on both cloud readers and borrowing only at the source. All runs used Release O3 on the laptop with the original native executor and standalone CIE crop. Verified all 4,680 frames across 78 sequential launches. Source-only borrowing shortened the traced interval before publish_core from 35.1 to 5.8 µs, but six-order uninstrumented medians were 444.2 µs ordinary and 444.8 µs source-only, against 360.0 µs native. The two-round confirmation measured 504.7, 514.2 and 368.5 µs respectively. No stable end-to-end benefit justified enabling a treatment. The remaining traced interval from core return to crop entry was 67.5–72.7 µs standalone versus 34.9 µs native. Trace reader wake, take and dispatch separately before changing that path. [Workload, all arms, stage measurements, commands and limits](../rmw-agnocast/standalone/workload-results/README.md#tune-the-two-edge-crop-with-matched-writer-and-reader-timing).

## Follow the two-edge crop miss through reader attribution and independent tuning replays

Updated the [tuning pause condition](README.md#performance-tuning-and-pause-condition). A missed milestone triggers the next evidence-backed experiment. The reader trace joined native writer entry IDs and addresses to Agnocast loan acquisition, RMW queue timestamps, rcl wait and take, and crop callback entry. In two independent forward/reverse trace batches ordinary views took 37.9 µs from loan to callback, compared with native at 2.3 µs. The full ROS take took 5.3 µs. Blocking directly on the crop input reduced the worker handoff. Switching standalone CIE's mutually exclusive groups to a single-thread EventsCBGExecutor gave no end-to-end improvement and reported a shutdown-callback removal error in six launches.

Combined the crop-only direct wait with scoped payload allocation and standard ROS publisher loans at both edges. In the first two unrestricted batches it beat either intervention alone on median in all eight paired rounds. Across four independent unrestricted comparisons, the same combination measured 434.6 / 752.3 µs median / p95 against native at 357.3 / 642.2, or 1.22× / 1.17×. One batch reached 1.30× median, one reached 1.25× p95. Whole-launch median CPU was 0.679 seconds versus native 0.588. Source-only borrowing with a direct crop wait reduced tails but measured 1.27× native median twice. Keep the original standalone CIE worker and retain the combined mode as an opt-in workload profile. [Implementation choices, commands, compared arms and limitations](../rmw-agnocast/standalone/workload-results/README.md#trace-and-tune-the-two-edge-crop-reader).

The final CPU-placement check used disjoint pairs of physical cores per process in one L3 domain. The combined profile/native ratios were 1.17× / 1.02× and 1.21× / 1.22× across the two laptop domains. Keep placement optional. All 9,360 frames in 156 accepted launches verified, with at least 13,176 MiB host memory available during launches. Close this crop tuning round at the approximate engineering milestone. The remaining comprehensive Universe checks start with pressured scheduling and graph churn during delivery.

## Complete the pressured Universe graph and live component churn replays

Resumed from f3af2723 on the Lyrical colcon laptop. Added sequential Release pressure and component-churn matrix runners, startup handling for an inherited heap hook through taskset, and verification of per-frame pressure data. The initial pressured standalone launch failed during Agnocast process registration before the first frame. Relocating the hook from the affinity launcher to its target allowed the full fresh matrix to finish. No middleware change was required.

All 12 pressure launches delivered 32 clouds with metadata and 32 outputs at each region. During the two simultaneous CPU-bound callbacks, standalone/native near crop ratios were 0.99× median and 0.87× p95. Far crop ratios were 1.13× and 0.82×. Standalone used 5.58 versus 4.54 median CPU seconds per graph launch. All six live component replacement launches passed, with continuous 20 Hz raw delivery and complete steady loaded windows. Native static composition supplies no equivalent component-service baseline. This closes the two pending Universe regression workloads. The standalone bridge remains a separate qualification task. [Reproduction commands, configuration and measurements](../rmw-agnocast/standalone/workload-results/README.md#pressured-three-lidar-delivery-and-live-component-replacement).

## Four-stack benchmark on the standalone middleware at 524ad8a37

Reran the Release Path, two-edge and branched crop, nominal/double-rate three-LiDAR, jitter, region pressure, overflow, depth and freshness, dynamic components, ownership/API checks and sustained cluster/tracker/recorder fixtures on the laptop. The native Path reader now explicitly uses bundled CIE. DDS and Zenoh carry the same serialized Path payload. The two independent 10 Hz Path batches confirmed a median and p95 miss; the independent repeat gave 1.38×/1.41×. Two-edge crop gave 1.27×/1.39× at 10 Hz. The basic three-LiDAR and both-crop branches were closer. Two attempts at the sustained standalone workload failed before delivery on the nested Buffer in DetectedObjectsWithFeature; all six sustained control runs delivered and recorded 600/600. The first priority is general nested Buffer serialization; targeted repeat latency decides the next full rerun. [Four-stack report, exact commands, failure records and frame samples](../rmw-agnocast/standalone/workload-results/final-524ad8a37/README.md).

## Carry enclosing Buffer messages over standalone native shared memory

The frozen four-stack benchmark failed at subscription creation on DetectedObjectsWithFeature in two runs. Reuse the existing generated-CDR byte representation whenever the introspected enclosing message contains a Buffer; keep top-level PointCloud2 on its specialized path. The route stores serialized bytes in the Agnocast shared pool and disables typed loans. C and C++ endpoints retain their application-specific generated codecs. No kernel, heap hook, DDS runtime or generic raw object copy is required. A second fixture issue surfaced after endpoint creation succeeded: resolving the tracker prefix before selecting the standalone RMW invoked the unavailable Cyclone plugin in the stripped distro. Resolve prefixes after selecting the transport and propagate lookup errors.

Rebuild with the guarded Lyrical runner and standalone/build-poll.sh, then run standalone/check-nested-graph.sh with a fresh worktree-relative output directory. Focused Python typed/serialized publication and both typed/raw readers verified empty, multiple and populated nested clouds. Existing ownership, stock, poll, API and pressure checks passed. Both 600-frame three-LiDAR → C++ cluster → Python adapter → C++ tracker runs passed the stable track checks and recorded/read back 600/600 full clouds locally. The initial run stopped on the launcher prefix issue; the two complete graph replays followed its correction. [Per-frame tracking measurements and bag-readback results](../rmw-agnocast/standalone/workload-results/nested-2b40ab7c6/result.txt).

## Test wait-set storage, take locking and self-notification against native bundled CIE

On top of 773a1ae66, tested two targeted middleware changes with four alternating-order native/standalone pairs at 10 and 50 Hz for nested Path and two-edge crop. The first reused per-wait-set storage and combined the readiness/take lock. The second also skipped writing an eventfd on the same wait thread already acquiring the loan. Retained the exact candidate diffs and repeated the second in reverse workload order. Each candidate passed the functional checks. Across candidates, repeat and restored control all 7,680 frames were verified. The 10 Hz Path median remained a repeatable miss: the second candidate measured 1.12× then 1.58×. Its 10 Hz crop median was 1.23× then 1.26×. Removed both candidates from the active middleware, rebuilt the accepted fix and repeated functional and performance checks. At 10 Hz restored Path was 1.59× median and 1.05× p95. Pause here for the requested review before triggering a new full regression. [Methods, candidate diffs, absolute results and per-round ratios](../rmw-agnocast/standalone/workload-results/tuning-773a1ae66/README.md).

## Standalone manual gateway for the three-LiDAR recorder and peer ingress

Built agnocast_cyclone_gateway as a separate colcon package. The former route_bridge depended on mixed Cyclone/native handles, which cannot connect the independent RMWs. The new supervisor launches one worker per RMW and relays serialized ROS samples across a private socket. The native-only graph ran in the existing stripped Lyrical installation. Cyclone and the stock recorder ran across the laptop Docker network. No application or RMW source change was required. Reused installed ROS interfaces for both PointCloud2 and PoseArray. Local endpoint locks protect duplicate destinations and direct reciprocal routes. Parent-death signals clean up workers even if the supervisor cannot run its shutdown handler.

Follow the [build, peer preparation and exact replay commands](../rmw-agnocast/manual-gateway/README.md#replay-on-the-provisioned-laptop). The implementation passed the sequential colcon build. The hardened matrix exercised conflict, ingress, absent, idle, active, late, restart, crash, active, idle and absent in that order. A separate ros2 run replay exercised ingress, active and crash. Both ingress runs validated 48/48 varying-length messages. Every graph verified 60/60 local outputs. Three steady exports recorded all 60 clouds per launch with decoded content equality. The idle reader took zero. Late attachment recorded 25 contiguous clouds. An orderly restart recorded 43 and abrupt restarts recorded 42 and 43, with delivery resuming before the end of the stream. All tested graph runs retained at least 13,172 MiB host memory available in guard samples. See the [per-frame and launch data](../rmw-agnocast/manual-gateway/results/launches.csv) and migration tutorial step 7. The remaining manual hardening priority is stalled or disconnected peers under sustained load. Physical two-host verification and automatic process ownership remain separate.

## Preserve the manual export during a slow or disconnected Cyclone reader

On the standalone three-LiDAR graph, suspended the prepared peer recorder and lowered its network interface in separate sequential runs. The original export survived two short recorder suspensions (47/60 peer, 60/60 local each). One partition recovered with 35/60 peer. In a second partition, Cyclone stopped draining the local socket. The native source callback reached its three-second sendall timeout part-way into a frame and the supervisor exited. The local graph completed 60/60. A failed harness run also left a test recorder alive, which kept demand asserted in the next writer-stall attempt. Closed the identified test-owned recorder and added failure cleanup. The harness now restores the remote process or interface before readback.

Changed the export to send complete frames from a dedicated thread with one sample in flight and one replaceable pending sample. A permanently slow destination can lose old waiting samples without blocking the native callback. This is a volatile export policy. Import retains its original forwarding behavior. Rebuilt only agnocast_cyclone_gateway using the colcon command in the [gateway experiment](../rmw-agnocast/manual-gateway/README.md). No RMW, application, or Cyclone change.

The [pressure replay commands](../rmw-agnocast/manual-gateway/README.md#recorder-stalls-and-isolated-network-loss) use the same stock peer and guard as the prior entry, plus the existing standalone perception/tracking workload. In the 600-frame run the local bag verified 600/600, the tracker verified 596/596 steady outputs, and the peer recorded 520 including the final frame after the eight-second suspension. Both gateway workers forwarded all 600 without queue overwrites. A separate four-second suspension of the gateway DDS worker forced queue replacement: 38 overwritten, 22/60 delivered to the peer, all 60 verified locally. Lowering and restoring the peer link yielded 35 and 34 valid clouds in two runs without restarting a process. Each run checked decoded content and recovery through the final sequence. See [per-run delivery, fault duration and memory](../rmw-agnocast/manual-gateway/results/pressure.csv). Temp bags remain under ignored build outputs. Same-laptop network namespaces share the host clock and kernel. Longer operation, larger payloads and physical links remain separate qualification.

The first long run missed ten additional clouds before the stop window; a recorder from the failed harness had also required cleanup during startup. The experiment does not establish a cause for those ten. Repeated with a clean peer and the final take counter. The uninterrupted control recorded 600/600 on both sides. The eight-second suspension repeat recorded 530/600 on the peer, all 70 missing stamps inside the suspension window, zero missing after resume, local 600/600 and tracker 596/596. Both long fault runs forwarded 600 without any export overwrites. Peak sampled gateway RSS across the long cases was 174.4 MiB. A second deterministic writer stall again took 60, forwarded 22 and reported 38 replacements. The third partition recovered with 33/60 on the peer. The regression cases also passed for active delivery (60/60), idle (zero native takes), late attachment, reverse ingress (48/48), gateway restart, supervisor SIGKILL and route conflicts.

## Extract the native topic endpoints from rmw.cpp

Moved the shared Endpoint, Writer, Reader, poll executor and wait-route helpers into private endpoints.hpp and endpoints.cpp. The package still installs only its existing public header. Field declaration order, including the relative lifetime of reader registrations and queued/held loans, follows the original implementation. rmw.cpp retains the public topic RMW entry points and message-copy logic. Clang 21 requires the hidden visibility attribute on the inner namespace declaration rather than on a nested-namespace definition.

From the provisioned worktree, rebuild the selected Release -O3 overlay with one job and run the existing probes against that overlay in the Cyclone-stripped Lyrical userspace:

```bash
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/standalone/build-poll.sh
export BUFFER_RUNTIME_ONLY=1
experiments/buffer/run-lyrical.sh bwrap --ro-bind / / --dev-bind /dev /dev --bind /ws /ws --bind /tmp /tmp --ro-bind /ws/build/standalone/distro /opt/ros/lyrical --chdir /ws bash experiments/rmw-agnocast/standalone/check-poll.sh
experiments/buffer/run-lyrical.sh bwrap --ro-bind / / --dev-bind /dev /dev --bind /ws /ws --bind /tmp /tmp --ro-bind /ws/build/standalone/distro /opt/ros/lyrical --chdir /ws bash experiments/rmw-agnocast/standalone/run-universe.sh --ownership
```

Compared sorted rmw_* names from nm -D --defined-only on the installed library before and after the build. All 97 names matched. Four wait modes passed, including stale and simultaneous wakeups, RPC, deadline and shutdown. Cross-process ordinary, loaned and batch paths, late rosout, concurrent service clients, graph events, filters, serialization and deadline disarming passed. PointCloud2 views passed retention, mutation and final release in both ownership modes, including empty and padded clouds through typed and serialized take. The publisher-loan probe reported eight loans and one private copy. This was a functional regression run; latency was not measured.

## Qualify simultaneous manual export and import on the laptop

Used the colcon gateway and standalone RMW from the endpoint refactor, the three-LiDAR crop/synchronizer graph and the stock Cyclone peer. Launched one manual gateway per direction under the existing host memory guards. Extended the pose fixture to span the entire export fault and timestamped verified receipts. The [exact replay and measurement definitions](../rmw-agnocast/manual-gateway/README.md#simultaneous-export-and-import) use the prepared peer. Its first preflight found the container stopped. Started it for the matrix and stopped it afterward.

Ran active, DDS writer stall, export restart, restart, stall and active sequentially. All six local graphs verified 60/60 clouds. Both controls recorded 60/60 at the peer. Both stalls recorded 22/60 and both restarts recorded 43/60, including the last cloud. Every import witness verified 240/240 sequenced poses with their expected payloads. During the export stalls it verified 124 in each fault interval, and during restarts 53 and 52. Healthy export workers consumed 0.473 and 0.495 CPU seconds; the concurrent import workers consumed 0.182 and 0.187. Across all six launches sampled peak RSS per route was 164.2–166.6 MiB export and 154.9–155.5 MiB import (summed process RSS includes shared pages). [Results](../rmw-agnocast/manual-gateway/results/dual.csv). This qualifies the manual laptop pilot for distinct directed names with a shared domain. Automatic ownership, physical two-host delivery and a lossless remote archive are outside this qualification.

## RMW-triggered ownership of a configured gateway route

Added an optional startup hook in rmw_init. An opted-in context creates a CLOEXEC lease and spawns the separately installed gateway executable to pass that lease to the owner. The helper uses the actual RMW context domain. The optional gateway serializes election for equivalent route settings, checks control-peer credentials and acknowledges the context after both ROS endpoints initialize. The RMW requires no gateway or DDS library for its default path. Existing endpoint locks refuse incompatible destination owners. The automatic supervisor outlives the first application, closes after its last lease disappears, and leaves a matching manual owner under operator control.

Built the O3 poll overlay using experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/standalone/build-poll.sh, then built the gateway with the separate colcon package command in the manual gateway README. Used the [ownership replay](../rmw-agnocast/manual-gateway/README.md#opt-in-to-startup-from-an-rmw-context) with fresh directories auto1 through auto6. In auto1 the automatic traffic check passed, but the manual successor hit a route lock after DDS had already removed the previous publisher. Discovery disappearance precedes supervisor teardown. Added a pidfd exit check to the automatic lifecycle witness before beginning the independent manual scenario.

Five subsequent paired runs passed, including the final credential check. Each automatic run elected one owner and delivered exactly 40 ordered messages across starter exit, with both contenders winning in different trials. Each manual run delivered 40/40 through a pre-existing supervisor that survived both context finalizations. The last two runs also rejected a context requesting a different QoS depth while preserving the manual route. On the final build the guarded pair retained at least 14,835 MiB of available host memory. The default-mode stripped-runtime check-poll.sh regression passed all four wait configurations and existing topic, service and deadline checks. This validates one configured export with a stock loopback Cyclone reader on the laptop. Crash recovery for already-running contexts, simultaneous manual startup during teardown, and automatic route selection still require work.

## Recover the configured automatic export while native applications stay alive

On the laptop, retained the single configured native String export and loopback Cyclone witness from the previous ownership experiment. The two ordinary rclpy publishers now send throughout the fault. Initially, simultaneously paced publishers could overwrite each other's waiting sample in the bounded export, so waiting for a particular sequence could time out before fault injection. Staggered the two 20 Hz streams by 25 ms and triggered after the witness had observed at least ten samples per publisher. With the executable from 299170c7d (git show 299170c7d:src/agnocast_cyclone_gateway/gateway.py into an executable file, passed through TEST_GATEWAY_EXECUTABLE with TEST_OWNER_CRASH=legacy), both publishers continued to completion and the dead owner was never replaced.

The helper now negotiates a recoverable lease for automatic ownership. Participating contexts wait for closure, reuse the existing startup election and exit their monitor at context finalization. The helper's executable path, domain and environment are retained; the route configuration file must remain stable. Manual owners and clients using the original handshake retain their previous lifetime behavior. The default local-only path needs no monitor thread or helper process.

Rebuilt the poll Release overlay and gateway sequentially as in the preceding entry. Ran the [crash and retry-limit replay](../rmw-agnocast/manual-gateway/README.md#recover-an-automatic-owner-after-supervisor-loss) three times on the final build for crash and once for each control. Exactly one replacement per crash. Both publisher streams resumed in order, with unique sequence IDs and their final ten consecutive samples verified. The Cyclone witness received 224, 221 and 220 of 240 published messages. Time from kill to fresh delivery was 425.4, 507.6 and 525.2 ms. Local memory guards reported at least 14,409 MiB host memory available in the three trials. After four consecutive kills with both contexts live, each logged exhaustion after three replacement attempts. See [per-run results](../rmw-agnocast/manual-gateway/results/owner-crash.csv). These are volatile stream gaps and recovery observations for one laptop route. Simultaneous finalization during a slow bootstrap, route reconfiguration and physical multi-host recovery remain unqualified.

The final manual-stop and previous-gateway controls each delivered the 20 pre-kill messages only. The original automatic and manual starter-exit scenarios delivered 40/40 each. The feature-disabled Cyclone-stripped check-poll.sh regression passed, including the wait modes, native topic and service exchanges, graph events and deadlines.

## Last-context departure versus successor startup

On 6eb089fdb, overlapping two contexts worked. Suspending one old endpoint during real teardown reproduced ConnectionResetError in the successor's join helper and a failed rmw_init. The retiring supervisor still listened while it waited for worker exits. It could accept a connection into the backlog after leaving its lease loop. Starting a candidate immediately could also encounter the old endpoint locks.

The gateway now closes its admission socket before waiting for its workers and holds a configuration-scoped exclusive file lock through release of the old route locks. Launchers take that lock shared for the claim, with an eight-second acquisition budget. Active owners continue to reject duplicate route ownership. The join helper retries a connection that closed during the handshake within its existing startup deadline. No RMW change. Built only agnocast_cyclone_gateway with the sequential colcon command from the manual gateway README.

Ran the [handoff fixture](../rmw-agnocast/manual-gateway/README.md#hand-off-a-route-as-the-last-context-exits) on the guarded laptop loopback setup. Final matrix order: overlap, overlap-manual, drain, manual-first, auto-first, successor-first, successor-first, auto-first, manual-first, drain, overlap-manual, overlap. Then ran six ordinary race cases without suspending a worker, releasing the two applications from the same marker. Across all 18 runs, the receiving Cyclone application verified 40/40 unique ordered messages per run. In the four races with both candidates started during held cleanup, the manual owner won once and the automatic owner won three times. All six ordinary barrier cases elected an automatic successor. pidfd checks verified original and successor supervisor and worker exit, including operator stop of manual winners. See [trial results](../rmw-agnocast/manual-gateway/results/handoff.csv). The minimum sampled host memory available was 10,118 MiB for the 12-case matrix and 10,596 MiB for the barrier cases.

Regression checks passed for simultaneous automatic starters, manual reuse, incompatible policy, crash recovery (224/240 with fresh delivery at 425.1 ms), exhaustion after three replacements, and operator stop without recreation. The ordinary handoff fixture gates the new publisher's traffic on readiness. It does not measure uninterrupted traffic during teardown or establish physical two-host behavior.

## Measure continuous recording during ownership handoff

Ran an independent native publisher, native SQLite recorder, stock loopback Cyclone SQLite recorder, and separate lease-holding applications. Only the lease holders opted in to gateway startup. Reused the installed 9a5d38b40 gateway and existing RMW overlay. No transport changes. The [exact guarded replay](../rmw-agnocast/manual-gateway/README.md#measure-what-a-running-recorder-loses-during-handoff) ran ten sequential 100-sample trials in forward and reverse condition order. Triggered the ownership change just after sample 29 of each uninterrupted 20 Hz String stream. Compared decoded sequence numbers and embedded publication timestamps against the native bag. Recorded host MemAvailable remained at least 10,380 MiB.

All ten native bags contained 100/100 in order. Both stable controls and both overlapping context handoffs delivered 100/100 to Cyclone. Their maximum gaps were 50.28–50.76 ms. Six full replacements lost one contiguous range each: sequences 30–41 in five runs, and 30–40 in one manual-winner run. The automatic owner won four replacement cases (two uncontested, two with a competing launcher); the manual owner won the other two. Longest receipt gap was 600.36–650.41 ms rounded to about 0.60–0.65 seconds across replacement cases; see exact values in the [per-trial results](../rmw-agnocast/manual-gateway/results/continuous-handoff.csv). Fresh samples arrived 599.01–648.62 ms after the handoff request. All Cyclone bags included the final sample without duplicates. For this configured route, acquire the successor lease before releasing the last old lease when recording continuity matters. A full replacement costs roughly twelve publication intervals on this laptop. Two repetitions per condition do not establish a winner-specific performance difference or predict physical-network timing.

## Select the manual or RMW-started gateway network

Renamed the configuration input to RMW_AGNOCAST_GATEWAY_CONFIG in rmw_init, worker recursion suppression and the existing fixtures. The separate executable override remains AGNOCAST_GATEWAY_EXECUTABLE. Each route accepts --network-rmw with Cyclone as default and Zenoh as the second supported worker. Both directions use the same serialized forwarding code. The manual and automatic owner rendezvous includes the selected RMW and its network configuration. Installed two [example route files](../rmw-agnocast/manual-gateway/README.md#select-the-gateway-network) with the existing gateway package.

Built the Release poll overlay and optional gateway sequentially with their existing guarded colcon commands. With LYRICAL_ROOT set to the provisioned userspace, ran experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/manual-gateway/check-ownership.sh build/manual-gateway/network2 --network. The fixture reads each installed example, substitutes the provisioned laptop hook, and starts the stock Zenoh router for the Zenoh cases. Two batches each passed 20/20 String exports, 20/20 variable-size PointCloud2 exports (including an empty sample) and 20/20 reverse PointCloud2 imports on each RMW. Every message was decoded and compared to the expected payload. Export workers disarmed after peer removal. The first Cyclone String teardown printed an ignored rclpy Task finalizer exception after all samples had been delivered; it did not recur in the repeat. A separate unchanged-format route without --network-rmw passed automatic ownership and manual reuse with Cyclone (40/40 in each), validating the default. No Fast DDS runtime was used. The functional tests used laptop loopback; the prior sustained, fault and isolated-peer measurements remain specific to Cyclone.

## Give gateway route files named fields

The first files stored manual command arguments in order so startup could reuse the CLI parser. Replaced the public examples with JSON objects. Required fields identify direction, ROS type, source topic, destination topic and heap hook; optional fields select the network RMW, export activation and QoS. Convert the object to the common validated route at startup so the manual and automatic commands still compute the same owner identity. Older arrays remain readable with a migration warning. The [file schema and examples](../rmw-agnocast/manual-gateway/README.md#opt-in-to-startup-from-an-rmw-context) describe defaults.

Rebuilt only agnocast_cyclone_gateway with the previous sequential guarded colcon command. Ran check-ownership.sh build/manual-gateway/object-network --network and check-ownership.sh build/manual-gateway/object-owner through experiments/buffer/run-lyrical.sh with LYRICAL_ROOT set. On each network the installed object example (with laptop hook path) forwarded 20/20 strings; its cloud variants passed 20/20 exports and 20/20 imports. Automatic ownership and manual reuse each delivered 40/40. The QoS depth mismatch still refused reuse. Checked parsing of typed QoS and activation settings, legacy arrays, invalid booleans, missing topic values and unknown fields. The RMW executable and manual launch syntax did not require rebuilding or migration.

## Group gateway exports and imports

One configuration now supplies the network RMW, heap hook and QoS defaults for several named routes. A route with only the topic field preserves its name. An explicit type advertises the destination early. An inferred type waits for one distinct source publisher type and binds it for the group lifetime. Manual and automatic starts resolve the same group irrespective of declaration order. The supervisor acquires all endpoint locks before starting the worker pairs. A reciprocal local route is refused. The group shares a supervisor and failure recovery. The [configuration guide](../rmw-agnocast/manual-gateway/README.md#opt-in-to-startup-from-an-rmw-context) includes installed examples.

On the provisioned laptop, build the gateway overlay and source the Lyrical runtime as in the preceding entry. Replay the grouped delivery and installed-example checks sequentially with fresh output directories.

```bash
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/manual-gateway/check-ownership.sh build/manual-gateway/group-replay --group
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/manual-gateway/check-ownership.sh build/manual-gateway/examples-replay --network
```

Cyclone and Zenoh each passed manual and automatic startup on laptop loopback. Each run delivered 20 ordered samples on each of three concurrent routes. The explicitly typed remap advertised early, a late native publisher activated a same-name export, and a same-name import waited until two network publisher types resolved to one. The manual replay also reused reordered configuration. Local reverse-route rejection preserved forward delivery. An initial witness retained only ten samples while waiting to process a burst of twenty. Increasing its reader history to 64 allowed independent verification of all values. Installed examples and earlier single-route ownership fixtures also ran. These checks measure delivery and ownership. Physical-host loops, latency and large group resource use remain unqualified.

The grouped schema now requires an object for every exports and imports entry. Migrate a string entry by wrapping its value in a topic field. The parser reports the direction and zero-based index of an invalid entry. Verified both installed-example source files and rejection of string-only and mixed arrays in both directions. Rebuilt agnocast_cyclone_gateway and repeated the grouped replay above with output directory build/manual-gateway/object-only-replay. Manual and automatic startup on both Cyclone and Zenoh each delivered 20/20 samples on all three routes. Minimum available host memory during the replay was 11,178 MiB.

Grouped routes now use topic for the local Agnocast name in both directions. To migrate an export, rename remap to remap_to. To migrate an import with different names, move the former topic (network source) to remap_from and the former remap (local destination) to topic. Same-name routes need only topic. The parser rejects the former remap key and keys belonging to the opposite direction. This affects the grouped file schema.

Rebuilt the optional gateway using the guarded sequential colcon command in the gateway README. Replayed check-ownership.sh with build/manual-gateway/local-topic --group and build/manual-gateway/local-topic-network --network. Both network backends delivered 20/20 on all three grouped routes with both startup modes, including network /peer/cmd to local /cmd after type discovery. Both installed examples also passed 20/20 String exports and PointCloud2 exports and imports. Direct parser checks covered same-name defaults in both directions and rejection of obsolete and opposite-direction keys.

## Queue dynamic cross-host gateway discovery

Reviewed the configured gateway control at fe8ce6977 and the vendored AWF discovery snapshot and matching code. Added the [colcon sequence and paired performance test](../rmw-agnocast/BRIDGE_PLAN.md#next-colcon-experiments-in-order). The next run establishes two native islands with a gateway-off isolation check and configured delivery on the same topology. Dynamic route creation, stock recorder bootstrap and overhead measurements remain planned. Documentation only; no runtime tests were run for this entry.

## Establish a configured two-island baseline

From the provisioned colcon checkout run `sg docker -c 'experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/islands-replay'` with a fresh output directory. The fixture starts two memory-limited containers with private IPC, separate addresses and the laptop kernel device. With both native endpoints live on the same topic and domain, each side observed zero matches during 30 negative-control publications. With two directed gateways, the native reader decoded 20/20 ordered integers on Cyclone and Zenoh. In the qualifying runs the source TX / destination RX eth0 byte deltas including discovery were 39016/40853 and 11573/13094, respectively. The initial Zenoh peer advertised loopback outside its container. Explicit reachable peer listeners and a router without peer session overrides restored delivery. These are functional checks on one laptop, not bandwidth or physical-host measurements.

## Discover routes between two native islands with an explicit JSON switch

Grouped deployment files require a JSON boolean dynamic_discovery. Both installed profiles set it false. True enables a native graph observer and a network control worker. The pilot exchanges bounded volatile-topic inventories including type identity, endpoint role and reliability. It identifies an island by boot ID and IPC namespace and tags snapshots with the worker generation. It creates existing directed gateway workers on compatible demand, excludes gateway nodes and names reserved by the deployment, reconciles at 0.5 s and expires stale peers after 3 s. It uses a private discovery topic with std_msgs/String carrying JSON; it does not claim wire interoperability with the upstream daemon. The local RMW needs no new network dependency. The current filter reserves the gateway node-name prefixes. For stock ROS applications on the network side, retain configured routes.

After the guarded build in the gateway README, replay the two-island control in the preceding journal entry and use fresh output directories for the following cases:

```bash
sg docker -c 'ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/discovery-manual-replay'
sg docker -c 'ISLAND_DISCOVERY=1 ISLAND_AUTO=1 ISLAND_READER_FIRST=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/discovery-auto-replay'
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src/agnocast_cyclone_gateway python3 experiments/rmw-agnocast/islands/check-policy.py
```

Both network backends delivered 20/20 ordered samples with discovery disabled while an unlisted publisher and subscriber stayed unmatched. With discovery enabled and no data routes listed, both passed 20/20 in each startup mode, retired both route endpoints and delivered another 20/20 on rejoin. The manual and automatic repeats exercised writer-first and reader-first rejoin, respectively. The original three-route, manual/automatic grouped regression also passed all four backend/startup combinations. The first automatic island fixture exec'd env under the heap hook before starting Python; native registration failed on re-exec. Passing the variables via docker exec and preloading only the application corrected the fixture. The final three batches ran sequentially with at least 8579 MiB host memory available. Timestamps are collected for startup and individual samples. No repeated latency or throughput claim follows from these functional runs.

## Exercise discovery lifetime with a configured route alongside it

From the provisioned colcon worktree use fresh output directories. Docker containers share the kernel device and have private IPC and network addresses. Use the existing interface-preserving link helper inside the temporary peer network namespace. Both startup modes keep a configured /island_control/pinned route active alongside the discovered /island_control/lifecycle route. A second RMW context with the same file joins and releases the live owner.

```bash
sg docker -c 'ISLAND_DISCOVERY=1 ISLAND_LIFECYCLE=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/discovery-life-manual'
sg docker -c 'ISLAND_DISCOVERY=1 ISLAND_LIFECYCLE=1 ISLAND_AUTO=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/discovery-life-auto'
```

Two remote readers received sequences 0–9 through a single discovered export and import; the remaining reader received 10–19 through those same routes. After the last reader exited, the native writer became unmatched and the per-topic route processes exited. A fresh reader received 20–29, stayed alive through a link outage long enough for both routes to retire, and received 30–39 after eth0 returned. Killing the receiver container retired the source export; restarting the container and its gateway/context on the same IP delivered 40–49 to a new reader. The configured topic delivered 100–139 in four batches at the tested checkpoints. No discovered route claimed the configured topic. Traffic was gated during the faults, so this measures recovery and ownership only. The receiver gateway was explicitly relaunched after the container restart in manual mode and started by a fresh RMW context in automatic mode. All four cells passed with at least 8868 MiB host memory available in the final sequential runs.

- cyclone, manual: 4 dynamic export generations; 6 reader lifetimes and 100 checked deliveries across the two topics.
- zenoh, manual: 4 dynamic export generations; 6 reader lifetimes and 100 checked deliveries across the two topics.
- cyclone, auto: 4 dynamic export generations; 6 reader lifetimes and 100 checked deliveries across the two topics.
- zenoh, auto: 4 dynamic export generations; 6 reader lifetimes and 100 checked deliveries across the two topics.

## Generate the gateway discovery interfaces independently

Added the colcon interface package rmw_agnocast_discovery_msgs. IslandSnapshot identifies an IPC island by its AWF boot ID and namespace inode, carries a per-observer generation, and contains DiscoveryEndpoint profiles with role, reliability and the standard rosgraph_msgs/TypeHash. A stock ROS tool can install these definitions independently of Agnocast, the gateway and its heap hook.

From the provisioned colcon checkout, export LYRICAL_ROOT from build/agnocast-lyrical/universe-root. Run experiments/buffer/run-lyrical.sh colcon --log-base build/manual-gateway/log build --paths src/rmw_agnocast_discovery_msgs --build-base build/manual-gateway/obj --install-base build/manual-gateway/install --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release. The independent interface build succeeded with at least 9970 MiB host memory available. In the Lyrical runtime source build/manual-gateway/install/local_setup.bash and run ros2 interface show rmw_agnocast_discovery_msgs/msg/IslandSnapshot. The CLI expanded both nested interfaces, including the RIHS version and 32-byte hash.

## Carry typed island snapshots on Cyclone DDS and Zenoh

The optional gateway depends on rmw_agnocast_discovery_msgs and publishes IslandSnapshot on /_rmw_agnocast/discovery_v2. The local observer serializes the same interface for its bounded Unix datagram. The network worker keys peer leases by the boot ID and IPC inode tuple, with the observer generation distinguishing restarts. Distinct v1 and v2 topic names prevent unlike discovery protocols from colliding during deployment. Upgrade communicating peers together. The user configuration and supported volatile endpoint matching policy are unchanged. See the gateway README for the two-package colcon build and ROS CLI inspection commands.

Replayed the two lifecycle commands in the previous entry with fresh typed-snapshot-manual and typed-snapshot-auto output directories after building both packages together in Release. On both backends and in both startup modes, 100 ordered deliveries per lifecycle trial passed across the discovered and configured routes with two readers, partition, crash and recovery. A separate network-side rclpy subscriber on both Cyclone and Zenoh decoded both islands in the automatic trials, compared the boot ID and inode against the containers, checked roles and reliability, and verified the full RIHS hash against the installed std_msgs/msg/Int32 type description. After adding a decode error guard, the final two-island smoke replay passed on both backends and check-ownership.sh build/manual-gateway/typed-static --group passed all four static backend/startup combinations (three routes × 20/20 each). The matching-policy checks passed. All builds and runtime trials were sequential and guarded. This was a protocol and behavior regression, without a repeated performance measurement.

## Race two discovery launchers from a cold start

Use the provisioned laptop colcon overlays, native device and packaged hook. Build the gateway as in the typed-snapshot entry. The new --cold-race fixture keeps two native Int32 publishers alive under /race/a and /race/b. Two contenders wait at a filesystem barrier before either starts its gateway. A separate stock network observer subscribes to the typed control topic, checks the elected generation and visible topic names, and waits for the last discovery publisher to disappear before the next trial. Separate launcher logs identify the owner and the rejected contender. The mixed case races a manual supervisor against an RMW context. Each backend runs each of three cases twice. Choose fresh output directories.

```bash
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
TEST_RACE_NETWORK=rmw_cyclonedds_cpp experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/manual-gateway/check-ownership.sh build/manual-gateway/cold-cyclone-replay --cold-race
TEST_RACE_NETWORK=rmw_zenoh_cpp experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/manual-gateway/check-ownership.sh build/manual-gateway/cold-zenoh-replay --cold-race
```

All 12 final elections passed. Compatible automatic contexts joined a single owner, and announcements continued after the initiating context exited. For incompatible automatic namespaces and for incompatible manual/automatic launch, exactly one owner started and only its permitted topic appeared. The losing launch reported the discovery ownership conflict. Both manual and automatic claimants won in the mixed matrix overall. The observed contract allows either winner. All final cases ended with zero matched discovery publishers. This tests ownership and real snapshot visibility in a single IPC island. The earlier two-island lifecycle fixture covers data delivery.

The losing bootstrap originally printed a generic flock error. The diagnostic now identifies the ROS domain and ownership directory and explains how to join or switch configurations. In the first Zenoh attempt both contexts joined but the witness received no snapshots: the fixture selected Zenoh after importing rclpy under the wrapper's Cyclone environment. Selecting the backend before import and asserting its runtime identifier corrected the witness. The guarded Release build and final sequential trials retained at least 22916 MiB available. Stock peer and recorder bootstrap are next.

## Verify domain isolation and characterize explicit context overrides

The two-island domain fixture reuses the Docker network and Lyrical overlays from the typed discovery tests. Each container has private IPC, mounts the native device, and is capped at 768 MiB for the simultaneous domain workers. Run from the colcon worktree with fresh output directories:

```bash
sg docker -c 'ISLAND_DOMAINS=inherited ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/domain-auto-replay'
sg docker -c 'ISLAND_DOMAINS=inherited-manual ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/domain-manual-replay'
sg docker -c 'ISLAND_DOMAINS=writer-override ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/domain-writer-replay'
sg docker -c 'ISLAND_DOMAINS=reader-override ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/domain-reader-replay'
```

Two publishers concurrently use /domain_probe/data, type Int32, on domains 17 and 18. They send distinguishable 20-value ranges to a native local reader and a native reader across the network. Independent stock network observers check that only the respective marker topics appear in typed discovery snapshots. Each result JSON records environment and effective domain, native match count, sequences and visible markers. Runtime trials ran sequentially with the memory guard. With inherited domains both local and remote readers in each domain received exactly their own 20 values, on both Cyclone and Zenoh, with manual and RMW-triggered gateways.

Then one application at a time used process environment 17 and explicit rclpy context 18. Both network RMWs had identical outcomes. Overriding the writer yielded one reported publisher match but 0/20 for each aligned domain-18 reader. A local control reader with environment 17 and context 18 received all 20 from that writer. Overriding only the remote reader yielded 20/20 for the aligned local reader and 0/20 for the overridden remote reader, despite its publisher match. Domain 17 delivered its own ordered sequence in all cases. The announcement markers stayed isolated by effective domain in every trial.

The effective domain keys the RMW graph and native route name, and is passed to the auto gateway. By contrast Agnocast registers the process using the environment domain and the kernel scopes endpoint registration by that process domain (agnocast.cpp, add_process; agnocast_ioctl.c, add_topic on publisher/subscriber creation). Matching in the effective-domain graph alone therefore cannot establish native delivery. Use separate processes with aligned domain settings. This characterization changes no middleware behavior.

## Reject context domains that differ from native process registration

The preceding override trials exposed a false publisher match with zero delivery. The packaged heap hook invokes initialize_agnocast in libagnocast. Cache the domain submitted to the successful application registration ioctl there. Reading ROS_DOMAIN_ID again at context creation would allow a later environment change to misidentify the native registration. The kernel module and heap hook are unchanged. Build this branch's agnocastlib together with rmw_agnocast, as described in the migration tutorial.

rmw_init now uses that registration for the RMW default domain and returns RMW_RET_UNSUPPORTED for an explicit mismatch, with both IDs in the error. It checks before creating a context or joining a gateway. Multiple domains on one island remain available through separate processes.

Rebuild and repeat the four domain fixture commands in the preceding entry using fresh output directories. For the existing Release overlays the rebuild commands were:

```bash
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
experiments/buffer/run-lyrical.sh bash -ec 'source build/migration-guide/install/local_setup.bash; cmake --build build/standalone/o3-obj/agnocastlib --parallel 1; cmake --install build/standalone/o3-obj/agnocastlib'
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/standalone/build-poll.sh
```

All eight cells passed on the laptop with separate container IPC namespaces. On each network backend, the writer and reader override probes rejected domain 18 twice in a process registered in 17, including after changing the environment to 18. Neither attempt launched the gateway executable. The original context and a newly created aligned context then exchanged 10/10 ordered samples. Inherited domains 17 and 18 delivered their respective 20/20 sequences locally and across the gateway with both automatic and manual launch. Minimum host MemAvailable across guarded domain trials was 14327 MiB.

## Discover ordinary network endpoints and qualify stock recorder bootstrap

The gateway previously matched native inventory snapshots only. A stock subscriber already exposes its type, type hash, role and QoS on the network graph. Scan that graph from the existing network discovery worker, apply the same namespace and gateway-node filters, and merge its endpoints with peer announcements before the existing route matcher. The discovery protocol and application RMW stay unchanged.

Rebuild the two gateway packages using the guarded colcon command in the manual gateway README. From the colcon worktree run:

```bash
PYTHONPATH=src/agnocast_cyclone_gateway python3 experiments/rmw-agnocast/islands/check-policy.py
sg docker -c 'ISLAND_STOCK=1 ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/stock-peer-replay'
```

The peer sources only the Lyrical distro and has no native device or workspace overlay. Ordinary typed readers and writers delivered all 40 ordered Int32 samples in each direction on both networks. The recorder matrix ran two policies, two recorder selections and both source/recorder launch orders for each network; each publisher sent 0 through 39 after both processes started. A passive stock node polled publisher and subscriber counts while rosbag2 recorded MCAP. Decoded target counts were 0/40 in all eight demand-only bags and 40/40 in all eight configured-export bags. The observer saw neither target endpoint on the wire in the demand-only cases. A configured export advertised first and the recorder subscribed before the send signal. The initial explicit-topic probe used obsolete positional CLI syntax; the measured cases used Lyrical's --topics option or -a. See the [per-bag counts and monotonic graph observations](../rmw-agnocast/manual-gateway/results/stock-recorder.csv). The memory guard recorded at least 14264 MiB host MemAvailable. Keep explicit exports for loggable topics today; the evidence does not require advertising every native topic.

## Measure the discovery startup cost and replay a stock three-LiDAR recorder

Use the same guarded colcon installation and laptop containers. The two-island fixture uses Cyclone unicast or a Zenoh router on the private network. Five repetitions per route, payload and backend compare cold launch to first correct sample, publisher-to-reader callback latency on the shared laptop monotonic clock, and idle resources after endpoints leave. It checks 20 consecutive messages per launch and 20 more on discovered rejoin. Int32 runs at 20 Hz. PointCloud2 runs at 10 Hz with a 655360-byte data field; the reader checks its layout and all data bytes. Times include both gateway hops, Python bindings and scheduling. The nearest-rank p95 is the 19th of 20 samples, so use run-to-run spread when interpreting differences. The three-second idle interval sums RSS (shared pages can count more than once), CPU across gateway processes on both sides, and interface bytes including control traffic.

```bash
sg docker -c 'bash experiments/rmw-agnocast/islands/paired.sh build/manual-gateway/paired-replay'
python3 experiments/rmw-agnocast/islands/paired-report.py build/manual-gateway/paired-replay
sg docker -c 'docker start awpilot0-stock'
sg docker -c 'python3 experiments/rmw-agnocast/manual-gateway/check.py build/manual-gateway/universe-replay --discovery-control sustained-control'
```

The first alternating series exposed a control mismatch: positional configured workers defaulted to best-effort input, while the discovered workers selected the reliable publisher profile. The corrected fixture explicitly sets reliable input and output with depth ten. Retain the original measurements with their QoS and use only reliable rows for latency comparisons. The corrected configured controls ran as a second block on the same laptop, so small differences can include host drift. The checked-in replay alternates both matched configurations.

With dynamic discovery running and a configured recorder export, the standalone CIE Universe graph produced 600 three-LiDAR output groups in the sustained Cyclone trial. Both the local and remote stock bag contained all 600 clouds in order; every remote message matched its local reference including stamp and payload. The tracker verified 596/596 steady outputs. The two gateway data workers each reported 600 samples and 393334200 serialized bytes, with zero overwritten. Minimum guarded host MemAvailable was 13216 MiB during the workload. Physical links, large graph sweeps and churn under load remain separate qualification.

Median of five run summaries for each matched-QoS cell. Each run delivered 20/20. All discovered rejoins also delivered 20/20. The [run table](../rmw-agnocast/manual-gateway/results/discovery-pairs.csv) includes the original best-effort controls, per-run spread and idle interface bytes.

| Network | Payload | Route | Cold first (ms) | Delivery median (µs) | Delivery p95 (µs) | Idle CPU (% of one core) | Idle summed RSS (MiB) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| cyclone | Int32 | configured | 744.69 | 797.84 | 1105.11 | 2.18 | 291.6 |
| cyclone | Int32 | discovered | 2377.76 | 748.85 | 1086.23 | 1.56 | 282.4 |
| cyclone | 640KiB | configured | 836.03 | 5875.69 | 7332.89 | 2.18 | 327.8 |
| cyclone | 640KiB | discovered | 2437.43 | 7201.66 | 8752.55 | 1.56 | 283.5 |
| zenoh | Int32 | configured | 753.21 | 857.13 | 1429.01 | 1.87 | 305.7 |
| zenoh | Int32 | discovered | 2355.64 | 711.79 | 1377.56 | 1.25 | 295.6 |
| zenoh | 640KiB | configured | 799.82 | 5659.49 | 7133.68 | 1.56 | 342.0 |
| zenoh | 640KiB | discovered | 2396.15 | 6308.02 | 7918.52 | 1.56 | 295.8 |

## Measure Universe graph churn and interleave matched-QoS cloud controls

Use the existing Lyrical Release colcon overlays, packaged hook, 600-frame standalone CIE three-LiDAR fixture, prepared awpilot0 Docker network/profiles and local migration image with Cyclone and Zenoh. Start from the colcon worktree. The runner starts a disposable stock ROS peer on awpilot0 with private IPC, no native device and a 512 MiB cap. It mounts the distro read-only; the peer never sources a workspace overlay. For Zenoh it starts a router in that container. Host scopes retain the memory guard. Only the gateway scope uses the 1200 MiB limit to accommodate extra route workers. Run each command separately and reuse a fresh result prefix for each batch.

```bash
sg docker -c 'bash experiments/rmw-agnocast/manual-gateway/churn-run.sh build/manual-gateway/churn-replay cyclone native'
sg docker -c 'bash experiments/rmw-agnocast/manual-gateway/churn-run.sh build/manual-gateway/churn-replay cyclone configured'
sg docker -c 'bash experiments/rmw-agnocast/manual-gateway/churn-run.sh build/manual-gateway/churn-replay cyclone discovered'
sg docker -c 'bash experiments/rmw-agnocast/manual-gateway/churn-run.sh build/manual-gateway/churn-replay cyclone configured-matched'
sg docker -c 'bash experiments/rmw-agnocast/manual-gateway/churn-run.sh build/manual-gateway/churn-replay zenoh configured'
sg docker -c 'bash experiments/rmw-agnocast/manual-gateway/churn-run.sh build/manual-gateway/churn-replay zenoh discovered'
sg docker -c 'bash experiments/rmw-agnocast/manual-gateway/churn-run.sh build/manual-gateway/churn-replay zenoh configured-matched'
python3 experiments/rmw-agnocast/manual-gateway/churn-report.py build/manual-gateway/churn-replay-*
sg docker -c 'bash experiments/rmw-agnocast/islands/paired.sh build/manual-gateway/interleaved 1 5 cloud'
python3 experiments/rmw-agnocast/islands/paired-report.py build/manual-gateway/interleaved
```

The timed phases start with two auxiliary native publishers at 10 Hz and zero auxiliary network readers. Add 12 then 48 silent offers with the active route count held fixed. For ten seconds replace a group of eight offers once per second. Then create one and two typed network readers, remove them together, and leave the 48 silent offers up. The network graph witness runs on the laptop. The stock recorder runs on the isolated peer and always uses a configured /output export. The native-only control records locally. The configured-only control exports just the cloud; configured-matched predeclares both auxiliary exports with reliable input and output. The discovered case creates and retires the auxiliary exports on demand.

Correlate native phase transitions with source stamps. Report full three-sensor outputs (even sequences after startup) separately from the alternating partial groups. Check every sequence, all 596 steady tracking outputs, and compare every remotely recorded cloud to the local bag by stamp and full message equality. On discovered routes, measure subscription creation to first payload and removal to the disappearance of the network publisher. CPU is percent of one logical core from the gateway scope, with worker tick deltas where sampled. RSS sums resident pages across processes and may double-count shared pages. Only the two-island timing fixture uses the repeated five-pair design. The phase comparison is a workload diagnostic on a shared laptop.

All eight Universe runs verified 600/600 local clouds and 596/596 steady tracker outputs. All seven bridged runs verified 600/600 remote clouds, including both Zenoh discovery repetitions. The native-only run had no gateway or remote recorder. Seven runs logged ten batches of changing offers; the initial Zenoh discovery run used the same schedule before batch logging and per-worker counters were added. Under each configured-matched policy, the two auxiliary routes delivered data and stayed advertised after reader exit. All discovered auxiliary routes delivered and retired. Across the three discovery runs, both routes delivered their first samples within 0.38–0.73 seconds and both network publishers disappeared within 0.57 seconds of unsubscribe. Minimum available host memory across the guarded Universe jobs was 14246 MiB.

In the native-only control the local full-cloud p95 rose from 4.31 ms in the stable phase to 10.16 ms under endpoint churn. Churn-phase p95 ranged from 9.11 to 11.51 ms across all eight runs. This shows that the tail can move in the absence of a gateway; a short phase with 30–50 full groups does not isolate OS scheduling or establish equivalent tail behavior across modes. With 12 unmatched offers, the native discovery process used 58% of a core on Cyclone and 54% on Zenoh. With 48 it used 100% and 98%, respectively, while the network discovery processes remained below 1% each. The extra CPU cost appeared before adding any matched auxiliary route. See [phase results including activation, RSS and delivery](../rmw-agnocast/manual-gateway/results/universe-churn.csv).

The native gateway scan calls both endpoint-info APIs for each visible permitted topic. In rmw_agnocast/graph.cpp both calls reach inspect(), which constructs a complete snapshot by opening live graph records. The process measurements and this code path make repeated native registry reads the first optimization candidate. A follow-up should reuse a consistent inventory while graph membership is unchanged and retain timely invalidation for endpoint exit, process crash and domain isolation. Verify that CPU stops growing at the observed rate without delaying route creation or retirement.

The separate stable-graph fixture completed five consecutive matched-QoS pairs per backend at 640 KiB and 10 Hz (pair IDs 2–6, reversing order each pair). The isolated configured preflight before the Universe series is excluded. Each launch and discovered rejoin verified all 20 clouds in sequence and checked payload bytes. Median of the five within-run summaries:

| Network | Route | Cold first (s) | Delivery median (ms) | Delivery p95 (ms) |
| --- | --- | ---: | ---: | ---: |
| cyclone | configured | 0.84 | 5.5 | 7.27 |
| cyclone | discovered | 2.42 | 5.43 | 6.49 |
| zenoh | configured | 0.83 | 5.02 | 6.22 |
| zenoh | discovered | 2.4 | 4.65 | 5.99 |

Cold route discovery still delays the first sample. The earlier steady-state cloud-median penalty did not reproduce consistently across pairs. These 20-sample routes have limited tail resolution. Prioritize reducing native inventory scan CPU. [All 20 matched-QoS run summaries](../rmw-agnocast/manual-gateway/results/cloud-interleaved.csv).

## Reuse the native graph inventory for discovery queries

The preceding 48-offer experiment identified repeated full native registry reads during gateway discovery. The existing per-node matched-count cache already watched the correct user, IPC namespace and ROS domain directory. Extend it to retain the complete immutable graph record vector and share it with the standard names, types, endpoint-info and matched-count queries. Each query drains the watch before obtaining its inventory. The first query and the first query after an event re-read the registry. If no watch can be established the query reads a fresh inventory. Inotify queue overflow also invalidates it. Registration rename, unlink and closure of a killed process's writable lease cover creation, normal exit and crash. The cache mutex protects refresh, while each caller holds a shared pointer during its query, including any caller-supplied allocator callbacks. A sweep can observe an intervening membership change. No timer, gateway configuration, discovery message, kernel or heap-hook changes are needed.

From the provisioned colcon worktree rebuild the Release RMW and run the workload serially. Each output prefix must be fresh.

```bash
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/standalone/build-poll.sh
sg docker -c 'bash experiments/rmw-agnocast/manual-gateway/churn-run.sh build/manual-gateway/inventory-replay cyclone discovered'
sg docker -c 'bash experiments/rmw-agnocast/manual-gateway/churn-run.sh build/manual-gateway/inventory-replay zenoh discovered'
python3 experiments/rmw-agnocast/manual-gateway/churn-report.py build/manual-gateway/inventory-replay-*
```

For functional reproduction run the following from the same worktree, with LYRICAL_ROOT set as above. Use fresh directories. The standalone --check mode sources the selected overlays, asserts the stripped distro has no Cyclone library, and invokes the extended check-matches.py along with the cloud and standalone API checks.

```bash
experiments/buffer/run-lyrical.sh bwrap --ro-bind / / --dev-bind /dev /dev --bind /ws /ws --bind /tmp /tmp --ro-bind /ws/build/standalone/distro /opt/ros/lyrical --chdir /ws bash experiments/rmw-agnocast/standalone/run-universe.sh --check
sg docker -c 'ISLAND_DOMAINS=inherited ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/inventory-auto-replay'
sg docker -c 'ISLAND_DOMAINS=inherited-manual ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/inventory-manual-replay'
sg docker -c 'ISLAND_DOMAINS=writer-override ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/inventory-writer-replay'
sg docker -c 'ISLAND_DOMAINS=reader-override ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/inventory-reader-replay'
sg docker -c 'ISLAND_LIFECYCLE=1 ISLAND_DISCOVERY=1 experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/islands/control.py build/manual-gateway/inventory-lifecycle-replay'
```

The direct graph probe checked node names, topic names, publisher/subscription endpoint information and QoS-compatible counts across orderly exit, SIGKILL and restart. All eight domain/backend cells and both lifecycle runs passed, including peer partition/restore, receiver container kill/restart, retirement after last subscriber exit, and delivery over the surviving configured route.

The Cyclone-stripped standalone suite passed including cloud, copied/loaned/batched topics, service clients, late rosout, graph, deadlines and the warmed allocation check. The ordered workload series was Cyclone, Zenoh, Zenoh, Cyclone, Zenoh. With 48 silent offers the native discovery process fell from 100.05% to 0.89–0.92% of one core on Cyclone, and from 97.51% to 0.74–1.03% on Zenoh. During the rotating eight-offer churn it used 1.99–3.25%. The entire gateway scope during the 48-offer phase used 4.81–6.56%. Each of the five runs verified 600 local and 600 remote clouds and 596 steady tracking outputs. First auxiliary payloads took 0.48–0.98 s from subscription creation (previous series 0.38–0.73 s). The short samples do not establish equal activation latency. [All five trials including the failed retirement](../rmw-agnocast/manual-gateway/results/graph-inventory.csv).

One of ten auxiliary publisher retirements missed the original seven-second observation deadline, on the second Zenoh trial. The gateway scope dropped from 14 processes to its baseline eight by about 0.56 s after unsubscribe and both routes' data workers reported teardown statistics. The network observer still counted a publisher on /churn/active1. Its eventual disappearance time is unknown. Keep this trial as a lifecycle failure despite successful bag verification. The next Zenoh workload passed; it also logged a network RMW SubscriberCallback error at active2 unsubscribe. These observations do not identify a causal link. The probe now captures endpoint identity, worker PID liveness and a further bounded observation interval on future misses, while retaining the original failure.

Stock Zenoh-only controls exercised pairs of live publishers with payload delivery before unsubscribe, alternating SIGINT and orderly shutdown. All 24 publishers retired within 0.227 s in private loopback and all 24 within 0.145 s with host applications using a container router on awpilot0. Neither control runs the complete Universe workload. Reproduce them with:

```bash
sg docker -c 'experiments/buffer/run-limited.sh bash experiments/rmw-agnocast/islands/zenoh-retirement.sh'
sg docker -c 'bash experiments/rmw-agnocast/islands/zenoh-retirement.sh routed'
```

Retain the inventory optimization. Investigate the remaining Zenoh visibility issue with an independent simultaneous stock graph observer during repeated gateway retirements under load, comparing the advertised GIDs and the actual worker exit times. Physical-host qualification stays open.

## Compare independent Zenoh graph observers during loaded route retirement

The preceding inventory series had one auxiliary publisher still counted by its former subscriber seven seconds after unsubscribe. Repeat the same 600-group Universe workload and 48-offer churn schedule with a passive stock rmw_zenoh_cpp observer on the application host and another in the recorder/router container. The requesting network subscriber retains its existing seven-second test. Neither observer subscribes to the data. Every 50 ms they sample publisher count and endpoint GID/name separately on each auxiliary topic. On first appearance the host observer opens a pidfd for the destination worker named by the endpoint and checks its command line. Polling that fd observes the original process exit without PID reuse ambiguity. Host and container use the same laptop clock. Times are observation times with polling uncertainty; counts and endpoint lists are separate calls.

From the provisioned colcon worktree at the native inventory revision, run this command for each fresh output prefix:

```bash
sg docker -c 'ZENOH_RETIREMENT_OBSERVERS=1 bash experiments/rmw-agnocast/manual-gateway/churn-run.sh build/manual-gateway/retire-replay zenoh discovered'
python3 experiments/rmw-agnocast/manual-gateway/retirement-report.py build/manual-gateway/retire-replay-zenoh-discovered
```

The report checks the same GID on both observers before unsubscribe, considers reappearances when reporting retirement, and requires coverage beyond the seven-second deadline. It retains the longest polling interval and the former subscriber's own result. Each execution starts a fresh router and peer, verifies local and remote bag readback, and runs under the existing host and container memory limits.

The repeated-generation variant uses the same two topic names and one router for four subscribe/unsubscribe cycles during a replay. The native workload and cloud export continue throughout. Set ZENOH_RETIREMENT_WAVES=1 together with ZENOH_RETIREMENT_OBSERVERS=1 on the same run command. Each generation must deliver payload, have a new destination GID and leave a seven-second observation window before the next subscription. The requesting reader records any missed deadline even if the publisher later disappears.

Six original-schedule replays supplied 12 retirements. Two four-generation replays supplied 16 more. All 28 fresh GIDs agreed across both observers, and every worker exit was confirmed with a pidfd. Relative to unsubscribe, the requesting reader observed retirement at 40–524 ms, the passive host observer at 73–547 ms and the passive recorder-side observer at 78–555 ms. The two passive observation times differed by at most 29 ms; their longest polling gap was 53 ms. The destination processes exited within 598 ms. All 28 had zero publishers and empty endpoint lists on both passive observers at the seven-second check. All eight runs verified 600/600 local and remote clouds and 596/596 steady tracker outputs. Four Zenoh SubscriberCallback errors appeared on the requesting side in this passing batch. That error alone is insufficient evidence of stale graph state. Minimum guarded host MemAvailable was 11645 MiB. [Per-GID results](../rmw-agnocast/manual-gateway/results/zenoh-observed-retirement.csv).

The previous loaded seven-second miss remains unexplained. These instrumented runs found neither a one-observer stale entry nor a shared stale advertisement. They establish routine retirement with the inventory cache and same-name reuse in this laptop topology; they do not bound rare failures. Keep the seven-second test and the optional observers for recurrence. A transport or shutdown patch needs a trace that identifies which layer retained the endpoint.

## Rehearse migration, gateway replacement and rollback with one application build

At middleware commit `a044b0d0f`, stage seven local packages and the unmodified Lyrical minimal publisher and subscriber from ros2/examples at `cc721964a79192e46db0111c0ba9f6a831fc9395`. Build from source under a fresh prefix with the stock Lyrical distribution, Clang 21 and Release optimization. The first colcon invocation passed -j32 to Make despite CMAKE_BUILD_PARALLEL_LEVEL=1 and hit the scope limit. Set MAKEFLAGS=-j1 and PYTHON_CPU_COUNT=1 as well. All nine packages finished in the serial invocation, with 11013 MiB minimum host memory available. The hook and kernel module were the upstream 2.4.1 release.

Run the [rehearsal job](../rmw-agnocast/rehearsal/README.md) from the repo root. The first PID capture helper inherited the heap hook before it exec'd the application, and registration returned EINVAL. The final helper sets LD_PRELOAD immediately before exec. The library must also retain its basename libagnocast_heaphook.so inside the container. The peer used its own network and IPC namespaces and had no Agnocast device or overlay.

All six cases passed the executable hash, library map and ordered payload checks. The native-only listener and local recorder received seven messages. Each manual gateway restart run recorded all 20 messages locally and 13 on the stock network peer. Samples 2–6 and 15–19 reached both recorders; 8–12 reached only the local recorder. RMW-triggered Cyclone startup recorded seven on each side. Cyclone rollback received seven using the same application binaries. Minimum host memory available during the runtime matrix was 10453 MiB. [Sequence and identity evidence](../rmw-agnocast/rehearsal/migration-result.json).

For API compatibility, build all 16 GoogleTest executables from ros2/rmw_implementation release 3.1.6 at `b2083abba8c13900acf55f1dbdb8447757ff2b75`. Build the executor, subscription, loaned-message and node-graph test programs from the same patched rclcpp source. Select rmw_agnocast explicitly in both the CMake cache and environment. This matters when enabling tests in the original build directory, since that directory cached Zenoh for bootstrapping. Run each enumerated case in a separate process with the released hook. Record its exit status, GoogleTest XML and log. Cases with both assertion failures and a skip count as failed.

The RMW inventory had 80 passes, 56 assertion failures, one SIGABRT and one clean skip in 138 cases. The four rclcpp programs had 88 passes and four assertion failures in 92 cases. The [support table](../rmw-agnocast/rehearsal/README.md#api-support-on-the-tested-revision) and [case baseline](../rmw-agnocast/rehearsal/baseline.csv) distinguish positive behavior from known contract gaps. Preserve the successful migration as a regression test. Before general-purpose deployment, prioritize the publisher lifecycle abort and serialization error handling, followed by effective QoS, matched-event accounting, unsupported-loan handling and error-return consistency. The regression comparator rejected an injected change to a formerly passing case. Strict mode rejected all 62 nonpassing cases. Neither a stable baseline nor successful example traffic establishes full RMW conformance.

A second invocation used the full run.sh entry point with a new empty build/rehearsal-confirm workspace, the same pinned inputs, and plain ros2 run for each application. From the repo root with the fixture environment from the rehearsal README:

```bash
sg docker -c 'bash experiments/rmw-agnocast/rehearsal/run.sh build/rehearsal-confirm build/migration-guide/examples build/agnocast-lyrical build/rehearsal1/upstream-rmw'
cmp experiments/rmw-agnocast/rehearsal/baseline.csv build/rehearsal-confirm/conformance-results/cases.csv
```

The clean build finished nine packages in 7 min 28 s. The six runtime cases reproduced the same delivery windows. Each application's hash stayed fixed through its own migration and rollback. The peer's stock package index contained both network RMWs and excluded the native RMW and gateway. The API inventory matched byte for byte across all 230 cases. Minimum host memory available in the confirmation was 11259 MiB for the build, 10208 MiB for the runtime matrix and 10798 MiB for conformance. This completes the automated one-laptop stage. A first-time human walkthrough and physical two-host qualification remain open.

## Correct RMW endpoint lifecycle, codec errors, QoS defaults and matched events

Use the pinned 3.1.6 upstream suite and the four rclcpp programs from the [rehearsal](../rmw-agnocast/rehearsal/README.md). Baseline commit be6f03373 had 80 upstream passes, one publisher abort, 56 assertion failures and one skip. Publisher destruction ignored its node and released a live endpoint on an invalid call. Check the node, implementation and ownership before releasing a publisher, subscription, service or client. Fast CDR's Exception base is independent of std::exception in this Lyrical userspace. Translate it at the serialize/deserialize C entry points. The existing valid C and C++ round trips and both invalid-CDR cases pass.

Resolve system-default liveliness to automatic and accept an infinite lease without creating a native timer. Finite liveliness leases remain unsupported. Matched-event takes now report the current counters even before a transition, while wait readiness still depends on pending changes. The graph watcher previously read its notification queue after the snapshot. Read it first so a change during sampling can trigger another pass. Both match callbacks, matched counters and the explicit infinite-duration endpoint passed their upstream cases. Initialization, shutdown and wait sets now distinguish foreign implementation identifiers from null or zero-initialized handles.

For incremental verification on the provisioned fixture, copy the changed middleware sources into the staged workspace, rebuild rmw_agnocast against that workspace's install, and run the pinned test programs. For a fresh checkout use the full run.sh recipe. The outer run-lyrical.sh memory guard and serial compile flags apply throughout.

```bash
cp src/rmw_agnocast/{context,endpoints,events,graph,rmw,serialization,services}.cpp build/rehearsal-confirm/src/rmw_agnocast/
```

Inside the guarded Lyrical shell, from /ws, using the released hook and Debian prerequisite paths specified in the rehearsal README:

```bash
source /opt/ros/lyrical/setup.bash
cd /ws/build/rehearsal-confirm
source install/local_setup.bash
export MAKEFLAGS=-j1 PYTHON_CPU_COUNT=1 CMAKE_BUILD_PARALLEL_LEVEL=1
colcon build --base-paths src --packages-select rmw_agnocast --executor sequential
cd /ws
export REHEARSAL_HOOK=/ws/build/rehearsal-confirm/libagnocast_heaphook.so
bash experiments/rmw-agnocast/rehearsal/conformance.sh build/rehearsal-confirm build/rehearsal1/upstream-rmw /ws/build/rehearsal-confirm/api-verified
python3 experiments/rmw-agnocast/rehearsal/compare.py experiments/rmw-agnocast/rehearsal/baseline.csv build/rehearsal-confirm/api-verified/cases.csv
```

One overlapping diagnostic run observed two nodes in a graph test expecting one. The conformance job now takes an exclusive checkout-local lock because its processes share domain 177. On the final isolated run 100/138 RMW cases passed, 37 failed assertions and one skipped. All 92 selected rclcpp cases retained their baseline outcomes (88 passing). Twenty RMW cases improved, and no case regressed. Minimum host MemAvailable was 12662 MiB during the final conformance run. Keep remaining failures visible in the case inventory, including native naming, loan capability reporting, finite liveliness QoS, invalid inputs and KeepAll subscriptions.

The six-case live runtime rehearsal also passed on the rebuilt middleware. During manual gateway replacement the Cyclone run delivered 21 consecutive listener samples and the Zenoh run delivered 20. Each stock peer bag contained both required five-sample windows and omitted the checked outage window. Native recording, RMW-triggered Cyclone startup and Cyclone rollback passed. Minimum host MemAvailable was 13916 MiB. This was a functional regression run.

## Align loan capability reporting and ROS endpoint validation

Starting from 5767c110c, the pinned upstream fixtures use C message type support while native shared loans contain C++ objects. Keep can_loan_messages false on those C-layout endpoints. Previously an empty reader returned success before checking its loan capability, and return/publish of an unsupported loan could report an invalid pointer instead. Check capability before queue access or loan return. The four fixtures now verify unsupported results and skip cleanly. For loan-capable C++ callers, normal take and take-with-info validate their respective outputs. The ordinary typed take still permits omitting metadata.

Share the existing initialized-handle check across topic, client and service APIs so a foreign handle receives the specified error before its private data is accessed. Public endpoint creation now validates ROS topic/service names, node names and namespaces. Creating a node after shutdown and querying a missing content filter return errors. Check service type support at creation. Internal RPC route names continue to be constructed by the transport.

Rebuild the staged middleware and run the pinned conformance script as in the preceding entry, copying the changed standalone.hpp along with the .cpp files. Use api-loan-confirm as the fresh results directory. All 230 cases ran. The upstream totals were 125 passed, eight failed and five skipped. Compared to the preceding baseline, 25 failures became passes and four became verified upstream skips. All 92 selected rclcpp results were unchanged (88 passes). The regression comparator flagged the four changed skips for manual review before updating the inventory. Minimum host MemAvailable was 12629 MiB.

The provisioned laptop also has the existing loadable_probe binary and its Autoware planning message overlay. The following runs select the staged middleware install as the final overlay and use its released hook. The probe checks shared object and nested-storage addresses, retains a callback loan across subscription teardown, throws in a callback and publishes an ordinary copied message. Both message types passed four samples each in both reader modes.

```bash
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
ROS_DOMAIN_ID=181 experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/run-loadable.sh --rehearsal build/rehearsal-confirm path
ROS_DOMAIN_ID=181 experiments/buffer/run-lyrical.sh bash experiments/rmw-agnocast/run-loadable.sh --rehearsal build/rehearsal-confirm trajectory
export REHEARSAL_HOOK=/opt/ros/jazzy/lib/libagnocast_heaphook.so
sg docker -c 'experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/rehearsal/runtime.py build/rehearsal-confirm build/rehearsal-confirm/api-loan-runtime'
```

All six live migration cases passed. Both manual gateway restart runs maintained 21 consecutive local listener samples, and the remote bag checks passed on Cyclone and Zenoh. Runtime minimum host MemAvailable was 11868 MiB.

The eight remaining upstream failures split into four raw transport-name cases, three cases involving finite liveliness QoS, and one reliability mismatch-count case. The last fixture creates a best-effort publisher and reliable subscriber, but calls rmw_qos_profile_check_compatible with the subscriber profile first. In an independent copy of test_rmw_implementation 3.1.6, swap the two profile arguments in TestSubscriptionUse.count_mismatched_subscriptions, build the test_subscription target and run that case with the native RMW and released hook. The corrected direction passed on the same middleware. The original test and its failing status remain in the regression inventory.

## Correct the subscription mismatch fixture in the rehearsal

The runner extracts the pinned rmw_implementation 3.1.6 revision and applies a one-line test patch before building. The mismatch test now passes the best-effort publisher profile first and the reliable subscriber profile second to rmw_qos_profile_check_compatible. Its existing assertion checks for zero matched publishers. The unmodified suite result is preserved in commit e63b0eecf.

Rerun rehearsal/conformance.sh from the guarded Lyrical environment described above with a fresh result directory. The api-direction-replay run completed all 230 cases. A row-for-row comparison against e63b0eecf showed exactly one change, TestSubscriptionUse.count_mismatched_subscriptions from failed to passed. The corrected RMW suite has 126 passes, seven failures and five skips. The selected rclcpp programs have 88 passes and four failures.

## Resolve the remaining pinned Lyrical conformance failures

Starting at d18bee148, the fixture had seven RMW assertion failures and four in the selected rclcpp suites. The fixture correction and upstream test sources were held fixed. Work used the colcon Release overlay, released Agnocast 2.4.1 module and heap hook, and the sequential memory guard.

* QoS comparison previously rejected any lease the ordinary topic transport could not create. Resolve system defaults, then compare offered and requested reliability, durability, liveliness kind, lease and deadline. The application probe checked equal leases and both orderings of unequal leases.
* Give raw names their own domain-scoped routes and graph matches. Long private request/reply names exceeded Agnocast's name limit when a client GID and service type hash were included. Hash the full raw endpoint name (and timed ordinary RPC paths) into a fixed-size route component. The probe registered ordinary and raw publishers with the same name, verified separate graph lookups and delivered only the raw payload to the raw reader.
* Report actual request/response endpoint QoS. Private RPC transports enforce deadline compatibility and frame expiry. A server with a finite automatic lease renews its locked graph record with a monotonic timestamp every third of a lease period. A client checks a fresh timestamp after matching the request route. The released module and heap hook needed no changes. A two-process test exercised deadline, lifespan and lease individually, then together under a raw name. An idle server stayed available over three lease periods. Stopping it expired its lease, resuming restored request/reply, and killing it removed availability.
* Direct event takes now read status even with zero change. Wait-set readiness still depends on a status change. The rclcpp callback disable/enable fixture passed on both native RMW and a separate Cyclone control. A real native publisher/subscriber generated offered and requested deadline misses and recovered after the pause.
* The native reader uses a bounded queue for KeepAll. Newly arriving samples at capacity report MESSAGE_LOST and leave already queued loans intact. With a paused application, paced native ingress and 272 numbered payloads of 4 KiB plus a sequence prefix, the application retrieved the first 256 in order, observed exactly 16 losses and received a fresh sample after draining. This probes local admission. Native ingress saturation, unlimited retention and reliable writer backpressure are outside that guarantee. Writer KeepAll remains unsupported.

To repeat from a fresh workspace, run the checkout's rehearsal/run.sh as documented in experiments/rmw-agnocast/rehearsal/README.md. To repeat only the application QoS checks in the existing laptop fixture:

```bash
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
experiments/buffer/run-lyrical.sh env -i HOME=/tmp PATH=/usr/bin:/bin bash experiments/rmw-agnocast/rehearsal/contracts.sh build/rehearsal-confirm
```

The incremental run rebuilt rmw_agnocast from staged sources and ran rehearsal/conformance.sh against rmw_implementation 3.1.6. Comparing api-contract-final/cases.csv with the previously committed baseline changed exactly eleven rows from failed to passed. All 92 selected rclcpp cases passed. The RMW suite recorded 133 passes and five upstream skips (four C-layout loan cases and one publisher preallocation case). Minimum host MemAvailable during the conformance sweep was 11138 MiB.

The six runtime.py scenarios passed in api-contract-runtime, including manual Cyclone and Zenoh gateway restarts with local continuity and remote SQLite bag readback, automatic Cyclone startup and rollback. Both manual restart cases delivered 20 local listener samples. This run used two containers on the laptop and recorded 11009 MiB minimum host MemAvailable. The checked-in contracts.sh also passed a second time. run-loadable.sh --rehearsal build/rehearsal-confirm passed for both path and trajectory in loan and copy modes. The runs establish API behavior and migration regressions. They did not measure Universe latency.

## Reader overload and Universe regression after the QoS fixes

Tested the unchanged standalone middleware at 3f60d0929 in the Release colcon rehearsal. One ordinary publisher sent 64 KiB numbered PointCloud2 messages to two independent reader processes. An application-level stall of 272 frames, repeated twice per configuration at 10 and 50 Hz, left the healthy reader with 2,376/2,376 in order in the final run. KeepLast(8) preserved the newest eight during each stall. KeepAll preserved the oldest 256 and reported 16 losses per stall. Both received all recovery markers. An independent preliminary run reproduced the delivery counts. The first attempt incorrectly checked pool unlink immediately after exit. The released daemon checks once a second. Waiting for removal of all three PID-specific pools passed in the final run at nine 100 ms intervals.

The KeepAll publisher retained 16.74 MiB of physically allocated pool blocks after the first drain and reused them on the second fill. Both reader pools stayed at 16 KiB. At 10 Hz the healthy reader's p95 rose from 349 to 477 µs under a stalled KeepAll peer. The publisher's longest call was 760 µs. This tests application admission, ordinary typed takes and paced ingress. The first-fill cost and the footprint of retained full-sized clouds matter when choosing a deployment history budget.

Ran two five-round three-LiDAR batches with native bundled CIE, standalone CIE, Cyclone DDS and Zenoh, all O3 and sequential. The new runner checks the actual standalone RMW and dependency paths to avoid measuring an older performance overlay. In the first batch, one paired launch exceeded the engineering milestone at 1.23× p95. The repeat batch had no such excursion. All 960 outputs and metadata passed including 480 intentional partial groups. Across both batches standalone/native full-group latency was 0.91× at median and 0.76× at p95. Whole-launch CPU was 1.52×. Keep the bounded reader policy for this laptop pilot and retain the five explicit conformance skips. This experiment required benchmark changes only. Minimum host MemAvailable across all Universe launches was 10388 MiB.

For the laptop pilot, accept the measured CPU tradeoff and defer CPU tuning. The 1.52× ratio includes startup and shutdown. If a deployment CPU budget becomes binding or sustained load causes missed deadlines, measure steady-state CPU separately before choosing an optimization.

[Exact reproduction commands, per-cloud and per-group records, paired timing and resource measurements](../rmw-agnocast/standalone/workload-results/rehearsal-3f60d0929/README.md)

## Resolve BEST_AVAILABLE service durations before native route selection

On 2b18c535f the new rclcpp SetBool probe created four pairs on distinct names. Each pair requested either the Lyrical BEST_AVAILABLE deadline or lease on one endpoint, using ServicesQoS defaults on the other. It exercised both assignments of client and server. All four discovery waits timed out. The endpoint with the sentinel also failed the actual-QoS check. No pair reached a reply. This reproduced the failure with the unchanged native RMW and the released hook.

The Lyrical definitions of RMW_QOS_DEADLINE_BEST_AVAILABLE and RMW_QOS_LIVELINESS_LEASE_DURATION_BEST_AVAILABLE in rmw/types.h specify the corresponding service defaults for clients and services. Rpc now normalizes those durations before encoding a native route, then supplies its effective profile to every private request and response endpoint. A default-equivalent lease takes the ordinary availability path. Explicit finite leases retain their heartbeat.

To repeat with a built laptop rehearsal, export LYRICAL_ROOT from build/agnocast-lyrical/universe-root and run experiments/buffer/run-lyrical.sh env -i HOME=/tmp PATH=/usr/bin:/bin bash experiments/rmw-agnocast/rehearsal/contracts.sh build/rehearsal-confirm. Each of the four lines beginning /best_ now reports ready=1, reply=1, server_qos=1 and client_qos=1. Each QoS check covers both durations on the request and response sides. The two-process finite-lease test passed idle, expiry, resume and death, and the deadline and bounded-reader checks passed. Rehearsal conformance.sh followed by compare.py matched all 230 previous outcomes: 133 RMW passes, the same five skips, and 92 rclcpp passes.

The fresh migration rehearsal used commit eef7ab40c. Stage a new workspace with rehearsal/stage.sh, the pinned examples checkout and checksummed schemas described in rehearsal/README.md. In a clean Lyrical userspace, use the Release flags from rehearsal/build.sh and build sequentially in three colcon invocations: the five middleware packages, the two example packages, then the two gateway packages. Source the workspace install after each invocation. This laptop run used a common install prefix so runtime.py could verify package paths, application hashes and loaded libraries. The compiler and schema inputs were pre-provisioned. It did not exercise host provisioning.

All three build stages passed. The lowest host MemAvailable during the build was 8781 MiB with a 1200 MiB scope limit and one compile job. Run rehearsal/contracts.sh against the new workspace to verify all four default/BEST_AVAILABLE pairs and explicit finite leases again. Run rehearsal/runtime.py under the guard with the released hook and default Docker Engine. All six cases passed. Manual Cyclone and Zenoh gateway restarts preserved local recording, yielding 21 and 20 listener samples respectively, with 13 decoded remote bag samples in each case. Configured automatic Cyclone startup and stock Cyclone rollback passed. The tutorial's manual-gateway colcon command also built both gateway packages into a separate prefix in a fresh Cyclone shell with no inherited compiler or schema-catalog exports. The installed topic_gateway CLI started successfully. This was an automated rehearsal on one laptop. An independent developer walkthrough is still open.

## Use Lyrical's default storage in the migration tutorial

The former SQLite3 flag supported a verifier that opened the database directly. Native Agnocast delivers serialized messages to the stock recorder independently of the disk format. Both tutorials now omit the storage argument. The rehearsal opens each finished bag with rosbag2_py.SequentialReader, checks that both the metadata storage identifier and the distribution default are mcap, verifies the topic type, and deserializes the numbered CDR payloads. The existing sequence, outage-window and duplicate checks still apply.

On the provisioned laptop, export LYRICAL_ROOT from build/agnocast-lyrical/universe-root and REHEARSAL_HOOK=/opt/ros/jazzy/lib/libagnocast_heaphook.so. Run the following with a fresh evidence directory and the built standalone install.

```bash
sg docker -c 'experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/rehearsal/runtime.py build/standalone-extraction build/standalone-extraction/runtime-mcap-repeat'
```

A separate rate check used a native UInt8MultiArray publisher and stock native recorder with identical defaults apart from the explicit SQLite3 selection in the control. Start the stream after the subscription matches, publish 120 numbered 256 KiB payloads at 30 Hz, stop the recorder cleanly, then deserialize every record and verify its sequence and payload hash. The order was SQLite3, default MCAP, default MCAP, SQLite3. Both formats recovered all 240 of their frames at the offered 7.5 MiB/s. This checks delivery at one load on the laptop. It does not measure maximum throughput, CPU or compression performance.

All six migration cases passed against the extracted standalone build. Native and remote MCAP readback verified the expected payload windows before and after the manual gateway restarts, and local recording covered both outages. Minimum host MemAvailable during the final rehearsal was 9713 MiB.

## Diagnose 10 Hz loaned Path dispatch on the accepted colcon build

At 98acc58fa on the Ryzen laptop with kernel 7.0.0-44-generic, use the matching rehearsal-confirm O3 Agnocast, rclcpp, RMW, and heap hook with the release-cie benchmark. The old private tracing library predates get_registered_domain_id and failed to load in a pilot. Exclude the pilot. Relink the two instrumented Agnocast objects against the rehearsal objects. Native uses bundled CIE and standalone uses standalone CIE with direct wait, ready route and drained eventfd. Both use blocking waits. Use a Cyclone-free distro for standalone. Run one launch at a time in the 512 MiB memory scope.

The unit is publish stamp to application callback entry for a loaned 64-pose Path. Each launch verifies 60 frames, including the shared message, vector and string addresses. Exclude ten warmups and pool 50 steady frames per launch. Six alternating native/standalone pairs gave median/p95 of 42.22/57.75 and 64.81/100.12 µs. One native launch had three steady frames at 61.8–261.8 ms. Keep these in the results. The session ran on a shared laptop.

In three separate traced launches per stack, the native/standalone median intervals in µs were 8.45/10.60 from publish return to blocking wait return and 0.96/27.78 from loan acquisition to callback. The standalone interval from queue timestamp to rcl_wait return was 7.19 µs, from rcl_wait return to take entry 11.60 µs, inside take 3.09 µs and from take return to callback 3.28 µs. Marginal medians use different timestamps and tracing adds overhead. The host restricted sched_wakeup and sched_switch tracepoints. The unprivileged diagnostic sampled the worker's schedstat around successive waits and matched its wait return to the loan by timestamp. The counter showed zero runnable delay in all 144 matched single-switch native intervals and in 139 of 141 standalone intervals. This counter cannot resolve exact kernel wakeup/switch-in timestamps or exclude scheduler effects on outliers.

Two additional traced standalone runs split time between wait return and take entry. Median ready-selection time was 1.97 µs and the whole loan-capability check took 1.42 µs. On the unmodified build the once-only warning checked logger severity after its first emission. A private rclcpp candidate used a relaxed atomic flag to skip that lookup after emission. The capability check and warning remained active. Each standalone Path launch printed the warning once. Verify rclcpp resolution with ldd before timing. Six alternating control/candidate pairs measured 68.12/118.37 µs versus 69.42/122.00 µs median/p95. Two-edge 32,768-point crop at 10 Hz, six pairs, gave 444.88/760.53 versus 437.25/797.39 µs. Each of the 24 treatment/control launches verified all 60 frames. The candidate gave no reproducible Path improvement. Leave the production libraries as built.

Local reproduction uses the run scripts and diagnostic sources under build/standalone/scheduler-n28. Run at the colcon checkout root. Give each invocation a fresh output directory. The temporary build directory also holds the raw clocks, frame values, one-source candidate and shared-library fingerprints.

```bash
runner=build/standalone/scheduler-n28
DIAG=1 ROUNDS=3 bash "$runner/run.sh" "$runner/replay-trace" --paired
ROUNDS=6 bash "$runner/run.sh" "$runner/replay-baseline" --paired
COMPARE=1 ROUNDS=6 bash "$runner/compare.sh" "$runner/replay-dispatch" --paired
DIAG=1 ROUNDS=2 bash "$runner/phases.sh" "$runner/replay-phases" --paired
bash "$runner/crop.sh" "$runner/replay-crop" --final-cie --paired
```

## Narrow the wakeup after direct-reader sample admission

On the 98acc58fa colcon worktree, the preceding Path trace put a median 6.66 µs between the queued-sample timestamp and rmw_wait return, and 0.58 µs between rmw_wait and rcl_wait return. The control broadcasts the context condition variable and signals registered poll descriptors on each admission. A wait set containing a direct reader polls its native route descriptors. Test skipping the condition-variable broadcast only for a direct reader admitting an ordinary sample with no finite deadline. Keep signaling all registered pollers and preserve full notifications for other readers, rejected samples, and deadline-enabled readers. This is a private one-object Release RMW variant linked against rehearsal-confirm. The rclcpp library and both CIE executors are unchanged.

Run serially in the stripped Lyrical environment on the laptop with the 512 MiB runtime guard. Each Path and crop launch checked 60 frames and discarded ten warmups. The Path checker also compared all three nested loan addresses. The runners checked the loaded RMW in the Path reader and in all three crop processes. Each uninstrumented batch used six launches per arm. The independent Path confirmation used all six orders of control, candidate and native. The earlier unmodified control is always the comparison arm in the same batch.

| Workload, pooled median / nearest-rank p95 in µs | Unchanged | Candidate | Native + bundled CIE |
| --- | ---: | ---: | ---: |
| 10 Hz loaned Path | 87.94 / 179.82 | 79.84 / 173.67 | |
| Independent 10 Hz Path confirmation | 84.37 / 160.48 | 82.94 / 160.79 | 57.94 / 120.49 |
| 10 Hz two-edge crop, 32,768 points | 552.64 / 851.77 | 533.79 / 907.73 | |

Across each Path batch the candidate won four of six paired medians and three of six p95s. It won five of six crop medians and two of six crop p95s. In the confirmation, median whole-launch child CPU was 0.210 s control, 0.213 s candidate and 0.140 s native. The standalone candidate remained 1.43× native at the Path median and 1.33× at p95.

In a separate traced batch (150 steady frames per arm), queue to rcl_wait return fell from 8.50/14.89 to 7.73/11.47 µs. With a pthread_cond_broadcast timing probe, the interval measured 8.89/15.75 and 7.45/12.18 µs. The control made one broadcast per ordinary frame at the median; the call itself took 0.23 µs median. Cross-thread effects and noise can affect the enclosing interval. These trace timings exclude the initial test-publisher work and include instrumentation overhead. After review, adopt the tested direct-reader notification change in the experiment and standalone repositories. The earlier rclcpp warning-lookup candidate remains a benchmark result. The end-to-end improvement was small in the confirmation and the crop tail moved up.

The old poll_check executable passed in the stripped rehearsal with the candidate selected for ordinary direct polling, exact-route polling, retained eventfd and drained eventfd. Each verified timeouts, simultaneous guard/data, independent take, two-route burst ordering, RPC, deadline and shutdown. A copied crop harness first resolved its YAML relative to its new location and failed before collecting a sample. Restore the fixture's original source-relative configuration path. The results above use the complete fresh crop batch. The first correctness launcher exited during colcon setup under nounset; the corrected launcher completed all four modes.

The private candidate diff, binary fingerprints, raw measurements, and reproduction runners are in build/standalone/queue-wake. The runners use the built rehearsal and the previous scheduler-n28 trace hooks. Run the following commands from the experiment worktree using fresh output paths.

```bash
d=build/standalone/queue-wake
COMPARE=1 DIAG=1 ROUNDS=3 bash "$d/compare.sh" "$d/repeat-trace" --paired
COMPARE=1 ROUNDS=6 bash "$d/compare.sh" "$d/repeat-path" --paired
COMPARE=1 DIAG=1 ROUNDS=3 bash "$d/broadcast.sh" "$d/repeat-broadcast" --paired
COMPARE=1 ROUNDS=6 bash "$d/confirm.sh" "$d/repeat-confirm" --paired
bash "$d/crop.sh" "$d/repeat-crop" --final-cie --paired
COMPARE=1 DIAG=1 ROUNDS=2 bash "$d/routes.sh" "$d/repeat-routes" --paired
```

A final two-pair trace matched 100 steady frames per arm to the return from acquire_routes. Median queue timestamp to route return was 5.49 µs control and 4.53 µs candidate. Route return to rmw_wait return was 2.46 and 2.60 µs. Most of this interval elapsed while the admitted sample was returning through the native receive path. Lowest sampled host MemAvailable across the timing batches was 13,817 MiB. All 58 timed or diagnostic launches verified 60 frames each.

## Automate the four-stack workload replay from a standalone revision

The original comprehensive replay required individual commands and selected fixture-specific install prefixes. To run it on a later standalone checkout, resolve its requested Git revision, archive its five middleware packages into a fresh workspace and use the rehearsal's sequential Release colcon build. The guarded Lyrical launcher mounts the new RMW, rclcpp and Agnocast package prefixes read-only over the fixture paths inside the benchmark namespace. During the Path fixture, verify all three libraries against the subject files by device and inode in the standalone reader before launching the writer. Retain both CIE executors, native/DDS/Zenoh control configurations and warmup rules from the original fixtures.

The runner records the subject commit, experiment checkout state, library hashes, stage exit codes, delivery, failures, resources and per-stage latency ratios to native and the archived baseline. Full mode continues independent stages after a workload failure. Check the multiset of case, transport and round identifiers against the 276-launch reference before accepting coverage. Smoke mode requires all four transports in one 10 Hz Path round. Start from the provisioned colcon experiment checkout and supply a new directory each time.

```bash
bash experiments/rmw-agnocast/standalone/benchmark.sh smoke build/standalone/suite-smoke-final-n28 ../rmw_agnocast
```

To check report generation independently, run analyze-final.py on build/standalone/full-524ad8a37 with a fresh destination. Run analyze-pressure.py on the archive's pressure and churn directories with the same destination, then run compare-benchmark.py full on that destination. Reprocessing produced the historical 276 launch identities and all 422 steady-state summary rows, each at 1.0× its own archived median and p95. The command returned nonzero for the two historical standalone tracker failures and reproduced failures.csv and summary.csv byte for byte. Removing one launch from a copy with an empty failures.csv also returned nonzero and identified the missing case, transport and round. Reusing an existing output directory failed before starting a build.

An initial development smoke run stopped when the build helper was edited during its execution. The final smoke run used a fresh directory and pinned standalone revision 6c5c05b. The complete timed workload matrix was deferred at the user's request. See the [benchmark instructions](../rmw-agnocast/standalone/BENCHMARK.md) for prerequisites, report files and the full invocation.

The final five-package build and all four smoke stages exited zero. Native CIE, standalone CIE, Cyclone DDS and Zenoh each delivered 60/60 frames at 10 Hz, with 50 timed after warmup. The standalone reader confirmed the three library identities. Minimum observed build headroom was 13,363 MiB.

## Run the benchmark in Docker from the normal host login

The earlier smoke ran under the IDE's AppArmor context. A transient service run via systemd-run --user under the normal user's unconfined context reproduced the host's bubblewrap UID-map denial. Sudo selected root's user manager. The benchmark now defaults to Docker Engine's default context. The image is local/autoware-migration:awf-buffer-lyrical-zenoh. It lacks clang-21 and the complete control prefix, so bind the matching exported Lyrical /usr, alternatives, loader cache and selected ROS prefix read-only. Bind the experiment workspace writable at /ws, forward the Agnocast device, and run with the caller's numeric UID and GID. Each same-host graph shares one container with private IPC and loopback networking. Select the Cyclone-free ROS prefix when creating a standalone container, including for the timed Universe runners. The memory guard monitors host headroom around docker start; Docker enforces the payload's cgroup memory and swap limits and the launcher removes the container on exit.

Use the smoke and full commands in the [benchmark guide](../rmw-agnocast/standalone/BENCHMARK.md) from a normal account with access to the local Docker Engine. Lyrical comes from the mounted container filesystem. The opt-in bubblewrap backend remains available for historical comparisons. Runtime-engine differences are recorded in provenance.txt.

The normal user-manager execution context verified UID 1000, memory.max 536870912, memory.swap.max 0, clang++-21 and a stripped prefix. A command returning 37 propagated that status through the guard. All four 10 Hz Path arms passed using the earlier subject build. A fresh end-to-end smoke used the command below. The original preflight looked for libddsc.so at the ROS prefix root; the full prefix contains librmw_cyclonedds_cpp.so there, so the preflight checks the ROS plugin in both prefix variants.

```bash
systemd-run --user --wait --pipe --quiet --working-directory="$PWD" bash experiments/rmw-agnocast/standalone/benchmark.sh smoke build/standalone/docker-login-smoke-n28 ../rmw_agnocast
```

The Docker build completed all five packages in 6 min 9 s with 13,233 MiB minimum host headroom. Native CIE, standalone CIE, Cyclone and Zenoh each verified 60/60 frames. The standalone reader checked the identities of all three subject libraries. Build, path, analyze and compare exited zero. This was a smoke check; full-suite performance under Docker is still unmeasured.

## Restore Universe fixtures in the Docker replay

The November 28 replay built the standalone subject and passed Path, ownership and functional checks. The crop executables exited 127 before collecting samples. Docker lacked the host CUDA 13 toolkit used to link the Universe fixtures. Mounting that toolkit exposed a second loader failure: the exported Lyrical filesystem contained a placeholder libcuda.so.1. The Docker launcher now mounts the toolkit and host NVIDIA libraries read-only and puts the driver directory on the loader path. Full mode runs ldd on endpoint, crop and libuniverse_crop.so in both ROS prefixes before starting the build. The CPU workload still runs without a GPU device mapped into the container.

Reused the subject built by replay-261128105500 and ran sequentially with BUFFER_BENCHMARK_ENGINE=docker. In build/standalone/cuda-runtime-validation, one four-stack round of each straight and branched crop at 10 and 50 Hz delivered all 960 frames. The complete bench-universe.sh nominal --cie-nominal batch passed all 16 launches with 24 synchronized clouds and metadata per launch. All 12 bench-pressure.sh pressure launches verified 32 pairs each. All six bench-churn.sh churn launches verified first-cloud delivery, 78 raw messages and 59 crop outputs each. One stripped-prefix standalone run-sustained.sh launch produced 596/596 steady tracks and replayed 600/600 bag records with source stamps and sequences verified. Its minimum host MemAvailable was 12,457 MiB. These targeted repeats cover startup and delivery. They do not replace the full latency matrix or establish the original churn exit's cause.

The pressure analyzer now identifies missing logs, counters and completion records and still outputs verified launches. Reprocessing the failed batch retained four complete native pressure launches and exited nonzero. Removing near_stall_start_ns from one otherwise good native launch named the missing counter and preserved the other eleven launches. Reanalysis of the complete archived baseline reproduced its pressure and churn CSVs byte for byte. For a fresh full replay, follow the command in the [benchmark guide](../rmw-agnocast/standalone/BENCHMARK.md) and use a new output directory.

## Native double-rate crop process exited during replay

In replay-261128105500, the first fourteen double-rate launches verified 24 synchronized clouds and metadata each. In double/native-4.log the fixture saw a writer and reader on every expected route, then the native crop container reported “shm_open failed: No such file or directory” and exited 1. Roughly 25 seconds later the sink threw “unexpected number of clouds or metadata records” and aborted. The final standalone default round was never launched because the double-rate runner stops at its first failed launch. Independent stages continued. Preserve the failed native trial. Its log lacks the shared-memory object name and publisher PID, so the reason for its absence remains unresolved.

The Universe batch now ends a failed launch report with the per-round log path and its first error line. Verified shell syntax with bash -n and replayed the diagnostic extraction on double/native-4.log through the outer runner’s 12-line output limit. This change affects reporting only. The ongoing full replay was left undisturbed.

In replay-261130090000 the standalone crop10 hybrid round 2 subscriber exited 1 on the first frame. Its first error was shm_open returning ENOENT. Both the publisher and crop reported one publisher loan during shutdown. The same replay recorded this error in pressure/standalone-1.log and regions/native-1.log, while its double-rate stage passed. The prior replay-261129093000 recorded it in double/native-2.log. This establishes recurrence across native and standalone on Docker. The logs do not record the object name or its creation/unlink history. Preserve each failed launch in comparisons. The crop batch now prints the launch path and first error after its tail, following the Universe runner. Checked with bash -n and the saved hybrid-2 log through the outer 12-line limit.

## Docker cleanup after graph exit and a native pool-lifetime trace

Used the existing 6c5c05b subject in build/replay-261130090000/subject/install with BUFFER_BENCHMARK_ENGINE=docker and BUFFER_RUNTIME_ONLY=1. Previously the graph ending let Docker stop container PID 1 immediately. The launcher now runs the payload as a child, preserves its status, and allows the private container's Agnocast daemon up to five seconds to remove remaining /dev/shm/agnocast@* names. A timeout lists residual names and fails an otherwise successful command. The launcher only observes the names. Timing inside the graph finishes before this wait. Shell syntax and isolated tests covered success, payload status 37, cleanup timeout, and simultaneous payload failure and timeout.

Run bench-crop.sh NEW_CROP_DIR --final-cie --paired with the above environment from this checkout. All eight 10 Hz launches verified 60 frames each. Every graph left one to three names at payload exit and all drained. Then ran bench-universe.sh NEW_DOUBLE_DIR --cie-regression, bench-pressure.sh NEW_PRESSURE_DIR saturation and bench-pressure.sh NEW_REGIONS_DIR regions sequentially. Pressure passed 12/12, regions passed 8/8. Double-rate failed immediately in native round 1 with the same crop-process shm_open ENOENT. Minimum headroom over these workloads was 7127 MiB. Keep the failure in the record. The teardown change helps normal cleanup but does not establish a fix for the reader failure.

For a diagnostic control, ran the ordinary native double-rate run-pipeline.sh under unprivileged strace -f -ttt inside the private container, with openat, unlink, unlinkat and exit_group enabled. Saved the container IPC namespace, graph log and pool operations under build/standalone/drain-n30. In this passing launch the graph created five pools named for PIDs 61 through 65. Before the first reader open, process 69 attempted to unlink agnocast@18; the call returned ENOENT. No creation for that name appears in the traced descendants. The three reader opens succeeded, and the daemon later removed all five graph pools. This establishes an unmatched cleanup request in a healthy launch. It does not identify the source of that request or prove that an unlink removed a live pool in the failed native round. The diagnostic launch is excluded from performance comparisons.

### Correlate the driver exit worker with the saved pool trace

On 7.0.0-44-generic, the loaded Agnocast module srcversion from /sys/module/agnocast/srcversion matched modinfo -F srcversion agnocast. The installed DKMS agnocast_ioctl.c also matched the experiment copy byte for byte. Compare userspace epoch timestamps with journalctl -k -o short-unix --since @1796008008 --until @1796008051 -g 'has exited'. In the failed drain-n30 native double launch, the reader reported ENOENT at 1796008019.398834; the first logged driver exit cleanup in this window was at 1796008019.426274, about 27 ms later. In the successful traced control, PID 69 attempted to unlink agnocast@18 at 1796008218.664014; the first logged exit cleanup in the @1796008214 to @1796008224 window was at 1796008221.293273. The driver prints this message at the end of exit processing. These are ordering observations, not direct measurements of death or dequeue. PID 18 was outside the set of observed creators; its origin remains unknown.

Inspection of the installed registration, exit worker and dequeue paths shows that an ordinary application's exited process record persists until daemon dequeue, while an exiting unlink daemon's own record is removed directly. The former records retain the IPC namespace pointer for matching. Dequeue returns the saved local PID to userspace and commits removal of the record before userspace attempts the unlink. This explains why the existing exit journal cannot identify the record responsible for a particular unlink. A useful driver diagnostic would correlate a record identifier, local/global PID and IPC namespace identity at registration and dequeue, and include the requested pool name at reader open failure. This inspection used the saved logs and host journal only.

### Implement opt-in pool registration and dequeue diagnostics

Each registered production process record receives a module-local monotonic ID under the existing registration lock and saves the IPC namespace inode from the registering caller. Two dynamic-debug sites, pool_register and pool_dequeue, emit the ID and the global/local process IDs. The latter compares the saved registration inode with the current daemon caller inode, without dereferencing an old namespace pointer. Dequeue describes selection of a record, before the userspace copy and final unlink. Compare with the daemon syscall result to establish whether deletion succeeded. The userspace reader now includes the object name, operation and caller PID on shm_open failure. The experiment and standalone copies of agnocast.cpp are byte-identical.

Built the module in build/standalone/pool-identity-n30/module. From that copied source directory run make -j1 -f /lib/modules/$(uname -r)/build/Makefile M="$PWD" modules. modinfo -F vermagic showed 7.0.0-44-generic, and readelf -S and strings verified both sites in a dynamic-debug build. The existing host module remains loaded. Live correlation requires a diagnostic module load and enabling the two dynamic-debug sites before the graph starts.

In the provisioned Lyrical container, sourced the replay-261130090000 subject install and built agnocastlib with colcon Release, clang-21, a single worker and isolated build/install/log directories under build/standalone/pool-identity-n30. Minimum observed build headroom was 8291 MiB. In a stripped-prefix container, sourced the subject and diagnostic installations, selected RMW_IMPLEMENTATION=rmw_agnocast, and ran python3 build/standalone/pool-identity-n30/check-reader.py. A child attempting a read-only open of its own absent pool printed pool=/agnocast@24 operation=open caller_pid=24 and exited 1 as expected. This validates reporting. The naturally occurring failure has yet to be captured with the diagnostic module active.

### First live diagnostic capture

With both pool dynamic-debug sites enabled and loaded module srcversion 22592AD5CCC6976085A3B2B, ran one native double-rate three-LiDAR control under Docker using run-pipeline.sh native, SYNC_DOUBLE_RATE=1, SYNC_SHORT_WAIT=1 and UNIVERSE_RELEASE_CONTROLS=1. Used the diagnostic agnocastlib with the existing replay-261130090000 rclcpp and rmw_agnocast packages; cmp inside the container verified the mounted library. Saved graph.log, kernel.log (journalctl -k -o short-unix), and pools.log (strace of the graph's open and unlink operations) in build/standalone/pool-identity-n30/live-byceBu.

The fixture verified all 24 expected cloud/metadata pairs, comprising 12 complete and 12 expected synchronization timeouts. The driver recorded five application registrations and one unlink daemon. All five dequeues matched their registration IDs, global and local PIDs, and the container IPC inode 4026533832. All three read-only opens and all five unlinks succeeded. Minimum host headroom was 7179 MiB, and the host module reference count was zero after shutdown. This is a healthy control on a freshly loaded module; the cause of the earlier ENOENT remains unverified. Exclude this traced launch from performance comparisons.

### Four-workload diagnostic regression and release of the host driver

In build/standalone/pool-identity-n30/regression-mq9wGQ, ran bench-crop.sh --final-cie at 10 Hz, bench-universe.sh --cie-regression at double rate, and bench-pressure.sh with saturation and regions. Used the live-byceBu diagnostic subject and the Docker engine. Local copies of the batch scripts wrap each ordinary graph in strace, save per-launch pools.log and IPC namespace, and verify the diagnostic library mount. The default double-rate runner stops at a delivery failure; resumed only previously unlaunched rounds, preserving all failures. Captured the kernel journal from batch start in kernel.log. Lowest observed host headroom was 6730 MiB.

All 52 scheduled graphs ran. The 16 crop launches passed, eight of 16 double-rate launches passed, eight of 12 pressure launches passed, and six of eight regions launches passed. All fourteen failed launches were standalone under syscall tracing. All eight standalone double-rate launches reported 57 input views and zero copies instead of 60. There was no reported shm_open ENOENT. All 196 application registrations matched exactly one dequeue with the same record ID, local/global PIDs and registration/caller namespace inode; the remaining 32 registrations were unlink daemons.

Ran one additional default standalone double-rate graph with the same driver, diagnostic library, workload settings and memory guard, omitting strace. It verified all 24 expected cloud/metadata pairs and reported 60 input views and zero copies. This single control supports a tracing effect on double-rate delivery; it does not validate untraced pressure or regions. Exclude these diagnostic timings from the performance matrix. Saved the control log and extended kernel journal; reference count zero after the control. Released the driver for host rollback. The earlier natural ENOENT remains unexplained.

With the packaged driver restored (loaded and packaged srcversion 34573590EB9B33A337CB03B), ran the four standalone saturation rounds and two standalone regions rounds without strace. Used the same diagnostic userspace subject as the traced batch. The saved selected.sh in build/standalone/pool-identity-n30/untraced-2uhmux filters the original bench-pressure.sh loop to the standalone arm. Both stages exited zero. Pressure verified 32 cloud/metadata pairs per round and regions verified 24 per round, 176 pairs total. No shm_open failure appeared. Minimum host headroom was 6851 MiB. This closes the delivery follow-up; the historical ENOENT remains unresolved. The pressure/regions comparison changed both tracing and the loaded module relative to the earlier batch, so it does not isolate the effect of tracing alone.

## Lyrical package resolution for the native discovery agent

Checked the standalone checkout at f2860f8 for Ubuntu Resolute amd64 using the default upstream rosdep sources and the official ROS apt repository. Run these from the standalone checkout with no project overlay sourced after refreshing the rosdep cache:

```bash
rosdep resolve --rosdistro lyrical --os=ubuntu:resolute rclcpp
rosdep resolve --rosdistro lyrical --os=ubuntu:resolute ros2agnocast_discovery_agent
rosdep install --simulate --ignore-src --rosdistro lyrical --os=ubuntu:resolute -t exec --from-paths src examples
rosdep install --simulate --ignore-src --rosdistro lyrical --os=ubuntu:resolute -t build -t buildtool -t build_export -t buildtool_export --from-paths src examples
```

The positive control mapped to ros-lyrical-rclcpp. The agent had no rule; the workspace exec simulation identified the agent dependency in agnocastlib as the unresolved key. The tutorial's build-only simulation completed. An independently fetched signed packages.ros.org Resolute index with an empty dpkg status database offered ros-lyrical-rclcpp, while apt-get -s install ros-lyrical-ros2agnocast-discovery-agent returned 100, unable to locate package. There is no installable agent closure to measure from that repository. From the upstream source manifest, the agent directly requires rclpy, python3-yaml, ros2agnocast_discovery_msgs and agnocast_ioctl_wrapper. The latter two also lacked Lyrical rosdep rules. This tests public dependency resolution, not third-party feeds or runtime performance. No package was installed and no manifest was changed.

## Remove native discovery-agent integration from the standalone distribution

Standalone source based on f2860f8 drops the agent exec dependency, package lookup/claim/exec, opt-out, type-file writer, its two call sites and the two dedicated tests. The experiment's native Agnocast source remains the reference. The standalone distribution keeps the packaged driver ioctl layout, shared-memory unlink daemon, native bridge code, RMW graph registry and gateway discovery protocol. The tutorial includes exec dependencies in its rosdep command.

From the standalone checkout, rosdep install --rosdistro lyrical --os=ubuntu:resolute --simulate --ignore-src -t exec --from-paths src examples passed with no application or middleware overlay sourced. The same simulation including build/buildtool/build_export/buildtool_export dependencies also passed. Staged the changed sources and examples with the schema catalog under build/standalone/agent-free-cM0yfi. Ran experiments/rmw-agnocast/rehearsal/build.sh against that workspace with the Docker Lyrical launcher. All nine Release packages built in 6 min 19 s with a single colcon worker.

The evidence directory holds subject.diff, run-checks.sh, the narrowed local and dynamic-route fixtures and per-case logs. From the experiment checkout, bash build/standalone/agent-free-cM0yfi/run-checks.sh ran once with fresh output directories. The standard talker/listener and local default MCAP recorder each delivered the same ordered 0–7 sequence. Both native tooling packages were absent from the indexed environment. The observer process and its type directory were absent during delivery, and native pools drained after shutdown. In the Cyclone-free prefix, the rclpy stock check verified graph discovery, a parameter service, 12 decoded SQLite bag samples, and endpoint removal after abrupt writer exit. The Cyclone gateway dynamically discovered one Int32 route between private Docker islands, delivered 20/20, retired the route, then rediscovered it and delivered 20/20 after endpoint rejoin. Both islands also checked for absence of both native tooling packages. These are same-host functional checks, with no latency qualification.

Renamed the standalone gateway package to rmw_agnocast_gateway. Built that package into a fresh Lyrical overlay over the agent-free middleware and verified the ament prefix, ros2 pkg executables, ros2 run rmw_agnocast_gateway topic_gateway --help, and both installed config files. In build/standalone/gateway-name-OVcuxM, check.py selects the renamed installed executable for both islands. With ISLAND_DISCOVERY=1, the Cyclone and Zenoh trials each delivered 20/20 ordered samples, retired the route, then delivered 20/20 after endpoint rejoin. The existing experiment fixtures retain their historical package name.

## Synchronize the agent-free source and replay all four stacks

Experiment b81e80356 and standalone 03baee9 have identical Git trees for all seven shared packages. The experiment adopts the agent-free library, renamed gateway and updated gateway callers. From the experiment checkout, the full replay command, per-workload measurements and provenance are in the [four-stack replay record](../rmw-agnocast/standalone/workload-results/replay-03baee9/README.md). All 276 timed launches, six churn launches and the functional stages passed. Small Path and straight 10 Hz crop still exceeded the 1.2× latency milestone. All eight sustained runs verified 600/600 bag samples.

## Standalone tutorial clean-checkout rehearsal at 03baee9

Cloned standalone commit 03baee9 locally into build/tutorial-clean-03baee9 in the colcon experiment at 44a1196d7. Used a fresh install directory and the provisioned Ubuntu 26.04 Lyrical userspace with only /opt/ros/lyrical sourced. The documented rosdep install and check satisfied the declared build and runtime dependencies. Clang 21.1.8 was already available from the exported toolchain. This checks an existing ROS developer environment. Fresh OS provisioning was outside this run. Downloaded both REP schemas. The initial catalog also mapped the common schema explicitly, then used the tutorial catalog. The format 3 schema includes its common sibling by relative path.

Built the tutorial's nine packages from src and examples in Release using the step 2 colcon command, one job, in 6 min 16 s. All nine package prefixes resolved under the clean install, the gateway executable was indexed, and ldd on librmw_agnocast.so resolved its dependencies without Cyclone. The packaged 2.4.1 hook in /opt/ros/jazzy/lib on the Noble host matched the mounted hook byte for byte. Runtime peers used an isolated Docker network and separate IPC namespaces on one host. The stock peer had neither the device nor the middleware overlay.

To reproduce the behavioral check, clone the standalone revision under build/ in the experiment worktree, build as in the standalone tutorial with the checkout mounted at its matching /ws/build/ path, then run from the experiment root:

```bash
p=build/tutorial-clean-03baee9
git -C "$p" rev-parse HEAD > "$p/middleware.rev"
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
export REHEARSAL_HOOK=/opt/ros/jazzy/lib/libagnocast_heaphook.so
export BUFFER_RUNTIME_ONLY=1
experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/rehearsal/runtime.py "$p" "$p/evidence-repeat"
```

The baseline, local migration, two manual gateways, automatic Cyclone gateway and Cyclone rollback all passed. Each run checked the hashes of the running talker and listener. Native-only local delivery and the decoded default MCAP bag both contained seven consecutive messages. During manual gateway replacement the native bags retained every sequence, including all five marked outage messages in each trial. The matching remote bags excluded those five and resumed recording after rearming. Decoded remote counts were 13 for Cyclone, 15 for Zenoh and nine for automatic Cyclone. The separate positional CLI check delivered a distinct String in each of four cases, importing and exporting with both backends. The gateway parent had RMW_IMPLEMENTATION and LD_PRELOAD unset. Cyclone used the positional default and Zenoh selected --network-rmw rmw_zenoh_cpp. Logs, decoded sequences and the positional driver are in build/tutorial-clean-03baee9. The lowest headroom reported by the guarded build and runtime commands was 17,424 MiB. Two physical hosts remain unverified.

## Configured gateway lookup in the ament index

Rebuilt the Release rmw_agnocast package over the clean standalone tutorial install in build/gateway-index-lookup. The gateway package stays optional. Setting RMW_AGNOCAST_GATEWAY_CONFIG enables package-prefix lookup and executable validation before joining or starting the gateway. Tested with the experiment checkout's guarded Lyrical launcher and packaged hook. In the sourced overlay, run python3 check.py with local, missing-package and missing-executable as separate arguments in separate processes from the evidence directory. Each case removes the gateway prefix from AMENT_PREFIX_PATH. The last case adds a temporary index marker with no executable. Local initialization succeeded, the missing package error named the overlay prerequisite, and the missing executable error named its resolved path. The final.log rehearsal passed Cyclone baseline, native local, manual Cyclone and Zenoh with replacement, config-only automatic Cyclone, and rollback. The negative.log file contains the rclpy.init diagnostics.

## Explicit network middleware for configured gateways

Removed the Cyclone runtime package dependency and both implicit Cyclone selections. Positional routes require --network-rmw, and deployment JSON requires network_rmw for fixed routes and dynamic discovery. The configured gateway selects its worker RMW independently of the application shell. Rebuilt the gateway over build/gateway-index-lookup/install and replayed rehearsal/runtime.py using fresh output build/gateway-index-lookup/explicit-network. Manual Cyclone and Zenoh, automatic Cyclone, baseline, native local recording and rollback passed. Ten installed-command checks rejected omitted and unknown networks with exit status 2 across positional routes, --config and --join, covering fixed and discovery-only JSON. The normal policy test also rejects missing networks.

## Automatic Zenoh gateway with Cyclone absent

At experiment 114209fa6 and standalone 473ddd6, replayed the config-only launcher against a stock Zenoh peer. Both containers used the provisioned stripped Lyrical prefix and private IPC on the same laptop. Both lacked librmw_cyclonedds_cpp.so and libddsc.so in the ROS lib directory. Only the application container had the device and overlay. Used the tutorial 03baee9 fixture binaries with the subsequent rebuilt RMW and gateway from the gateway-index-lookup workspace. The fixture.json middleware_revision identifies the original tutorial build.

From the experiment worktree with that overlay and a fresh evidence directory:

```bash
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
export BUFFER_RUNTIME_ONLY=1
export REHEARSAL_HOOK=/opt/ros/jazzy/lib/libagnocast_heaphook.so
p=build/gateway-index-lookup
experiments/buffer/run-limited.sh python3 experiments/rmw-agnocast/rehearsal/runtime.py "$p" "$p/zenoh-only-repeat" --zenoh-only
```

The local listener and native MCAP bag held sequences 0–6. The stock Zenoh MCAP bag held 0–7. Both contained the entire common observation window of 2–6. Gateway processes were present until the final opted-in context closed and then exited before container teardown. With the same route selecting the absent Cyclone backend, worker stderr identified the missing librmw_cyclonedds_cpp.so, rclpy.init raised a gateway-join error, and no gateway process survived. Minimum host headroom was 16,462 MiB. Raw output is under build/gateway-index-lookup/zenoh-only-final.

### Native typed bridge plugin and the serialized gateway on Lyrical

Compared reliable LaserScan routes on the Ryzen 9 8940HX laptop using the gateway-index-lookup overlay, Cyclone DDS loopback and packaged heaphook. See [fixture and replay instructions](../rmw-agnocast/plugin-comparison/README.md) and [individual trials](../rmw-agnocast/plugin-comparison/results.csv). The native loader used the generated type factory or fell back with the same native probe and executor. The third arm exercised the installed gateway. All 36 trials delivered all 72 scans in sequence with matching payloads. Minimum monitored host headroom was 9,020 MiB during the matrix.

Across three rotated trials the plugin's median latency was within 5% of generic in all four size/direction cases. Its p95 moved in both directions. The shipped gateway had higher median latency in all four. The gateway forwards serialized data and the local RMW invokes generated CDR callbacks. The end-to-end comparison does not isolate CPU, IPC, executor or codec costs individually. Before introducing a custom-message plugin contract, compare two generic gateway implementations under identical endpoints and route semantics or time the individual gateway stages.

### Isolate export latency before tuning the gateway

Used the same two LaserScan payloads and verified loopback route as the preceding comparison. The [export replay](../rmw-agnocast/plugin-comparison/replay_export.sh) reproduces four A/B series with the existing overlay. The [timing protocol](../rmw-agnocast/plugin-comparison/README.md#export-latency-breakdown) describes the clock boundaries. All 42 trials delivered and verified 72 consecutive samples, showed subscriber demand and reported zero overwritten exports. Minimum monitored host headroom was 8,421 MiB.

For 65,536 ranges the median of trial medians was 476 µs from writer stamp to gateway raw callback, 140 µs to sender pickup, 71 µs to frame reception and 246 µs from reception to reader callback. Tracing moved overall median from 860 to 956 µs. With the ordinary writer and a private float-array bulk copy, writer-to-callback fell from 473 to 172 µs. One original trial slowed across all stages (3.15 ms median); it is retained in the CSV. In a separate uninstrumented confirmation the three original medians were 866, 885 and 834 µs, versus 600, 620 and 606 µs with the candidate. Both p50 and p95 improved in every confirmation pair. The lower-payload traced p95 showed mixed results. Keep the change experimental pending validation with other generated array layouts and the ordinary local path. No application, installed gateway or standalone package was changed.

### Adopt the float32 array copy in the local RMW path

Applied the float32 array optimization to both package trees and compared their sources byte for byte. Built each separately with colcon, Release -O3, serially. The [replay](../rmw-agnocast/plugin-comparison/replay_float_copy.sh) uses the existing Lyrical gateway overlay and packaged heaphook. The generated fixture contains a fixed four-element array, a bounded sequence with maximum five and an unbounded sequence. Each writer publishes an ordinary lvalue. The reader explicitly takes into the same message on each call. It verifies sequence, adjacent sentinel and exact float bits (including NaN payloads and negative zero) as sequences shrink to zero, grow to capacity and regrow. The Lyrical bounded vector's const element accessor works for byte verification; its data() overload did not accept the const test object.

All seven process pairings passed, with each loaded writer and reader library verified in process maps: original/original, both original/experiment directions, experiment/experiment, standalone/standalone and both experiment/standalone directions. The six uninstrumented 65,536-range export trials each delivered 72 intact scans with zero overwritten exports. Across three pairs the median of trial medians moved from 943 to 681 µs. Median trial p95 moved from 1,080 to 1,020 µs; the updated p95 was higher in the third pair. See [per-trial CSV](../rmw-agnocast/plugin-comparison/adoption.csv). Minimum monitored host headroom across the successful builds and runtime tests was 8,229 MiB. This validates generated C++ float32 arrays and ordinary local transport; other element types and the wider Universe regression suite were outside this check.

### Generic C++ destination for explicit network exports

The [destination replay](../rmw-agnocast/plugin-comparison/README.md#generic-c-export-destination) switches the destination alone in a private supervisor copy. Both arms use the ordinary float-copy writer from the preceding check, the shipped source, the same framed socket and a stock network reader. The experiment worker reads directly into a reusable serialized message and invokes the generic publisher. Production routing and package sources were left as deployed.

All 32 uninstrumented trials verified 72 consecutive payloads and zero overwritten exports. At 65,536 ranges, the median of four trial medians / p95s (µs) moved from 698 / 1,023 to 612 / 857 on [Cyclone DDS](../rmw-agnocast/plugin-comparison/destination.csv), and from 675 / 904 to 597 / 842 on [Zenoh](../rmw-agnocast/plugin-comparison/destination-zenoh.csv). C++ improved both metrics in four of four Cyclone pairs and three of four Zenoh pairs. At 1,080 ranges the aggregate medians decreased; the p95s were mixed. Minimum monitored headroom was 8,791 MiB. Separate [Cyclone timing trials](../rmw-agnocast/plugin-comparison/destination-stage.csv) reduced median publish-call time from 187 to 169 µs and pickup-to-reception from 66 to 56 µs. The traced end-to-end medians were 660 and 652 µs, so the stage measurements do not explain the entire uninstrumented difference.

The Cyclone demand replay attached and removed two readers, then verified two complete 72-scan streams per worker with source arm/idle transitions and no overwrites. A clean peer close at a frame boundary during shutdown originally produced a spurious truncation report; the candidate now handles that close and rejects partial headers, invalid lengths and partial payloads. The initial Cyclone throughput run preceded this shutdown correction. The subsequent checks, traced trials and Zenoh runs used the correction. The custom-message replay verified six messages containing fixed, bounded and unbounded float arrays with each worker on each network. The first custom route exposed a missing ament build-type declaration in the fixture, which prevented runtime type-support lookup; correcting the package manifest and rebuilding made the installed prefix discoverable. Production adoption still needs the target point-cloud/recorder workload, backpressure and inferred export types. No import or physical-network performance conclusion was drawn.

### PointCloud2 recorder suspension, reconnection and source handoff

Used the [recorder replay](../rmw-agnocast/plugin-comparison/README.md#pointcloud2-recording-and-backpressure) in the Lyrical Docker environment. The unmodified native generic A2R bridge selected its fallback and exited with SIGSEGV during the first phase; the network probe received no sample. This is consistent with the previously documented process-local Buffer implementation hazard; this run did not capture a faulting stack. The separately labeled native_cpu comparator uses the Universe benchmark's existing reader-local CPU copy and then serializes through the native subscription callback into a generic Cyclone publisher. It is an adapted reference, not a successful run of the unmodified bridge.

The [phase table](../rmw-agnocast/plugin-comparison/recorder-results.csv) covers nine recorder-suspension and six forced-destination-suspension trials. Every local reader verified all 200 clouds. The first recorder captured all 60 pre-stall samples, then 37 of the following 80 in each recorder-suspension trial. The independent network reader captured all 200, and gateway socket sends remained below 1 ms. Every reopened bag held all 40 new clouds. The native_cpu publisher's transient-local history additionally supplied IDs 150–159; the volatile gateway supplied only new samples. The network observation subscriber remained present while the recorder was disconnected. Sustained storage overload and demand removal were not measured by this fault.

Healthy network median/p95 in the three recorder-suspension trials (µs): native_cpu 826/1,179, queued gateway 1,685/2,430 and inline gateway 1,365/1,878. Including the identical healthy periods from the six later forced-stall trials gives queued 1,611/1,924 and inline 1,425/1,878. In the actual socket-stall control both variants blocked for about 1.10 s. Queued replaced 53 pending exports in each run, delivered 27 of the 80 phase samples and delivered one older than 100 ms. Inline delivered 36, including six or seven older than 100 ms. The p95 of delivered network samples in the stall/recovery phase was 13.7 ms queued and 196 ms inline (median of three trial p95s). Counts matter because tail latencies describe different delivered sets. Keep the queued policy for now; direct sending improves unloaded latency but changes post-stall freshness. Minimum host MemAvailable across the 15 successful runtime trials was 8,352 MiB.

### Nonblocking export handoff with real MCAP recorders

Used the [recorder replay](../rmw-agnocast/plugin-comparison/README.md#nonblocking-source-handoff) and the preceding 512 KiB XYZI fixture. The experiment-only source attempts one nonblocking sendmsg of the header and payload. A worker finishes any partial frame, retaining the newest waiting cloud during a stall. The deterministic framing check validated would-block, every partial offset in a small frame, exact ordering and replacement. The isolated matrices ran serially with at least 7,764 MiB monitored host headroom.

Healthy network p50/p95 (µs, medians of trial statistics) moved from 1,529/1,812 queued to 837/1,296 hybrid on [Cyclone](../rmw-agnocast/plugin-comparison/hybrid-phases.csv) and from 1,356/1,714 to 785/1,137 on [Zenoh](../rmw-agnocast/plugin-comparison/zenoh-handoff-phases.csv). All 6,800 local clouds across 34 trials passed payload checks. Local healthy p95 moved from 394 to 428 µs on Cyclone and 370 to 461 µs on Zenoh. During each paired destination stall, both senders replaced 53 waiting exports, delivered 27 of the 80 stall/recovery samples to the network and delivered one older than 100 ms. Each reopened bag held all 40 new clouds. Paused recorders still missed messages. The Cyclone hybrid completed 699 of 800 sends in the callback across the four recorder-pause trials; the remaining 101 handed a partial frame to the worker. See [per-trial sender accounting](../rmw-agnocast/plugin-comparison/hybrid-accounting.csv).

In a [separate rotated comparison](../rmw-agnocast/plugin-comparison/gather-phases.csv), a queued worker using sendmsg for the same header and payload measured 1,570/2,003 µs, hybrid 866/1,430 and adapted native CPU 830/1,180. Thus combining socket writes on the worker alone did not reproduce the gain. Hybrid reached 1.04× median and 1.21× p95 against the adapted reference at this load. Its per-pair p95 ratios ranged from about 1.10× to 1.39×. The unmodified native generic bridge remains without a valid PointCloud2 baseline. Neither network result establishes physical-host, sustained-overload or arbitrary-payload performance. No production package changes were made for this handoff experiment.

### Synchronized multi-LiDAR export and local callback p95

Used the [burst fixture and replays](../rmw-agnocast/plugin-comparison/README.md#local-callback-latency-under-synchronized-lidar-bursts). Independent 10 Hz CPU writers share an absolute monotonic schedule; each topic has local and stock network readers and its own gateway route. A single stock network MCAP recorder records all topics. Summaries use the median of four trial-wise worst-lane p95s (50 timed samples per lane); coverage includes all 60. The [main matrix](../rmw-agnocast/plugin-comparison/burst-results.csv) delivered all 6,720 messages at each observation point with zero gateway overwrites.

For one 2 MiB cloud the original queued / hybrid worst local p95 was 1.794 / 1.820 ms on Cyclone DDS and 1.852 / 1.844 ms on Zenoh. For three simultaneous 512 KiB clouds it was 0.603 / 0.587 and 0.589 / 0.595 ms respectively. At three simultaneous 2 MiB clouds the local cost became reproducible: 2.039 / 2.212 ms on Cyclone (hybrid higher in three of four pairs) and 2.059 / 2.356 ms on Zenoh (four of four). Healthy network median at that largest load fell from 8.784 to 6.259 ms and from 7.718 to 5.557 ms. Median trial p95 publication skew was 20–31 µs across these four groups. The dedicated [adapted native comparison](../rmw-agnocast/plugin-comparison/burst-native.csv) gave hybrid/native network ratios of 1.00× at median (6.859/6.849 ms) and 1.74× at p95 (15.283/8.795 ms). Local p95 was 2.304/1.415 ms with different application endpoints and executors. This is the native CPU adaptation, since the unmodified generic bridge has no working PointCloud2 baseline here.

The [stage replay](../rmw-agnocast/plugin-comparison/burst-stages.csv) matched four post-warmup Cyclone callbacks over 100 ms; 99–106 ms elapsed after the network publish call returned. Zenoh had no matching late callbacks in its trace pair. These stamps cannot distinguish transport delay from reader dispatch. [Trace coverage](../rmw-agnocast/plugin-comparison/burst-trace-coverage.csv) showed two missing MCAP records on the queued Cyclone trial, both IDs 52 on distinct streams. Both independent readers received every sample; rosbag reported two cache losses.

The [256 KiB initial-write cap](../rmw-agnocast/plugin-comparison/burst-cap.csv) gave no consistent local-tail improvement in the largest burst: uncapped/capped local p95 was 2.260/2.213 ms on Cyclone and 2.134/2.236 ms on Zenoh. Three Zenoh recorder runs reported cache losses of 34, 19 and 47; all independent readers received every message. In the last case the harness exceeded its seven-second recorder shutdown allowance. Independent verification of the finalized bag confirmed 133/180 payloads. The harness now allows 60 seconds; a [separate repeat](../rmw-agnocast/plugin-comparison/burst-cap-retry.csv) closed normally with 180/180. Across all 77 trials (including that repeat) the local and network readers each received 11,940/11,940; 11,838 were verified in the bags. Minimum monitored host headroom was 7,544 MiB. Raw logs and bags are retained under build/plugin-comparison/burst-results (19 GiB). No production package was changed for these trials.

### Separate host-wide load from Cyclone receive-buffer pressure

The [laptop control replays](../rmw-agnocast/plugin-comparison/README.md#laptop-pressure-and-direct-cyclone-control) ran three synchronized 2 MiB PointCloud2 routes at 10 Hz with a stock recorder. Four alternating stock direct Cyclone / traced hybrid pairs reproduced 31 / 8 network callbacks above 100 ms after warm-up (600 observed per arm). Direct Cyclone reproduced the tail every trial. There was no cgroup CPU throttling. During the direct arm, host-wide median CPU pressure in late/ordinary 100 ms burst windows was 0.305/0.290 percent; median I/O and memory pressure were zero in both groups. Direct trial 2 recorded 176 of 180 messages while the independent readers received all 180. See [direct trials](../rmw-agnocast/plugin-comparison/direct-trials.csv) and [pressure samples aligned to bursts](../rmw-agnocast/plugin-comparison/direct-pressure.csv).

In the [receive-buffer intervention](../rmw-agnocast/plugin-comparison/receive-buffer-trials.csv), three paired trials per arm compared the default with a process-local 8 MiB Cyclone socket receive buffer; no host sysctl changed. Direct/default accumulated 11,316 UDP receive-buffer errors and 14 late callbacks; hybrid/default 10,090 and 17. Both larger-buffer arms had zero of each. Median worst-lane p95 changed from 115.0 to 4.81 ms direct and 111.6 to 8.04 ms hybrid. Socket-inode attribution also showed default reader and recorder socket drops. All 2,160 messages were delivered and present in the closed bags in this intervention. This identifies receive queue pressure as the reproducible factor on this workload; packet retransmission timing was not traced.

Four [matched adapted-native/hybrid pairs](../rmw-agnocast/plugin-comparison/burst-native-buffer.csv) with 8 MiB on both sides measured native/hybrid network p50 6.219/6.220 ms and p95 7.931/7.872 ms. Local p95 was 1.640/2.200 ms. All readers and bags received all 1,440 clouds in this comparison, with zero post-warmup network callbacks over 100 ms. The earlier native comparison used the default setting and remains a distinct experiment. Minimum monitored host MemAvailable across these 28 trials was 9,163 MiB. No production or host configuration change was made.

### Cost of an idle gateway and active export to the local LiDAR callback

Ran the [four-condition replay](../rmw-agnocast/plugin-comparison/README.md#what-active-export-costs-the-local-reader) with label `localcost1` in the Lyrical colcon environment. Eight balanced blocks held the three local 2 MiB PointCloud2 publishers, their local readers and the synchronized 10 Hz schedule fixed. Active arms also used three stock Cyclone readers, a single MCAP recorder and the 8 MiB receive buffer. All 24 idle routes reported no demand, never armed and took zero messages. All 48 active sources took 60 each with zero overwrites. The verifier checked 5,760 local deliveries, 2,880 network deliveries and 2,880 reopened MCAP records. Two queued destinations omitted their shutdown counters (lane 1 in blocks 5 and 8); their readers and bags independently verified all 60 payloads. Minimum monitored host MemAvailable was 9,237 MiB. No measured trial accumulated cgroup CPU throttling or UDP receive-buffer errors. Three queued network callbacks exceeded 100 ms after warm-up; hybrid had none.

Median of eight worst-lane local p95s (ms): gateway off 1.815, idle 1.817, queued 1.996 and hybrid 2.195. [Within-block differences](../rmw-agnocast/plugin-comparison/local-cost-pairs.csv) gave idle minus off +0.117 ms (higher in 5/8), queued minus idle +0.315 ms (6/8), hybrid minus queued +0.140 ms (6/8) and hybrid minus off +0.354 ms (7/8). Medians of paired differences need not sum. On the network, queued/hybrid median worst-lane p95 was 10.269/8.195 ms; hybrid was faster in 7/8 blocks, by a paired median of 2.033 ms. See the [lane results and coverage](../rmw-agnocast/plugin-comparison/local-cost-lanes.csv).

Retain hybrid as the preferred candidate for active network export. The idle control shows little shift in the typical trial, while active export and callback-side sending both tend to raise local p95. The measurements do not identify CPU scheduling versus memory contention within active export. They also cannot attribute the entire earlier gap to native because native used different application endpoints and an executor, and was measured in separate trials. This conclusion applies to the healthy single-laptop recording workload. Only the experiment fixture and records changed.

### Install the nonblocking export sender and generic network publisher

Built the gateway with colcon Release in a separate Lyrical overlay. The [installed replay](../rmw-agnocast/plugin-comparison/README.md#installed-gateway-export-replay) gives the exact commands, reference revision, runtime inputs and verification order. With the [sender alone](../rmw-agnocast/plugin-comparison/installed-sender.csv), network p95 improved on Cyclone in all four pairs but rose on Zenoh in three of four. The earlier hybrid fixture had also replaced the destination. The package therefore installs a generic rclcpp publisher for explicitly typed exports on either network. It receives framed bytes into a reusable serialized message. Inferred exports and imports retain their existing Python destination. Both worker processes still use the supervisor's process-local middleware selection.

The [first complete-path replay](../rmw-agnocast/plugin-comparison/installed-typed-pilot.csv) included one missing destination shutdown counter (Cyclone candidate pair 1, lane 2) and a Cyclone candidate network p95 outlier. In the preceding sender-only matrix the last sample was absent from all three observers on all three lanes of Zenoh baseline pair 3. The original burst fixture destroyed its publisher immediately after sending the last sample. For the final check the publisher stays alive through drain, as a running LiDAR would. The destination exits through its executor on frame-boundary EOF, leaving SIGINT shutdown to rclcpp. The supervisor logs abnormal child exits. These changes address the observed teardown ambiguities. The earlier CSVs retain their original coverage. Two sender-only Cyclone bags reported recorder cache losses of 13 and 2 while independent readers received all messages.

The package test forces every split in a seven-byte frame, including would-block and completion in the callback. Installed destination tests accepted clean EOF and rejected a partial header, zero length, oversize length and partial payload. The JSON activation test verified the automatic owner executable by PID and exchanged 20 messages in eight cases covering typed and inferred exports and typed imports. A custom type with bounded and unbounded sequences delivered six payloads on each backend; the live gateway children included the installed C++ publisher. Removing the custom interface's C++ typesupport library in an auxiliary test prevented the native raw source from creating its subscription. Its C-layout endpoint resolves generated C++ typesupport in endpoints.cpp. Install the full interface package. A second colcon prefix built from the byte-identical standalone gateway source passed its package test and all eight automatic-launch cases.

During a 1.1-second forced destination stop, each local reader verified all 200 messages. On each network the source replaced 53 waiting frames and the network received 147 ordered payloads. When the last network subscriber left, the source disarmed. A new recorder rearmed it and its reopened bag contained exactly the 40 new scans. In a separate shutdown test the blocked source exited normally while the destination remained stopped. The supervisor killed the frozen destination after its four-second grace period and returned within seven seconds. See the [fault and recording results](../rmw-agnocast/plugin-comparison/installed-export-faults.csv).

In the [final installed comparison](../rmw-agnocast/plugin-comparison/installed-export-burst.csv) the baseline was the installed queued sender and Python destination from 96bb2d171. Four alternating pairs per backend exported three synchronized 2 MiB clouds at 10 Hz. Median trial worst-lane network p95 (ms), baseline to candidate, was 11.456 to 10.578 on Cyclone and 11.034 to 10.301 on Zenoh. Each improved in three pairs. Local p95 was 2.039 to 2.161 and 1.886 to 2.153 respectively. All 2,880 payloads were verified at the local readers, network readers and closed MCAPs. No export overwrite, missing shutdown counter or post-warmup network callback over 100 ms occurred in these trials. Minimum monitored host MemAvailable across the final build, qualification, faults and bursts was 6,717 MiB. Adopt the complete installed path with the measured local tradeoff. This experiment used one laptop and provides no physical-network latency estimate.

## 2026-12-12 — Does less rclcpp dispatch work lower Path latency?

Start from 1ae90371c on the laptop. Test whether a cheaper path between a
successful wait and a subscription take reduces 10 Hz publish-to-callback
latency. Use the 64-pose Path fixture with standalone CIE, blocking direct
wait, ready route and drained wake fd. Keep rmw_agnocast, heaphook and the
application fixed. The control recompiles executor.cpp using the same Release
-O3 flags and links the same remaining objects as both variants.

* `candidate` remembers the last subscription per worker through a weak
  pointer and reuses its loan decision. This assumes stable loan capability
  and can retain a weak control block until thread exit. Use only as a probe.
* `lean` keeps the capability check, delays topic/service name lookup until
  logging needs it and moves the selected subscription and callback group
  into AnyExecutable. These two changes were tested together.

Use the existing rehearsal-confirm CMake object tree, release-cie Path
binary, gateway-index-lookup and float-copy-adoption experiment overlays.
Run from the colcon worktree in the same Lyrical Docker setup. The harness
checks the resolved librclcpp path and uses the distro without Cyclone DDS.
The first node creation failed because inotify_init1 returned EMFILE even
in a fresh process under the host UID. For all measurements use an unprivileged
container UID with the host group for output. Host limits were unchanged.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
e=experiments/rmw-agnocast/standalone/dispatch
d=build/dispatch
mkdir -p "$d"
sed 's/--user "$(id -u):/--user "65534:/;s@"$(dirname "$0")/run-limited.sh"@experiments/buffer/run-limited.sh@' experiments/buffer/run-lyrical.sh > "$d/runtime.sh"
export DISPATCH_RUNNER="$d/runtime.sh"
for arm in control candidate lean control-timed candidate-timed lean-timed; do
  experiments/buffer/run-lyrical.sh python3 "$e/build.py" "$arm"
done
bash "$e/run.sh" "$d/ab" candidate
bash "$e/run.sh" "$d/ab2" lean
bash "$e/run.sh" "$d/stages" timed
python3 "$e/report.py" "$d/ab" "$d/ab2" "$d/stages" > "$d/results.csv"
```

Use fresh variant and output directories. The replay scripts consolidate
the private build and Path wrappers used in the first two batches. Both
patches reproduce their measured executor.cpp byte for byte. Verify all
60 frames per launch, their nested shared addresses and publication rate.
Discard ten warmups. Pool steady frames for median and nearest-rank p95.
Alternate order in each six-pair batch. CPU includes child startup and exit.

| Batch | Control median / p95 µs | Variant median / p95 µs | Paired wins median / p95 | Median child CPU s, control / variant |
| --- | --- | --- | --- | --- |
| Loan decision | 61.95 / 93.00 | 62.93 / 98.62 | 4 / 3 | 0.2104 / 0.2091 |
| Deferred lookup and moves | 60.73 / 98.64 | 61.57 / 87.12 | 2 / 3 | 0.2149 / 0.2143 |

Three additional rounds rotated each instrumented arm through each launch
position. Record timestamps in thread-local storage and print them after
callback dispatch. Measure from the return of wait_set_.wait() into the
executor through entry to and return from rcl_take_loaned_message. Compute
the combined interval per frame. The clock probes perturb execution, so
use these runs only to locate costs.

| Median µs | Before take | Inside take | Wait return through take completion |
| --- | ---: | ---: | ---: |
| Control | 7.54 | 3.02 | 10.62 |
| Loan decision | 6.23 | 3.91 | 10.03 |
| Deferred lookup and moves | 7.77 | 3.19 | 11.04 |

All [33 launches](../rmw-agnocast/standalone/dispatch/results.csv) verified
60 frames each. Minimum host MemAvailable during these launches was 15116 MiB.
The loan probe reduced preparation time, but some of that difference disappeared
inside take. The measurements cannot distinguish colder code or data from
scheduler variation. Neither candidate improved pooled end-to-end median,
and each won only half of the paired p95 comparisons. Keep both out of
the active libraries. Defer Cyclone DDS and Zenoh A/B until a repeatable
end-to-end win. A follow-up should measure the common RCL validation work
in capability lookup and take together, preserving shutdown and loan checks.

## 2026-12-12 — RCL validation during subscription dispatch

The previous loan decision probe shifted some time into take. Test whether
repeated validation contributes enough latency to justify changing RCL.
Lyrical rcl 10.4.5 checks the subscription, its implementation and the RMW
handle for null. The capability and topic queries and both typed take paths
each call the public validator. The [diagnostic patch](../rmw-agnocast/standalone/dispatch/validation.patch)
inlines these checks and calls the original validator on failure for its
diagnostics. The capability lookup still checks the disable option and the
current RMW flag every time. No capability or handle is cached.

Use the preceding dispatch setup, including the container UID workaround
and the existing control and control-timed executor builds. Set `archive`
to the ros2-gbp/rcl-release archive for release/lyrical/rcl/10.4.5-1.
The local copy came from the Bazel download cache. Build both libraries in
the same CMake tree in Lyrical. Only subscription.c changes. Confirm with
objdump that the valid path bypasses the validator call in the variant.
Use a fresh output directory for each run.

```bash
set -e
d=build/dispatch/rcl
e=experiments/rmw-agnocast/standalone/dispatch
hash=5051051cf7a6510b16d8e242a09d211ea037dcf8a2a5dd6a1a2b610b38a8a196
archive=$HOME/.cache/bazel/_bazel_$USER/cache/repos/v1/content_addressable/sha256/$hash/file
echo "$hash  $archive" | sha256sum -c -
mkdir -p "$d/src" "$d/baseline" "$d/inline"
tar -xzf "$archive" --strip-components=1 -C "$d/src"
experiments/buffer/run-lyrical.sh cmake -S "$d/src" -B "$d/obj" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_C_FLAGS_RELEASE="-O3 -DNDEBUG"
experiments/buffer/run-lyrical.sh cmake --build "$d/obj" -j1 --target rcl
cp "$d/obj/librcl.so" "$d/baseline/"
patch "$d/src/src/rcl/subscription.c" "$e/validation.patch"
experiments/buffer/run-lyrical.sh cmake --build "$d/obj" -j1 --target rcl
cp "$d/obj/librcl.so" "$d/inline/"
bash "$e/run.sh" "$d/timed" inline-timed
bash "$e/run.sh" "$d/path" inline
experiments/buffer/run-lyrical.sh bash "$e/check-validation.sh" > "$d/hot.log"
REVERSE_ORDER=1 bash "$e/run.sh" "$d/confirm" inline
python3 "$e/report.py" --rcl "$d/path" "$d/timed" "$d/confirm" > "$d/results.csv"
```

Use four alternating pairs for timing inside the executor and six separate
pairs without instrumentation for end-to-end latency. Each launch checks
the loader paths for both libraries. Compare arms within a batch because
the laptop can change operating conditions between batches. The instrumented
runs use the same 10 Hz Path workload and ten warmups as the previous entry.

The standalone check uses synthetic handles to exercise each null level,
diagnostics, disabled loans, a changed capability flag, topic identity and
invalid take arguments. Link explicitly against the Lyrical rcutils directory.
Both libraries passed. This does not cover the full RCL test suite or ordinary
copying takes with real data.

For the [hot metadata loop](../rmw-agnocast/standalone/dispatch/metadata.csv),
run four processes per library. Each measures thread CPU time over five
blocks of two million capability and topic query pairs after one warmup
block. Median cost per pair fell from 6.613 to 3.859 **ns**. This isolates
repeated queries on the same handle. It excludes wakeup, take and callback
costs and cannot predict latency after idle.

In the timed Path runs the median from wait return to take entry changed
from 2.069 to 1.994 µs. Through take completion the medians were 3.066
and 3.051 µs, with p95 of 11.652 and 15.599 µs. The last pair ran much
slower on both arms. Retain those frames. The initial end-to-end batch
favored inline on the first four medians, so repeat with the start order
reversed before deciding whether to extend the test to other middleware.

| Batch | Baseline median / p95 µs | Inline median / p95 µs | Inline wins median / p95 | Median child CPU s, baseline / inline |
| --- | --- | --- | --- | --- |
| Baseline first | 57.868 / 82.945 | 55.820 / 81.282 | 4 / 3 | 0.2102 / 0.2123 |
| Inline first | 53.581 / 71.864 | 55.809 / 77.855 | 1 / 2 | 0.2092 / 0.2076 |

All [32 launches](../rmw-agnocast/standalone/dispatch/validation.csv) passed
the 60-frame checks. Minimum host MemAvailable was 14942 MiB. The control
moved by more than the apparent gain. Inline won five of twelve pairs on
each metric. Keep this patch as a diagnostic only. Defer comparisons on
Cyclone DDS and Zenoh. These checks offer little evidence that validation
explains the gap to native. This A/B did not remeasure native Agnocast.

## 2026-12-12 — Path wakeups, placement and idle sensitivity

After the validation experiment, test whether a reader that stays on one
CPU saves time on the 64-pose Path. Use the same Lyrical container, loan
checks and 10 Hz blocking wait. Keep the writer pinned throughout. Pin the
whole reader process before executor creation, including helper threads.
The free reader inherits its full CPU set. No host policy or cpuidle setting
changes. On this laptop amd-pstate-epp used the powersave governor.

Start from the dispatch setup above, including control, control-timed and
the private Docker runner. Inspect topology before choosing CPUs. Here 4
and 20 are SMT siblings, 5 is another core in their L3, 21 is the sibling
of 5 and 23 belongs to a third physical core. For the timer experiment
verify that state3 is named C3. Run serially from the checkout root.

```bash
set -e
lscpu -e=CPU,CORE,CACHE,NODE
export WRITER_CPU=4 SIBLING_CPU=20 SEPARATE_CPU=5 NEARBY_CPU=21 REMOTE_CPU=23
export DISPATCH_RUNNER=build/dispatch/runtime.sh
d=build/dispatch/placement
e=experiments/rmw-agnocast/standalone/dispatch
mkdir -p "$d"
experiments/buffer/run-lyrical.sh gcc -O3 -shared -fPIC -Wall -Wextra "$e/wakeup.c" -o "$d/wakeup.so" -ldl
bash "$e/run.sh" "$d/trace" placement
bash "$e/run.sh" "$d/verify" verify
bash "$e/run.sh" "$d/idle" idle
REVERSE_ORDER=1 TRACE_IDLE=1 bash "$e/run.sh" "$d/idle_trace" idle
python3 "$e/placement.py" "$d/trace" "$d/verify" "$d/idle" "$d/idle_trace" > "$d/placement.csv"
```

The reader hook records CPU IDs before and after ppoll. Match a single
return between the publish stamp and wait-set return per frame. The next
ppoll flushes the record, leaving 49 timed frames per launch after ten
warmups. Use all 50 steady frames for total latency. The first interval
includes publishing and signaling. The second includes middleware route
acquisition, executor selection and take. Neither isolates OS scheduling.
The trace shell reported a stray command after its loop when the script
changed during execution. Verified all 16 complete records independently,
including per-launch memory output, library paths, delivery counts, clocks
and CPU matches. The replay script passes bash syntax checking.

| Traced reader | Publish to poll return median µs | Poll return to callback median µs | Total median / p95 µs |
| --- | ---: | ---: | ---: |
| Free | 28.57 | 33.96 | 59.62 / 81.78 |
| Same logical CPU | 28.97 | 41.37 | 71.20 / 117.73 |
| Separate core | 24.26 | 41.24 | 64.66 / 100.77 |
| SMT sibling | 22.67 | 39.08 | 61.78 / 74.90 |

CPU changed across 9 of 196 free-reader waits. Their median total was
71.73 µs versus 59.11 µs for the other 187. These few observational samples
cannot establish causality. All pinned cases had zero changes. The sibling
had the lowest traced p95, so compare it to free placement on both stacks
without hooks. Rotate each of four arms through all launch positions.
Native uses bundled CIE with Cyclone available for ROS infrastructure.
Standalone uses standalone CIE in the stripped environment.

| Uninstrumented placement | Native median / p95 µs | Standalone median / p95 µs | Standalone / native median and p95 |
| --- | ---: | ---: | ---: |
| Free reader | 42.028 / 55.874 | 58.274 / 98.354 | 1.39× / 1.76× |
| SMT sibling | 38.557 / 58.459 | 61.050 / 98.223 | 1.58× / 1.68× |

Sibling placement won two of four standalone medians. The earlier return
from poll did not produce a repeatable end-to-end gain. This small Path
benchmark does not characterize the Universe pipelines.

For a separate idle sensitivity check, keep the writer on 4 and reader on
5. Move one timer that sleeps 500 µs per iteration between CPU 23 (remote)
and CPU 21 (reader sibling). Alternate order over four pairs. This changes
the sibling's idle opportunities and contention while keeping the same
timer code. Sample Linux state3 time on 5 and 21 over each full launch,
including startup. Per-logical-CPU idle accounting cannot identify the
physical core's state at message arrival. No hardware cache counters were
collected. The timer is a diagnostic intervention only.

| Timer placement | Uninstrumented median / p95 µs | Reversed order with tracing median / p95 µs | Traced publish to poll return median µs | Traced poll return to callback median µs |
| --- | ---: | ---: | ---: | ---: |
| Remote | 66.564 / 99.797 | 67.320 / 107.982 | 25.272 | 43.511 |
| Reader sibling | 59.847 / 105.647 | 62.797 / 97.803 | 21.260 | 41.267 |

The nearby timer won all eight paired medians across both batches, with
inconsistent tails. The [idle counters](../rmw-agnocast/standalone/dispatch/idle.csv)
show median sibling C3 time dropping from 79–85% to approximately zero,
while the reader itself stayed near 78–80%. Timer CPU cost was roughly
one percent of a logical CPU, excluding energy impact. The contrast is
consistent with an idle-sensitive wakeup cost. Frequency, cache state and
SMT resource sharing were uncontrolled. These are separate medians and
cannot be added to derive per-frame latency. The timer test covers only
standalone and cannot attribute its gap to native. Retain blocking waits
and default placement. Compare both stacks under the same timer intervention
before attributing any relative overhead to idle behavior.

All [48 launches](../rmw-agnocast/standalone/dispatch/placement.csv) verified
60 frames and shared addresses. Lowest host MemAvailable was 15794 MiB.

## 2026-12-12 — Does the sibling timer narrow the gap to native?

Compare native Agnocast with bundled CIE and rmw_agnocast with standalone
CIE in one uninstrumented 10 Hz Path batch. Use the preceding placement
setup and CPU topology. The writer and reader remain on cores 4 and 5.
Only the stack and the timer CPU change. Both placements include a timer.
This tests sensitivity to timer location, without a no-timer control.

In each of eight rounds run each combination once. The first four rounds
balance launch position and predecessor. Repeat those rounds in reverse
round order. Use the same Release probe, heap hook and control rclcpp
library. The native launch has Cyclone available for ROS infrastructure
and uses the AgnocastOnly subscription. The standalone launch runs with
Cyclone removed. No gateway, wakeup hook or executor timestamps are active.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
export WRITER_CPU=4 SEPARATE_CPU=5 NEARBY_CPU=21 REMOTE_CPU=23
d=build/dispatch/placement
e=experiments/rmw-agnocast/standalone/dispatch
bash "$e/run.sh" "$d/matched" matched
python3 "$e/placement.py" "$d/matched" > "$d/matched.csv"
```

Check all 60 frames and three shared addresses per launch. Pool frames
10–59 for median and nearest-rank p95, keeping all outliers. Within each
round subtract sibling latency from remote latency for each stack, then
subtract native savings from standalone savings. A positive result means
the absolute latency gap narrowed. Compute this separately for median and
p95. Treat rounds as repeated observations on one laptop.

| Timer CPU | Native median / p95 µs | Standalone median / p95 µs | Standalone / native median and p95 | Median child CPU s, native / standalone |
| --- | ---: | ---: | ---: | ---: |
| 23, other core | 44.068 / 66.895 | 65.728 / 100.257 | 1.49× / 1.50× | 0.1515 / 0.2031 |
| 21, reader sibling | 35.456 / 58.560 | 62.888 / 105.246 | 1.77× / 1.80× | 0.1521 / 0.2069 |

The nearby timer lowered the native median in 8/8 rounds and the standalone
median in 4/8. Median paired savings were 7.11 and 2.42 µs respectively.
The median gap narrowed in 3/8 rounds, with a typical widening of 4.88 µs.
The p95 gap narrowed in 1/8 rounds. The pooled estimates and paired
differences summarize different quantities. The earlier standalone benefit
was less consistent in this matched batch.

All [32 launches](../rmw-agnocast/standalone/dispatch/matched.csv) passed.
Minimum host MemAvailable was 15867 MiB. Median sibling C3 time fell from
about 85% to effectively zero on both stacks according to the
[timer logs](../rmw-agnocast/standalone/dispatch/matched-idle.csv).
Child CPU excludes the timer, which used about 0.08–0.09 CPU seconds per
launch. The analyzer rejected a deliberately wrong timer CPU and reproduced
the preceding placement CSV byte for byte.

Keep the timer out of deployment. The measured response does not support
idle suppression as a way to close the relative gap. The intervention also
changes frequency and sibling contention. It cannot identify which
mechanism dominates. Next compare route acquisition and work after wakeup
on both stacks under matched placement before changing executor code.

## 2026-12-12 — From publish ioctl to the Path callback

The [idle report](../rmw-agnocast/standalone/dispatch/IDLE.md) covers CPU
placement separately. For this comparison pin writer and reader processes
to CPUs 4 and 5. Use no auxiliary timer. Compare bundled native CIE with
standalone CIE on the same 10 Hz Path. Keep direct blocking wait, ready
routes and drained eventfd. Use the preceding Lyrical Docker runner,
private control and control-timed rclcpp builds and the float-copy-adoption
RMW. The agnocastlib object tree in tutorial-clean-03baee9 matches the
installed gateway-index-lookup library build ID d35c10c499b82705a75949ba6f40c6bcee57125e.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
export WRITER_CPU=4 SEPARATE_CPU=5
d=build/dispatch/stacks
e=experiments/rmw-agnocast/standalone/dispatch
experiments/buffer/run-lyrical.sh python3 "$e/build-stacks.py"
bash "$e/run.sh" "$d/pairs" stacks
bash "$e/run.sh" "$d/reference" reference
experiments/buffer/run-lyrical.sh python3 "$e/build-stacks.py" --detail
bash "$e/run.sh" "$d/breakdown" detail
python3 "$e/stacks.py" "$d/pairs" "$d/reference" "$d/breakdown" > "$d/stacks.csv"
```

Recompile private Release objects and relink in the guarded container.
Record monotonic timestamps on either side of the publish ioctl, at
epoll_wait or ppoll return, in receive_and_execute_message, at standalone
queue insertion and in executor dispatch. Use the writer address and
Agnocast entry ID to associate the loan with its publication. Verify
matching clock and latency records, monotonic order, and exact coverage of
each frame by contiguous intervals. Six alternating pairs per batch,
50 steady frames per launch after ten warmups. Retain all outliers.

| Median / p95 µs | Native | Standalone |
| --- | ---: | ---: |
| No probes | 44.42 / 59.69 | 66.97 / 100.87 |
| Probes enabled | 42.30 / 62.40 | 73.13 / 112.30 |
| Publish stamp to blocking wait return | 18.82 / 31.95 | 28.38 / 41.37 |
| Wait return to common receive function | 10.21 / 17.67 | 5.89 / 7.89 |
| Receive ioctl | 7.27 / 10.33 | 8.13 / 11.38 |
| Loan creation to invocation marker | 0.71 / 1.26 | 1.10 / 1.75 |
| Wait return to invocation marker | 20.53 / 33.31 | 19.02 / 28.60 |
| Invocation marker to application callback | 0.53 / 0.86 | 26.16 / 40.48 |

The invocation marker follows native loan creation just before the
registered callback. Native enters the application. Standalone enters the
queue admission callback. The publisher ioctl signals eventfds in the
kernel, so exact signal time is unavailable. The median lower and upper
bounds on signal-to-wait-return are 8.02–17.29 µs native and 12.53–23.66 µs
standalone. These overlap. A difference before wakeup cannot be assigned
to the scheduler alone.

The uninstrumented standalone median and p95 were 1.51× and 1.69× native.
Five of 300 standalone samples exceeded 200 µs, including one at 2.35 ms.
One native sample exceeded 200 µs. The traced and reference batches ran
separately. Probe effects and host variation can change the gap. Use
traces to rank candidates, without adding medians or promising a speedup.

Standalone post-loan medians were 2.37 µs to queue the sample, 9.80 µs
from there until the executor's wait returned, 7.84 µs to enter take,
3.01 µs in take, 0.30 µs to prepare shared ownership and 2.80 µs until
callback entry. The last ownership interval includes the take tracepoint.
The final callback return and last-owner release occur outside this metric.

Four further standalone runs measured 9.88 µs from queue insertion to
executor wait return. In [the interval data](../rmw-agnocast/standalone/dispatch/stacks.csv),
signal_signalled covers the loop over context eventfds (2.24 µs),
admitted_routes covers unwinding the admission callback and acquisition
(1.26 µs), routes_active covers relocking and readiness (1.70 µs),
active_filtered includes filtering the ready set (0.34 µs), and
filtered_wait spans RMW cleanup through RCL and the C++ wait return
(3.63 µs). These traces do not isolate any one cleanup operation.

All 28 launches verified 60 frames. Minimum host MemAvailable during
launches was 15902 MiB. Investigate self-notification first: determine
whether the current waiter needs its own eventfd write when it just
admitted this sample. Preserve all other waiters, callbacks, deadlines,
concurrent takes and lost-wakeup protection. No change to transport,
executor policy or production libraries was adopted.

## 2026-12-12 — Suppress the acquiring waiter's own eventfd write

An older [combined candidate](../rmw-agnocast/standalone/workload-results/tuning-773a1ae66/patches/skip-self.patch)
also changed wait storage. Isolate self-notification on the current direct
reader. In the [private patch](../rmw-agnocast/standalone/dispatch/self.patch),
scope a reader and fd to the thread synchronously acquiring a route. Restore
the previous pair at scope exit. Skip the matching descriptor for ordinary
admission only. The current thread checks readiness under the context lock
before sleeping again. Other waiters, independent takes, rejected messages,
deadline paths, guards and shutdown retain their existing notification paths.

Use the preceding dispatch setup, including the control and control-timed
executors, the Agnocast detail hooks and poll-probe colcon objects.
Run from the checkout with the Lyrical Docker environment. Use the wrapper
from the dispatch experiment for the runtime UID and the normal guarded
wrapper for compilation. All builds are sequential Release -O3.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
export WRITER_CPU=4 SEPARATE_CPU=5
d=build/dispatch/self
e=experiments/rmw-agnocast/standalone/dispatch
experiments/buffer/run-lyrical.sh python3 "$e/build-self.py"
experiments/buffer/run-lyrical.sh python3 "$e/build-waiters.py"
for arm in base skip; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-self.sh" "$arm"
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-self.sh" "$arm" "$d/waiters"
done
bash "$e/run.sh" "$d/ab" self
python3 "$e/report.py" --self "$d/ab" > "$d/self.csv"
experiments/buffer/run-lyrical.sh python3 "$e/build-stacks.py" --detail --self
bash "$e/run.sh" "$d/self-timed" self-timed
python3 "$e/stacks.py" "$d/self-timed" > "$d/self-timed.csv"
```

Both variants passed poll_check with ready-route selection off and on,
each with transient, retained and drained descriptors. This includes
simultaneous guard and data, independent take, two-route bursts, RPC,
deadlines and shutdown. The new two-waiter probe uses distinct subscriptions
and wait sets in one context. It counts successful eventfd writes from
the polling threads. Each of 12 runs verified 64 deliveries with no
duplicates and both waiters returned on shutdown. The patch removed all
384 self-writes observed in the control. Retained sets received 64 peer
writes per run on both arms. With transient descriptors the first waiter
can detach before the second signals, giving 33 control and 32 candidate
peer writes per run. These cases do not exhaust concurrent interleavings.

[Eight alternating pairs](../rmw-agnocast/standalone/dispatch/self.csv)
used the pinned Path fixture without a timer or timing probes. Check the
private RMW mapping in the reader. After ten warmups per launch, the pooled
median / p95 in µs was 65.552 / 102.321 control and 65.016 / 108.002
candidate. The candidate won four paired medians and one p95. Median
paired savings were −0.033 and −13.265 µs respectively. Median whole-launch
child CPU was 0.2010 and 0.1989 s respectively.

In [four additional traced pairs](../rmw-agnocast/standalone/dispatch/self-timed.csv),
the eventfd loop fell from 2.170 to 0.050 µs at the median. This interval
excludes the thread-local lookup. Queue insertion through executor wait
return fell from 10.906 to 8.802 µs and improved in all four pairs. Loan
invocation to callback fell from 27.983 to 26.174 µs. Traced end-to-end
median / p95 moved from 75.206 / 131.606 to 71.073 / 108.593 µs. The
untraced p95 moved in the opposite direction. All 24 Path launches
verified all 60 frames. Minimum host MemAvailable was 15321 MiB.

Keep the diagnostic patch isolated. The local saving is measurable but
the uninstrumented comparison does not support adoption. Next split the
roughly 4 µs after RMW filtering into RMW cleanup, rcl_wait completion,
and rclcpp wait handling. Measure the combined interval as well as each
part to catch costs shifted across boundaries.

## 2026-12-12 — Where does the executor spend time after readiness filtering?

Reuse the preceding pinned 64-pose Path fixture, private control and
control-timed executors, stack detail libraries and Lyrical runtime runner.
The functional checks also need the rehearsal-confirm rclcpp test build
and its test-dependencies prefix. Use fresh variant and output directories.
Run serially from the experiment checkout.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
export WRITER_CPU=4 SEPARATE_CPU=5
e=experiments/rmw-agnocast/standalone/dispatch
d=build/dispatch/return
experiments/buffer/run-lyrical.sh bash "$e/build-return.sh"
bash "$e/run.sh" "$d/initial" initial
for arm in direct direct-timed release-timed release-direct-timed; do
  experiments/buffer/run-lyrical.sh python3 "$e/build.py" "$arm"
done
for batch in direct-timed direct release-timed; do
  bash "$e/run.sh" "$d/$batch" "$batch"
done
experiments/buffer/run-lyrical.sh python3 "$e/check-direct.py"
python3 "$e/report.py" --direct "$d/direct" > "$d/direct.csv"
python3 "$e/stacks.py" "$d/initial" "$d/direct-timed" "$d/release-timed" > "$d/return.csv"
```

In the [four initial traces](../rmw-agnocast/standalone/dispatch/return.csv)
the median from filtering to executor wait return was 4.904 µs. Filtering
to public rmw_wait return took 0.341 µs, then 0.601 µs to rcl_wait return
and 3.868 µs to storing the C++ wait result. The CSV interval rcl_wait
starts **after** rcl_wait returns. The wrappers include dispatch and probe
overhead. Separate medians need not sum to the median of the whole.

The private direct.patch passes lambdas directly to sequential sync_wait
and drops its unused retry predicate. The original ready, empty, timeout
and error paths all leave the loop. Rebuilding still consumes timeout
budget. In four alternating pairs the C++ interval fell from 3.537 to
3.221 µs, but filtering to take entry rose from 12.934 to 14.462 µs.

Four more pairs bracketed storage_release_ownerships without changing
lifetimes. Control / direct medians in µs were 0.942 / 0.692 to enter
result creation, 0.751 / 0.290 until scope cleanup, 1.879 / 2.134 for
release itself and 0.461 / 0.541 until executor wait return. The combined
C++ interval was 4.022 / 3.652 µs. DynamicStorage resets temporary shared
references across six entity collections. These measurements do not
isolate individual resets or establish how the cost scales with graph size.

[Eight uninstrumented pairs](../rmw-agnocast/standalone/dispatch/direct.csv)
gave pooled median / p95 of 68.633 / 110.557 µs control and 71.990 /
107.911 µs direct. Direct won one median and five p95s. One control
launch had a 1833.527 µs p95 and remains included. Median launch child CPU
was 0.2128 / 0.2146 s. All 36 launches verified 60 frames at 10 Hz,
discarding ten warmups each. Minimum available host memory was 15367 MiB.
With Cyclone DDS the private Release build passed test_wait_set (7),
test_static_storage (7) and test_dynamic_storage (9). The original
dispatch and stack reports regenerated byte-for-byte.

Keep the change experimental. There is no consistent end-to-end gain to
replicate on Cyclone DDS or Zenoh. Next vary idle entity count while
holding the active subscription fixed. Check the scaling of both release
and total dispatch before considering a change to reference handling.
Extending ownership across callbacks could delay entity destruction.

## 2026-12-12 — Does a larger wait set increase dispatch latency?

Use the previous wait-return setup, including the release-timed and
control libraries, return hooks and Release CIE probe build. Recompile
only the private Path fixture with the same flags and link inputs. Leave
the active Path writer, subscription, QoS and 10 Hz cadence unchanged.
Use fresh build/dispatch/scaling and build/dispatch/groups directories.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
export WRITER_CPU=4 SEPARATE_CPU=5
e=experiments/rmw-agnocast/standalone/dispatch
d=build/dispatch/scaling
experiments/buffer/run-lyrical.sh python3 "$e/build-scale.py" scaling
bash "$e/run.sh" "$d/scale-timed" scale-timed
bash "$e/run.sh" "$d/scale" scale
experiments/buffer/run-lyrical.sh python3 "$e/build-scale.py" groups
bash "$e/run.sh" "$d/groups" groups
bash "$e/run.sh" "$d/groups-timed" groups-timed
python3 "$e/stacks.py" "$d/scale-timed" "$d/scale" "$d/groups" "$d/groups-timed" > "$d/scaling.csv"
```

The first sweep adds silent subscriptions on distinct topics to the
default mutually exclusive group. Each size runs once in each position
over four rounds. Only /path_latency uses AGNOCAST_RMW_POLL_TOPIC.
Each extra subscription runs a background reader in endpoints.cpp,
so this changes process size as well as wait-set size. Idle subscriptions
may also add event handlers. A subscription is not a single wait-set entry.

The second sweep keeps 65 silent subscriptions and two mutually exclusive
groups in both arms. One silent subscription always belongs to the second
group. Move the remaining 64 from the active group (shared) to the second
group (split), alternating order over four pairs. Check group membership
before spin. Standalone CIE gives each group its own single-threaded
executor. Both inherit the same reader CPU affinity. This test isolates
group placement with a fixed reader count. It cannot separate C++ cleanup
from the cost of scanning a smaller RMW wait set.

[Wait-set measurements](../rmw-agnocast/standalone/dispatch/scaling.csv)
in µs. Middle columns are traced medians. The last column uses separate
uninstrumented launches.

| Idle readers | Reacquire lock and check readiness | Release references | Queue to wait return | Publish to callback median / p95 |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 2.389 | 2.124 | 13.310 | 70.206 / 115.867 |
| 8 | 2.881 | 2.585 | 13.936 | 71.254 / 132.829 |
| 32 | 4.994 | 4.072 | 19.331 | 67.947 / 116.168 |
| 64 | 6.787 | 5.821 | 23.068 | 78.322 / 134.701 |

The untraced median with 64 idle readers exceeded the baseline in all four rounds
by 0.220–16.606 µs. Smaller sizes showed no monotonic end-to-end trend.
The traced total medians were nearly equal at the extremes (83.701 and
83.776 µs). Earlier intervals also moved. For instance, publish to wake
fell from 27.186 to 22.852 µs. Do not subtract independently pooled
medians to attribute the entire change to any single function.

With the same two workers and reader count, moving the 64 idle readers
out of the active group reduced untraced median / p95 from 78.296 /
138.859 to 64.601 / 120.946 µs. The median improved in all four pairs
and p95 in two. The split arm retained a 3488.112 µs sample (round 3,
frame 15) and had a higher pooled mean, 93.993 versus 86.836 µs.
Median whole-launch child CPU was 0.3523 s shared and 0.3579 s split.

The first two traced shared launches timed out waiting for the reader
to release the final loan. A diagnostic run reported reader SIGABRT.
The fixture calls shutdown inside callback 60, before printing the final
dispatch line. Raising the diagnostic buffer to 262144 entries showed
event 8192 at an rcl_wait return. Of 30306 reader marks, 29172 followed
the final callback entry. The original 8192-entry hook aborted on
overflow. Rebuild the return hooks with capacity 131072, keep overflow
fatal and repeat the entire traced group comparison. The other batches
used the original capacity. Timing analysis joins only marks between
publication and callback entry. Count successful rcl_wait returns after
the last callback separately with

```bash
for f in "$d"/groups-timed/*.reader; do
  awk -F, 'NR==FNR {t=$2; next} $2>t && $1=="rcl" {n++} END {print FILENAME,n+0}' "${f%.reader}.clocks" "$f"
done
```

The repeated traces showed 4846–5408 post-callback returns with the
shared layout and 414–555 with split. The hook has no thread ID.
Check the shutdown loop and worker identity separately before attributing
these calls to a particular worker. In context.cpp, active() immediately
returns true when stopped. This could permit repeated returns while the
executor still sees a valid context.

Shared / split traced medians in µs were 6.903 / 2.519 for lock reacquisition
and readiness, 5.666 / 2.194 for reference release, and 23.288 / 13.501
from queue to wait return. The last interval improved in all four pairs.
Traced total medians were 83.977 / 80.962 µs. All 48 final launches
verified 60 frames and loan addresses, discarding ten warmups per launch.
Minimum available host memory was 15264 MiB. Earlier stacks, self-timed
and return reports reproduced byte-for-byte.

This supports keeping unrelated idle entities out of the active wait set
where the callback concurrency contract permits it. It does not explain
the entire single-reader gap to native. Measure how many event waitables
and associated entity references each subscription adds before changing
ownership. Preserve destruction timing and existing callback exclusion.

## 2026-12-12 — Which owners grow with the active wait set?

Reuse the previous Release scaling fixture, return hooks, runtime runner,
standalone CIE and pinned 10 Hz Path stream. In a private executor build,
inspect the first nonempty subscription set per worker after acquiring
ownership. Count distinct control blocks with owner_less and weak pointers
that the probe discards before blocking. Time the three reset
regions separately. Use four alternating pairs per batch and fresh outputs.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
export WRITER_CPU=4 SEPARATE_CPU=5
e=experiments/rmw-agnocast/standalone/dispatch
d=build/dispatch/ownership
mkdir -p "$d"
experiments/buffer/run-lyrical.sh python3 "$e/build.py" ownership-timed
bash "$e/run.sh" "$d/ownership-timed" ownership-timed
experiments/buffer/run-lyrical.sh python3 "$e/build-scale.py" events
bash "$e/run.sh" "$d/events-timed" events-timed
bash "$e/run.sh" "$d/events" events
experiments/buffer/run-lyrical.sh python3 "$e/build.py" prefetch-timed
bash "$e/run.sh" "$d/prefetch-timed" prefetch-timed
experiments/buffer/run-lyrical.sh python3 "$e/build.py" prefetch
bash "$e/run.sh" "$d/prefetch" prefetch
experiments/buffer/run-lyrical.sh python3 "$e/check-direct.py" prefetch
python3 "$e/stacks.py" "$d"/{ownership-timed,events-timed,events,prefetch-timed,prefetch} > "$d/ownership.csv"
```

The executor registers subscription and waitable entries separately
(executor.cpp, kDefaultSubscriptionMask and add_waitable). This matters
because DynamicStorage also has an optional associated_entity field.
None of those fields held a live reference here. Every observed live
owner had a different control block.

| Silent readers | Event handlers on silent readers | All waitables | All event handlers | Distinct live owners |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 5 | 4 | 13 |
| 64 | 128 | 133 | 132 | 205 |
| 64 | 0 | 5 | 4 | 77 |

With defaults, adding 64 silent readers raised the median subscription
reset interval from 0.652 to 1.923 µs and the waitable interval from
0.622 to 3.437 µs. These intervals include marker overhead. The latter
also includes returning from storage_release_ownerships.

For a controlled comparison, keep all 65 subscriptions, the same workers
and the same callback group. Change only use_default_callbacks on the 64
silent readers. SubscriptionBase::bind_event_callbacks registers the
incompatible QoS and incompatible type handlers for these readers. The
quiet arm loses both diagnostics on each idle topic. Keep the active
subscription's defaults in both arms.

In the traced pairs, median waitable cleanup fell from 3.206 to 0.621 µs
and total release from 6.417 to 3.312 µs. Lock reacquisition and readiness
checking fell from 7.885 to 2.731 µs. The combined queue-to-wait interval
fell from 25.182 to 15.679 µs and improved in all four pairs. This
interval includes work in rmw_agnocast. Its active() scans event handles
before subscriptions. These timings cannot isolate the event loop alone.

In the [uninstrumented pairs](../rmw-agnocast/standalone/dispatch/ownership.csv),
the median fell from 79.965 to 69.085 µs and improved in all four pairs.
P95 rose from 126.306 to 134.321 µs and worsened in three pairs. Leave
the default diagnostics enabled. This experiment measures the cost of
the feature in this graph and does not justify removing it.

For a separate optimization attempt, keep all 128 idle handlers and
prefetch each waitable object before resetting subscriptions. The goal
is to overlap cache fills with the existing reset sequence. The hint
uses get() and preserves ownership and release order. It cannot assume
that a control block shares a cache line with its object. Include the
prefetch loop itself in the release interval (release_subs_done includes
it in the hint arm).

Both private executor objects contained prefetcht0. The traced median
waitable interval fell from 2.840 to 2.365 µs but the preceding subscription
interval rose from 1.708 to 2.009 µs. Whole release moved from 5.410 to
5.250 µs, winning two pairs. Queue to wait return moved from 20.543 to
20.804 µs. Untraced median / p95 moved from 74.915 / 117.810 to 78.437 /
120.625 µs. The hint won three paired medians by less than 3 µs each
and lost the fourth by 19.391 µs. The control's second p95 was 659.222 µs.
Keep all launches. The data do not establish a repeatable benefit.

All 40 launches verified 60 frames and loan addresses. Discard ten
warmups per launch. Minimum available host memory during the launches
was 14911 MiB. The stacks, self-timed, return and scaling reports
regenerated byte-for-byte.
The private prefetch build passed test_wait_set (7), test_static_storage
(7) and test_dynamic_storage (9) with Cyclone DDS. No performance
comparison on other RMWs is warranted yet.

Next, isolate the event scan inside rmw_wait with the default handlers
enabled. Test a fast path for contexts with no pending events against
simultaneous data and events, multiple wait sets, event destruction,
deadline and message-loss notifications before considering adoption.

## 2026-12-12 — Skip the idle event scan without dropping diagnostics

The previous experiment disabled 128 default handlers to estimate their
cost. Keep all handlers here. Use the pinned 10 Hz Path fixture, control
and release-timed executors, events probe, stack return libraries and
memory-limited Lyrical runner from the preceding two experiments. The
checks use the rehearsal-confirm contract probes and standalone poll
probe. Use fresh private output directories and run serially.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
export WRITER_CPU=4 SEPARATE_CPU=5
d=build/dispatch/pending
e=experiments/rmw-agnocast/standalone/dispatch
mkdir -p "$d/results"
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py"
experiments/buffer/run-lyrical.sh python3 "$e/build-pending-check.py"
for arm in pending baseline; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" "$arm"
  experiments/buffer/run-lyrical.sh python3 "$e/build-stacks.py" --detail --pending "$arm"
done
for batch in pending-timed pending pending-small pending-reverse pending-small-reverse; do
  bash "$e/run.sh" "$d/results/$batch" "$batch"
done
python3 "$e/stacks.py" "$d/results"/{pending-timed,pending,pending-small,pending-reverse,pending-small-reverse} > "$d/pending.csv"
```

Recompile every RMW object in both arms because the candidate changes
Context layout. The private [patch](../rmw-agnocast/standalone/dispatch/pending.patch)
counts events with unread status changes in a context. Graph updates,
deadline misses and admission loss increment only on a transition to
pending. Taking a status or destroying an unread event removes one.
Ordinary transitions and readiness checks use the context mutex.
The count is atomic because final destruction can occur outside that
lock. A nonzero count preserves the original per-handle check. Zero
allows skipping the scan in active() and clearing all event slots in
the output mask. This assumes each wait set uses its own context's
entities. An unrelated unread status keeps the slower path active.

Check the mapped reader library on each launch. Alternate stock and
fast arms over four pairs per batch. The timed batch brackets the event
loop inside active() after a direct poll wake. The interval includes
the two marker calls' timing overhead. With 64 idle readers the pooled
scan median / p95 fell from 5.931 / 12.834 to 0.126 / 0.320 µs, with
a lower median in all four pairs. Queue insertion to executor wait return
fell from 27.587 / 46.076 to 18.901 / 33.523 µs, with three lower medians.
Other stages moved as well. Use the separate untraced batches to judge
the effect on total latency.

Both builds passed the extended KeepAll loss probe. The candidate's
count went from one (16 losses coalesced) to two after a new graph match,
back to one after taking the match, then zero after taking the loss.
A repeated take kept it at zero. A new overflow woke a waiting thread.
Destroying the subscription with that loss unread restored zero. The
probe used two wait sets, checked simultaneous data and events, and
verified that an unrelated pending event did not wake a match-only wait.
These checks exercise specific interleavings, not exhaustive concurrency.

Both builds passed the standard /contract_deadline check, including
32 planned takes without C++ allocation, deadline pause/resume and
disconnect. Both passed poll_check with exact routing off and on for
each of transient, retained and drained descriptors, including deadline,
guard, RPC and shutdown behavior. An additional allocation check failed
in both builds. To reproduce, change the deadline_check argument in
check-pending.sh to /poll_check_topic, the direct polling topic. Both
recorded 298 C++ allocations across 32 planned takes and exited 8 before
the deadline assertions. Keep the direct-route allocation issue open.

For the untraced comparison, repeat each size with the first arm reversed
and include all rounds. Each launch verifies 60 frames and loan addresses.
The reports discard ten warmups per launch. Pooled p95 uses nearest rank.

[Untraced Path results](../rmw-agnocast/standalone/dispatch/pending.csv)
in µs. Combine both orders from individual frames. Wins count lower
candidate values in eight same-round pairs per workload.

| Idle readers | Stock median / p95 | Candidate median / p95 | Median / p95 wins |
| ---: | ---: | ---: | ---: |
| 64 | 76.348 / 140.212 | 78.582 / 126.096 | 4 / 5 |
| 0 | 69.675 / 112.620 | 73.067 / 115.445 | 3 / 3 |

At 64 idle readers the first four paired launches pooled to 78.632 vs
89.382 µs median, then 75.055 vs 71.734 in reverse order. With none,
70.291 vs 81.227 became 68.839 vs 65.437. Order and elapsed time are
confounded. All 40 Path launches passed. Minimum host MemAvailable was
15209 MiB during the runs. The earlier stacks, self-timed, return,
scaling and ownership reports regenerated byte-for-byte.

Keep the patch private. The event scan saving is repeatable but neither
workload establishes an end-to-end median gain. Next use a within-process
comparison of the wait path on a fixed graph, alternating the scan policy
across blocks. Separate time before wake from time after wake, and
measure busy event traffic as well as the idle case.

## 2026-12-12 — Alternate event scanning within a running reader

The previous separate-process results varied with launch order. Reuse
the private pending and pending-timed builds, Release CIE fixture, pinned
CPUs and Lyrical runner above. Start from fresh switch, switch-probe and
switch-load output directories under build/dispatch. Run serially.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
export WRITER_CPU=4 SEPARATE_CPU=5
e=experiments/rmw-agnocast/standalone/dispatch
b=build/dispatch/switch
mkdir -p "$b/results"
experiments/buffer/run-lyrical.sh python3 "$e/build-switch.py"
experiments/buffer/run-lyrical.sh python3 "$e/build-scale.py" switch-probe
bash "$e/run.sh" "$b/results/switch-timed" switch-timed
bash "$e/run.sh" "$b/results/switch" switch
experiments/buffer/run-lyrical.sh python3 "$e/build-scale.py" switch-load
bash "$e/run.sh" "$b/results/switch-load" switch-load
python3 "$e/stacks.py" "$b/results"/{switch-timed,switch,switch-load} > "$b/switch.csv"
```

Both policies use the same pending-counter binary and maintain the count.
Always scans the events and filters each handle. Counter skips the scan
and clears the event slots when no status is pending. This measures the
choice inside rmw_wait. It does not measure the cost of introducing the
counter, changing Context layout or deploying another binary.

Switch every five data returns. Guards and event-only wakes do not
advance the schedule. Audit the sequence per worker on thread exit.
Alternate the first policy between launches. Discard the first ten frames,
leaving five adjacent block pairs and 25 samples per policy per launch.
In the [results](../rmw-agnocast/standalone/dispatch/switch.csv), saved
rows summarize paired differences between block medians in µs (always
minus counter). Positive favors the counter. Other rows pool frame
samples. The pairs share a process and are not independent trials.

All runs use the same 10 Hz active Path stream with default callbacks.
Small adds no idle subscriptions. Large adds 64 and verifies 128 default
handlers. Busy keeps those readers and creates one raw matched event
outside the CIE wait set. Leave its status unread, verify pending state
at each measured data return, then take and check the match. This forces
a scan even though the active wait set has no event to deliver.

Four traced launches per graph gave 20 adjacent block pairs. On large
the median paired saving inside the readiness scan was 5.551 µs
(20/20 pairs faster), with 4.649 µs from queue insertion to wait return
and 5.095 µs from poll wake to callback (14/20). Publish to wake changed
by −0.656 µs. On small the median scan saving was 0.796 µs (20/20).
With an unread status it was −0.235 µs and wake to callback changed by
−0.021 µs. The wake timestamp is the return from ppoll, not a kernel
scheduler timestamp. The scan interval includes instrumentation overhead.

The separate deadline workload adds a publisher on a different topic
to the large graph. Publish once with a 37 ms offered deadline. Dispatch
the resulting repeated deadline misses through the active group and
verify cumulative count changes. Unlike the unread match, these events
are consumed as they occur. This tests concurrent event traffic without
forcing pending status at every data return.

Untraced publish-to-callback latency in µs, six launches per workload.
Each policy has 150 measured frames. Launch wins compare the two medians
of 25 samples in the same reader. Block wins compare adjacent groups of
five. Pooled medians and the median of paired differences answer
different questions.

| Workload | Always median / p95 | Counter median / p95 | Counter launch wins | Block wins |
| --- | ---: | ---: | ---: | ---: |
| Large | 77.635 / 131.326 | 75.892 / 132.718 | 6/6 | 19/30 |
| Small | 68.222 / 118.271 | 71.234 / 122.279 | 1/6 | 11/30 |
| Busy | 80.826 / 162.433 | 77.946 / 116.969 | 3/6 | 17/30 |
| Deadline | 58.469 / 109.985 | 54.863 / 110.366 | 4/6 | 15/30 |

Median within-launch savings were 5.856, −1.048, −0.240 and 1.793 µs
respectively. The busy control had a large pooled p95 difference even
though both policies scanned. Do not claim a tail improvement. Every
deadline launch verified 162 callbacks and 162 misses. All 36 launches
passed frame, address, cadence, mapping and schedule checks. Minimum host
MemAvailable during measurement was 15337 MiB. Six earlier reports
(stacks, self-timed, return, scaling, ownership, pending) reproduced
byte-for-byte.

The large idle graph shows a repeatable local saving. Keep this private
until an event-count threshold is tested at intermediate sizes. Compare
against the original RMW without counter maintenance and include a
same-policy control for periodic noise. Fixed five-frame blocks may line
up with unrelated activity. This test does not establish a production
threshold or a reduction in the gap to native Agnocast.

## 2026-12-12 — Reuse ready event positions during one rmw_wait

A context-wide counter cannot distinguish pending events on other wait
sets. Test a sparse index of ready positions without choosing a graph
size cutoff. Reuse the pending experiment's baseline, counter, return
hooks, Release executors and the switch-probe and switch-load fixtures.
The commands assume fresh pending/index, pending/index-timed and index
directories in build/dispatch. Use the same memory-limited Lyrical
runner as above.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
export WRITER_CPU=4 SEPARATE_CPU=5
e=experiments/rmw-agnocast/standalone/dispatch
i=build/dispatch/index
mkdir -p "$i/results"
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" --index
experiments/buffer/run-lyrical.sh python3 "$e/build-pending-check.py" --index
experiments/buffer/run-lyrical.sh python3 "$e/build-pending-check.py"
for arm in index pending baseline; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" "$arm"
done
experiments/buffer/run-lyrical.sh python3 "$e/build-stacks.py" --detail --pending index
experiments/buffer/run-lyrical.sh python3 "$e/build-switch.py" --index
bash "$e/run.sh" "$i/results/index-timed" index-timed
bash "$e/run.sh" "$i/results/index" index
python3 "$e/stacks.py" "$i/results"/{index-timed,index} > "$i/index.csv"
```

Apply [index.patch](../rmw-agnocast/standalone/dispatch/index.patch)
after pending.patch in the private copy. Each change to pending membership
advances a context generation. While holding the context lock, collect all
ready slot numbers on the first check of a wait and after each observed
generation change. An empty context needs no traversal. If the generation
is unchanged, use the recorded positions for subsequent readiness checks
and clear only the gaps in the output mask. Refresh before filtering even
when a guard short-circuits the first check. Multiple handles for one
status must all survive. Retain vector capacity only across calls. Each
new wait can change the event array, its order or its length.

The index still scans the handles once when building a nonempty-context
snapshot. It also reserves space for the full array on growth and writes
inactive slots on return. Thus it avoids repeated pointer traversal during
a wait, with linear worst-case space and time. Any status change in the
context can invalidate the snapshot, including one in another group.

All three separate builds passed the two-wait-set loss and match checks,
including two handles for one unread loss, reordered slots, null slots,
and a simultaneous guard and two ready statuses. They passed planned
takes on /contract_deadline, deadline pause/resume and disarm, and all
six direct polling configurations. These checks do not resolve the earlier
direct-route allocation issue.

In the timing binary all policies maintain the same count and generation.
Always scans, counter checks context emptiness, and index reuses ready
positions. Only the indexed policy needs the vector. Advance the policy
every five delivered frames, independent of guard and event-only wakes.
Discard one complete 15-frame cycle. Compare three adjacent blocks per
cycle and three cycles per launch. Positive saved_vs rows in the
[report](../rmw-agnocast/standalone/dispatch/index.csv) mean the index
was faster than the named policy. The traced runs rotate three starting
orders. The untraced runs cover all six permutations per workload.

With one unrelated unread match, precheck median rose from 0.430 to
3.316 µs versus the counter. The scan after poll fell from 5.350 to
0.161 µs. Require exactly one check between the previous callback and
the next publish for each analyzed frame. Add both checks and final
filtering per frame before calculating statistics. Filtering includes
the other entity kinds. This sum excludes setup and time blocked.
The paired median saving was 1.965 µs across nine block comparisons,
all positive. With no pending event, the same sum cost an additional
0.089 µs for 64 idle readers and 0.060 µs for zero.

Untraced pooled median / p95 in µs, 90 samples per policy per workload.
Wins compare the index against the counter, using medians within each
reader launch (15 frames per policy) and within each cycle (five frames
per policy). The blocks in a launch are correlated.

| Workload | Always | Counter | Index | Launch wins | Block wins |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small | 67.978 / 112.390 | 64.696 / 90.089 | 65.181 / 101.409 | 4/6 | 12/18 |
| Large | 72.570 / 102.541 | 72.596 / 124.022 | 71.243 / 106.488 | 4/6 | 10/18 |
| Unread match | 75.681 / 113.702 | 73.868 / 103.824 | 68.493 / 107.571 | 5/6 | 13/18 |
| Recurring deadline | 55.533 / 112.621 | 52.573 / 99.235 | 50.986 / 88.636 | 4/6 | 10/18 |

The unread-match median improved against always in all six launches
and against the counter by a median 5.666 µs within launches. The p95
against the counter rose by 3.747 µs. The scan effect is clearer than
the tail effect. The 33 launches verified all 60 frames, loan addresses,
cadence, library mappings and policy order. Each deadline launch verified
162 callbacks and misses. Minimum host MemAvailable during measurement
was 14879 MiB. Seven earlier reports reproduced byte-for-byte.

Keep the threshold-free index as an experimental candidate. The largest
advantage occurs when another wait set leaves a status unread. Establish
how often this occurs on a real graph before adding the bookkeeping.
Compare separate builds on a multi-group workload with graph churn,
including CPU and allocations. The shared timing binary cannot measure
the full cost of maintaining the generation or changing object layout.

## 2026-12-12 — Independently built event policies under endpoint churn

Does the sparse index help when two callback groups use the same context
and a publisher repeatedly joins and leaves? Reuse the three complete
Release RMW builds from the pending and index experiments. Each process
uses one policy throughout. Stock scans events, counter skips scans when
the context has no pending events, and slots indexes ready positions
within a single wait. All use the control rclcpp, standalone CIE, a
direct reader for /path_latency, and the same CPU placement.

Use the memory-limited Lyrical Docker setup from the dispatch experiments
with the existing release-cie probe build and runtime.sh. For a fresh
set of RMW libraries, first run build-pending.py without arguments and
then with --index under the same Lyrical runner. Start with no churn
directory. The fixture only changes a private copy of the Path reader.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
export WRITER_CPU=4 SEPARATE_CPU=5
e=experiments/rmw-agnocast/standalone/dispatch
j=build/dispatch/churn
experiments/buffer/run-lyrical.sh python3 "$e/build-scale.py" churn
mkdir -p "$j/results"
for batch in churn churn-counted churn-unread; do
  bash "$e/run.sh" "$j/results/$batch" "$batch"
done
python3 "$e/churn.py" "$j/results" > "$e/churn.csv"
```

One worker receives a 10 Hz Path stream and watches 48 idle subscriptions.
A second worker watches 16 more and runs a 37 ms timer. After frame 10,
the timer alternately creates and destroys a publisher every three frames
on the first idle topic. Check all eight joins and eight departures on
the data worker. In churn-unread, also register a match event outside
the executor on the active subscription and take it only after spin.
This deliberately keeps a status pending in the same context.

Use all six launch orders for ordinary churn and three cyclic orders for
each diagnostic. Exclude the first ten frames from latency. Read process
and data-worker CPU clocks at callback entry for frames 10 and 60
(one-based). The process includes both workers and background activity.
The separately linked counted executable measures ordinary C++ new and
new[] calls and requested bytes over the same window. This excludes
startup, direct malloc, over-aligned allocations and pool reuse. The
index can reserve capacity before the window. Counts do not measure
total memory footprint. Exclude counted runs from timing comparisons.

For ordinary churn, each policy delivered 300 measured frames. Latency
is pooled median / nearest-rank p95 in µs. CPU is the median over
five-second windows in ms. Calls and bytes are medians from the three
separate counted launches per policy.

| Policy | Latency | Reader CPU | Data worker CPU | Calls | Bytes requested |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock | 59.867 / 94.596 | 90.780 | 4.672 | 46,210 | 8,639,112 |
| Counter | 63.103 / 103.223 | 91.097 | 5.100 | 46,210 | 8,639,112 |
| Slots | 57.343 / 87.273 | 90.672 | 4.476 | 46,211 | 8,639,384 |

Slots beat stock on median latency in four of six rounds and p95 in
three. The median paired p95 difference was +0.837 µs despite the
lower pooled p95. Against counter, slots won five medians, four p95s
and all six data-worker CPU comparisons. Whole-reader CPU was lower
in only three rounds against each alternative.

All nine counted launches recorded 689 calls on the data worker. One
extra allocation and 272 bytes per window with slots would fit growth
to 34 positions on the other worker (16 idle subscriptions and one
publisher with two default handlers each, eight bytes per position).
The counter does not attribute allocations to call sites.

With one unread status, each policy delivered 150 measured frames.

| Policy | Latency (µs) | Reader CPU (ms) | Data worker CPU (ms) |
| --- | ---: | ---: | ---: |
| Stock | 59.867 / 93.635 | 91.155 | 4.573 |
| Counter | 63.669 / 108.112 | 92.387 | 4.860 |
| Slots | 57.793 / 93.655 | 90.573 | 4.864 |

Slots won two of three medians and one of three p95s against each
alternative. Frequent changes can invalidate the index. These runs do
not count invalidations or establish how common unread events are.
Both reader workers shared CPU 5. Changing the graph on a different
core may change contention.

All 36 launches verified reader library identity, cadence, 2,160 frames
including warmup, retained loans, matching addresses and 576 transitions
in total. Minimum host MemAvailable was 15,058 MiB. The threshold-free
index merits a check on an existing Universe graph before adoption.
Measure the frequency of pending statuses outside the current wait set
there. The small pooled median gain over stock and inconsistent paired
tails alone do not justify changing the default.

## 2026-12-12 — Sparse event index on the Universe three-LiDAR graph

Check whether the multi-group Path result transfers to the existing
crop and synchronization pipeline. The application and executor stay
unchanged. Use the three-LiDAR CIE regression overlays, the stripped
Lyrical Docker runtime, and the independently compiled baseline and
index libraries from the pending and index experiments. The launcher
checks Release flags, creates a temporary ament prefix for the selected
library and verifies the live mappings. Each launch uses a fresh process
graph with standalone CIE on the synchronizer. Use fresh output folders.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
u=build/dispatch/universe
bash "$e/universe.sh" timing
python3 "$e/universe.py" "$u" timing > "$e/universe.csv"
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" --observed
bash "$e/universe.sh" trace
bash "$e/universe.sh" control
python3 "$e/universe.py" "$u" trace > "$e/universe-events.csv"
```

Alternate both rate and implementation order across six paired rounds.
The fixture publishes at 10 or 20 Hz and omits the top sensor on odd
groups. Check all 24 outputs. Following the rehearsal convention, drop
the first four groups for timing. Report age from group start to sink
separately for complete and timeout outputs. Each pooled distribution
has 60 observations. Use nearest-rank p95 and median whole-launch CPU
(user plus system seconds including startup and shutdown). Each paired
round has only ten measured samples of each kind, so its p95 is the
maximum.

Run the instrumented index separately twice per rate. Count waits with
nonempty event arrays and sum their lengths. Count each wait at most
once per condition. Pending means a refresh saw a positive context
counter. Outside means a positive counter with no ready position in
this wait set. Reused means the generation was unchanged on a subsequent
check during the same wait, including when no event was pending.
Aggregate wait-set teardown reports by process role over the lifetime
of the graph. Both fixtures share a role.

For the positive control, reuse the churn probe from the previous entry.
Run one unread-match Path launch with the same observed library. It
detected pending events outside the wait set in all 249 event-bearing
waits. In contrast, the five Universe graph processes reported 1,457
waits across four launches, including 1,437 with event arrays and
27,286 positions in total. None observed a pending event. The index
reused an unchanged generation in 1,297 waits, all with empty readiness.
Exclude 46 unprefixed reports outside the five named graph processes.
The counters capture observations during waits, not every transition
between waits.

| Rate | Policy | Complete median / p95 (ms) | Timeout median / p95 (ms) | CPU (s) |
| --- | --- | ---: | ---: | ---: |
| 10 Hz | Stock | 3.101 / 4.579 | 41.985 / 42.754 | 3.315 |
| 10 Hz | Index | 3.374 / 4.714 | 42.083 / 42.836 | 3.273 |
| 20 Hz | Stock | 2.866 / 3.478 | 41.795 / 42.239 | 3.274 |
| 20 Hz | Index | 2.823 / 3.982 | 41.770 / 42.332 | 3.223 |

The index improved complete-group medians in one of six pairs at 10 Hz
and three of six at 20 Hz. It improved complete p95 in two pairs at
each rate. CPU was lower in nine of twelve pairs, but launch overhead
is included. All 28 Universe launches verified 60 input views with zero
copies and 24 outputs each. Minimum host MemAvailable was 14,933 MiB
during measurement and 14,928 MiB during the diagnostic build.

Keep stock for this workload. The synthetic unread case exposed a real
scan cost, but this graph never exercised it in the diagnostic runs.
The experiment does not isolate the cause of the slower tails. Revisit
the index if deployment traces show frequent pending events elsewhere
in a context. For this graph, profile data delivery and callback work
before changing the event algorithm.

## 2026-12-12 — Trace Universe delivery and vary the final cloud subscription

Use the preceding three-LiDAR runtime and original RMW baseline. The
fixture already marks top publication, crop callbacks, synchronization,
output publication and sink entry. Collect four original launches per
rate. As before, remove the first four groups from timing. Complete
groups have all three input sensors. Odd groups exercise the timeout.
Check the original fixture and the private verifier separately.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
s=experiments/rmw-agnocast/standalone
e=$s/dispatch
u=build/dispatch/universe
bash "$e/universe.sh" stages
python3 "$s/analyze-lidar-stages.py" "$u/stages" "$u/stages"
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py"
for mode in sink-pairs sink-stages; do
  bash "$e/universe.sh" "$mode"
  python3 "$s/analyze-lidar-stages.py" "$u/$mode" "$u/$mode"
done
python3 "$e/sink.py" "$u" > "$e/sink.csv"
```

Use fresh output folders. Build one private copy of sync_fixture with
the pipeline's Release flags and original link libraries. Only replace
the sink executable in a private launch file. The CPU condition keeps
the ordinary subscription. For the other condition, the sink explicitly
accepts agnocast_host_view and sets AGNOCAST_RMW_HOST_VIEW=1. Check the
actual data backend on every retained cloud. Read the const bytes from
HostCloudView directly to avoid materializing a CPU buffer during
validation. Keep the original byte-by-byte point, transform and metadata
checks. The publisher continues ordinary publication. This measures a
consumer choice and requires a reader that understands the view type.

For each rate alternate the receiver order in four pairs without tracing
and two pairs with tracing. Compare ages within the untraced pairs.
Use traces to localize costs. The final hop covers the interval from
just before publication to sink callback entry. A receiver may start
before publish returns. The signed after-return interval includes
scheduling and receive work. It does not isolate copy time. Tracing
writes to stderr, and its costs are included in traced intervals.

In the original traces the median final hop was 0.868 ms at 10 Hz and
0.787 ms at 20 Hz. The corresponding complete group ages were 2.775
and 2.635 ms. This motivated the following untraced comparison. Each
cell gives pooled median / nearest-rank p95 in ms over 40 groups.

| Rate | Sink | Complete | Timeout |
| --- | --- | ---: | ---: |
| 10 Hz | CPU | 2.667 / 3.520 | 41.637 / 42.175 |
| 10 Hz | View | 2.585 / 3.039 | 41.786 / 42.047 |
| 20 Hz | CPU | 2.419 / 4.308 | 41.541 / 42.594 |
| 20 Hz | View | 2.336 / 2.689 | 41.554 / 41.895 |

The view improved complete-group median in four of four 10 Hz pairs
and two of four 20 Hz pairs. It improved complete p95 in three pairs
at each rate, with only ten complete samples per launch. The timeout
median rose in seven of eight pairs. Avoid extrapolating the pooled
tail difference from this sample size.

Separate paired traces gave these complete-group medians in µs.
Each interval is summarized independently, so medians need not add.

| Rate | Sink | Publish call | Return to callback | Final hop |
| --- | --- | ---: | ---: | ---: |
| 10 Hz | CPU | 253 | 466 | 729 |
| 10 Hz | View | 598 | 45 | 655 |
| 20 Hz | CPU | 257 | 458 | 668 |
| 20 Hz | View | 591 | 42 | 640 |

Both rates showed a shorter final hop in both traced pairs. In all
four the publish call took longer with a view reader, even though
the publisher code was identical. Traced end-to-end medians were
higher with views, unlike the untraced results. The sink keeps all
clouds for later verification. A view keeps the publisher's shared
payload alive, whereas the CPU copy can release it earlier. Test
bounded retention before attributing publisher time to allocation
or changing defaults. This experiment supplies no evidence that
rclcpp callback dispatch itself became faster.

All 32 launches passed, verifying 768 output groups and metadata.
Minimum available host memory was 14,819 MiB in the runs and 14,678
MiB during the single-job build. The sink report records per-launch
and pooled results. The build and launch scripts leave installed
fixtures and production sources unchanged.

## 2026-12-12 — Does subscriber retention affect the publisher?

Reuse the three-LiDAR setup above with fresh retention output folders.
Both arms subscribe to agnocast_host_view. The private fixture checks
every point and transform in the receiving callback after timestamping
arrival. Save the offsets and check the group order, stamps and metadata
after spin. Hold keeps each message until the end. Release drops the
map's reference after validation and lets the callback argument expire
on return. Weak owner counts distinguish the two lifetimes. Record the
number of distinct addresses seen in 24 views without logging pointers.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
s=experiments/rmw-agnocast/standalone
e=$s/dispatch
u=build/dispatch/universe
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" --retention
for mode in retention-stages retention-pairs; do
  bash "$e/universe.sh" "$mode"
  python3 "$s/analyze-lidar-stages.py" "$u/$mode" "$u/$mode"
done
python3 "$e/sink.py" "$u" --retention > "$e/retention.csv"
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" --faults
bash "$e/universe.sh" faults
python3 "$e/faults.py" "$u/faults" > "$e/faults.csv"
```

Alternate launch order as in the sink comparison. Use four untraced
pairs and two traced pairs per rate. The additional 10 Hz diagnostics
use a separate Release RMW. Around HostCloud construction for /output,
read the publishing thread's minor and major fault counts and measure
elapsed time. Record ordinal payload address IDs after timing and
cross-check the count against the sink. Compare hold and release at
depth 5, then release at depth 32, and reverse the order. The deep
condition sets the synchronizer's maximum_queue_size, which also changes
input and metadata history. Include all frames in this diagnostic so
that the transition from fresh to previously touched pages is visible.

All 12 hold launches in the ordinary and stage batches ended with
24 live owners and 24 distinct payload addresses. All 12 release
launches had zero live owners and 21 distinct addresses. The original
untraced batch returned nonzero after its final graph, despite verified
outputs and clean exits for all five processes. The wrapper was edited
during the batch. The cause remains unconfirmed. Exclude the last 10 Hz
pair and replace it with a clean, same-order release then hold rerun.

Pooled age in ms, median / nearest-rank p95 over 40 observations per
cell after skipping the first four groups of each launch.

| Rate | Retention | Complete | Timeout |
| --- | --- | ---: | ---: |
| 10 Hz | Hold | 2.559 / 3.126 | 41.783 / 42.078 |
| 10 Hz | Release | 2.173 / 3.139 | 41.384 / 41.973 |
| 20 Hz | Hold | 2.452 / 2.814 | 41.592 / 41.894 |
| 20 Hz | Release | 2.074 / 2.754 | 41.331 / 41.668 |

Release improved complete and timeout medians in all eight pairs.
Complete p95 improved in five pairs. Whole-launch CPU had no consistent
gain. In the four traced pairs, release reduced the median publish
interval every time. Median paired savings were 255 µs at 10 Hz and
238 µs at 20 Hz. The corresponding final-hop savings were 259 and
217 µs. The post-return interval changed by less than 11 µs in the
paired medians. Compare only within these runs because both arms moved
validation into the callback.

In six additional diagnostic launches, all 48 hold constructions and
all 48 deep-history release constructions incurred minor faults. At
depth 5 with release, 26 of 48 constructions had zero minor faults.
There were no major faults. The laptop page size was 4 KiB. The 768 KiB
and 512 KiB clouds incurred median counts of 192 and 128 minor faults
respectively under hold. These counts are consistent with touching
fresh pages during construction. The probe covers metadata and payload
construction together and cannot assign individual faults to an address.

| Release at depth 5 | With minor faults, count and median | Without, count and median |
| --- | ---: | ---: |
| 768 KiB | 14 at 536 µs | 10 at 30 µs |
| 512 KiB | 8 at 399 µs | 16 at 26 µs |

Only six of the 48 release payloads repeated a previous starting address,
all 512 KiB. Address repetition alone misses reuse of already resident
pages. The publisher's ordinary host-cloud path still copies bytes.
The result supports a retention-dependent cost on the publishing side,
without establishing which allocator or history mechanism is responsible.
Next compare a sustained run past the history depth before considering
an opt-in allocation change. Keep application retention and QoS intact.

All 30 included launches verified 720 groups and metadata. Minimum host
MemAvailable was 14,783 MiB during runs and 14,723 MiB during builds.

## 2026-12-12 — Follow publisher faults past the history window

The previous 24 groups could not fill the synchronizer's depth-32
history. Run 104 groups at 10 Hz with the same metadata, point, owner
and address checks. Use the existing extended source to generate inputs
as needed before each scheduled release. Only the source sees
SYNC_EXTENDED. The private sink expects 104 ordered outputs, verifies
each payload on arrival, and keeps the ordinary strict metadata checks.
Do not compare absolute timings directly with the 24-group fixture,
which pre-generates the source payloads.

Reuse the original baseline and faults RMW builds, Release pipeline
and stripped Docker setup from the retention comparison. Start with
no build/dispatch/universe/history directory. Run the commands from
the colcon checkout.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
h=build/dispatch/universe/history/results
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" --history
bash "$e/history.sh"
python3 "$e/history.py" "$h"
```

For each library, run release at depth 5, release at depth 32 and
hold at depth 5, then reverse. The depth parameter also changes input
and metadata history. Compare the first 24 groups, the next 48 and
the final 32. This is an exploratory split chosen after seeing the
first depth-32 trace. Preserve the full transition in history-frames.csv
under the run directory. The tracked history.csv reports each launch
and window separately. The instrumented library measures thread faults
and HostCloud construction. Use only the ordinary library for end-to-end
age. Every group contributes to the fault counts, including startup.

Both diagnostic repeats produced identical counts of constructions
with at least one minor fault. No major faults occurred.

| View lifetime and depth | First 24 | Next 48 | Last 32 | Last fault, one-based |
| --- | ---: | ---: | ---: | ---: |
| Release, 5 | 11 | 0 | 0 | 19 |
| Release, 32 | 24 | 26 | 0 | 67 |
| Hold, 5 | 24 | 48 | 32 | 104 |

For the last 16 complete clouds per launch, median construction time
was 36 and 38 µs for release at depth 5, 37 and 40 µs for release at
depth 32, and 559 and 562 µs for hold. Reading the vendored
agnocast_kmod/agnocast_ioctl.c shows that the publisher release search
covers entries beyond its requested depth and skips those that are
still referenced. The type-erased publish path in agnocast_publisher.hpp
then calls the deleter on returned addresses. This explains why both
history and outstanding readers matter. It does not predict the exact
last fault or specify how the allocator reuses pages.

Complete-group age from group start to sink entry, last 32 outputs per
untraced launch. Pool the 16 complete groups from each repeat for the
median and nearest-rank p95. The two individual medians show the
between-launch spread.

| View lifetime and depth | Run medians (ms) | Pooled median (ms) | Pooled p95 (ms) |
| --- | ---: | ---: | ---: |
| Release, 5 | 1.328 / 1.466 | 1.428 | 1.796 |
| Release, 32 | 1.444 / 1.422 | 1.436 | 1.797 |
| Hold, 5 | 1.915 / 1.938 | 1.915 | 2.206 |

The original 24 groups overstated sustained cost for depth 32. With
prompt release, both depths reached similar late-window latency.
Holding all outputs continued to cost roughly half a millisecond.
Two repeats cannot establish tail equivalence. Do not reduce QoS or
add a publisher pool based on this result. For future timing, report
startup and steady state separately and test bounded reader lifetimes
representative of actual consumers. Keep a retention stress case.

All 12 launches passed, including 1,248 outputs with metadata and 3,120
input views with no synchronizer input copies. Minimum host MemAvailable
was 14,550 MiB during runs and 14,729 MiB during the build.

## 2026-12-12 — Revisit native versus standalone on a sustained graph

Audit the original comparison before interpreting the retention result.
The standalone benchmark.sh nominal and double batches call bench-universe.sh
with --cie-nominal and --cie-regression. In the ordinary three_lidar launch,
the crop and synchronizer view settings do not configure the final sink.
The stock fixture.cpp directory path has used native_sync::cpu_copy before
receive since 81105097e. The ordinary RMW subscription requests no host
view, so the host-cloud take path copies wire.bytes before receive.
Both retained CPU messages for verification. The historical comparison
included a CPU copy on each side. Comparing that native number directly
to the new private view-sink RMW numbers would mix receiver policies.
Likewise the earlier 24-group runs with pre-generated payloads measure
a different source workload. This audit concerns the LiDAR pipeline,
not Path or the standalone crop benchmarks.

Use the same extended source and 104-output private sink as the history
experiment. On native, replace the directory sink copy with the same
collector_view adapter already used at the native synchronizer input.
It wraps the native loan's vector in a process-local read-only Buffer
and copies metadata. The standalone reader explicitly opts into the
RMW host view. Both timestamp arrival before validating every point in
the callback and drop the message before the next group. Check zero
live owners at the end. The separate CPU controls keep the ordinary
native copy and RMW CPU take paths but use the same callback-scoped
validation and check the CPU backend and message expiration.

This compares complete configured stacks. The native graph uses
bundled CIE at the synchronizer and sink, the native single-threaded
crop container, and Cyclone DDS for ordinary ROS traffic. The standalone
graph uses standalone CIE at the synchronizer, the ROS component
container and a single-threaded ROS sink in the stripped runtime.
Neither uses a gateway. Check the seven native point-cloud routes,
the standalone RMW mapping and all 260 synchronizer input views. CPU
figures cover the launcher and graph through shutdown, including
different control-plane activity. They cannot identify RMW-only CPU.

The archived 524ad8a37 fixture.cpp and three_lidar.launch.py match the
current stock files byte for byte. Inspect the historical RMW take path,
the runner and the four-group exclusion with these commands.

```bash
git diff 524ad8a37 HEAD -- src/universe_sync_benchmark/fixture.cpp src/universe_sync_benchmark/launch/three_lidar.launch.py
git show 524ad8a37:src/rmw_agnocast/rmw.cpp | grep -nE 'host_view|cloud.data = wire.bytes'
git show 524ad8a37:experiments/rmw-agnocast/standalone/bench-universe.sh
git show 524ad8a37:experiments/rmw-agnocast/standalone/run-universe.sh
grep -n 'int(age), 4' experiments/rmw-agnocast/standalone/analyze-final.py
```

Use the previous stripped and native Lyrical overlays in the experiment
checkout. Start with fresh private fixture directories, or reuse the
unchanged --history build from the preceding experiment. Build and run
serially. The launcher checks the existing Release targets first.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
u=build/dispatch/universe
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" --history
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" --native-history
bash "$e/compare-history.sh" results release
python3 "$e/compare-history.py" "$u/native-history/results" > "$e/compare-history.csv"
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" --cpu-history
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" --native-cpu-history
bash "$e/compare-history.sh" results cpu
python3 "$e/compare-history.py" "$u/native-cpu-history/results" > "$e/compare-history-cpu.csv"
```

Run six paired rounds per rate per receiver policy, reversing rate and
stack order on even rounds. Run the view batch first. Between-policy
comparisons may include changes in laptop load. Within each launch,
report startup (groups 1–4), early (5–24), middle (25–72), late (73–104)
and the aggregate after the first four groups. Report complete and
timeout groups separately. Pooled ratios divide independently pooled
quantiles, with nearest-rank p95. Paired ratios compare within each
round. The late window contains 16 complete groups per launch, so a
per-launch late p95 is the maximum. The aggregate CPU and memory
columns in each window refer to whole launches.

Complete-cloud latency, pooled over six launches per stack and rate.
Age is in ms from group start to callback entry. Each early comparison
uses 60 observations per stack and each late comparison uses 96.
Each pair of numbers is median / p95.

| Sink | Hz | Early RMW/native | Late native (ms) | Late RMW (ms) | Late RMW/native |
| --- | ---: | ---: | ---: | ---: | ---: |
| CPU copy | 10 | 0.967 / 0.898 | 1.305 / 1.517 | 1.438 / 1.895 | 1.102 / 1.249 |
| CPU copy | 20 | 1.010 / 0.861 | 1.262 / 1.564 | 1.349 / 1.727 | 1.068 / 1.104 |
| View | 10 | 0.922 / 0.856 | 1.262 / 1.477 | 1.409 / 1.719 | 1.116 / 1.164 |
| View | 20 | 1.048 / 0.880 | 1.204 / 1.467 | 1.264 / 1.521 | 1.049 / 1.037 |

The short window favored the standalone stack on p95 in all four
conditions. The late window favored native in all four. At 10 Hz
with CPU copies the late p95 gap was 378 µs, crossing the 1.2×
milestone in four of six launch pairs. The median paired p95 ratio
was 1.271. Even pooling groups 5–104 gives only 0.910 for this p95
ratio because slow early frames influence the combined tail. Do not
infer a stable steady-state ratio from the short benchmark or from
a single aggregate over a longer run. Report separate windows and
record the receiver policy. A longer stationary segment is needed
to narrow tail uncertainty.

Whole-launch median CPU seconds (native vs standalone) were 2.496 vs
3.492 and 2.339 vs 3.366 for CPU copies at 10 and 20 Hz respectively.
For views these were 2.527 vs 3.444 and 2.340 vs 3.297. Measure CPU
by process over matched active windows before attributing the extra
work to a specific layer. Intentional timeout medians were between
40.87 and 41.02 ms in all late windows.

All 48 launches verified 4,992 outputs with metadata in total, including
2,496 intentional timeouts, and 12,480 input views. No output owner
remained at the end of verification. Minimum host MemAvailable was
14,847 MiB during measurement and 14,699 MiB during the new builds.
No production package or archived benchmark data changed.

## 2026-12-12 — Time shared delivery and private copying on the same cloud

Start with the sustained 104-group view setup above, including both
native and standalone Release overlays. The two new private executables
use the existing native collector_view and RMW agnocast_host_view paths.
Time the first point in the final receive callback after extracting the
header stamp (T1). Construct a private PointCloud2 using its ordinary
C++ copy constructor in make_shared and read the same ROS clock again
(T2). The source group stamp T0 is taken just before the first sensor
publishes. Both ages include cropping and synchronization. T1 is the
application's observation of a readable view, not a timestamp inside
the transport. T2 includes allocating a shared pointer and copying the
message metadata and payload. The elapsed interval includes any
preemption. It does not measure the ordinary CPU subscription's
internal copy in isolation.

Lyrical Buffer copy construction calls clone. HostCloudView::clone
returns a CPU implementation. After T2, require the CPU backend,
different byte storage, identical bytes and matching message fields.
Then check the original view against every expected transformed point
and verify collection metadata as before. Keep all per-cloud console
output outside the timed stream. The extra checks still consume CPU
after T2, so this condition can affect later samples.

Use fresh build directories dual-history and native-dual-history under
build/dispatch/universe. Keep the same short native executor wait,
CIE synchronizers, stripped standalone runtime and reversed stack and
rate order on even rounds as in the previous comparison.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
u=build/dispatch/universe
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" --dual-history
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" --native-dual-history
bash "$e/compare-history.sh" results dual
python3 "$e/compare-history.py" "$u/native-dual-history/results" --dual > "$e/compare-history-dual.csv"
```

In the dual CSV, full and partial ages end at T1. The ready columns end
at T2. Copy columns summarize T2 minus T1 computed per cloud before
pooling. Use nearest-rank p95. The original view-only and ordinary CPU
controls were measured in earlier batches. Reanalyzing their logs with
the updated analyzer reproduced both tracked CSVs byte for byte.
A synthetic nonadditive median check (readable ages 100, 200, 300 ns
and ready ages 400, 220, 310 ns) gave the correct paired median cost
of 20 ns. Removing, duplicating or reversing a timestamp in a log in
memory caused the analyzer to reject that sample set.

Late complete-cloud results (groups 73–104, 96 complete samples per
stack and rate). Each entry gives the median / p95. Both control ages
and paired ages are measured from group start.

| Hz | Stack | View only (ms) | Dual T1 (ms) | Explicit copy (µs) | Dual T2 (ms) | Ordinary CPU (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 10 | Native | 1.262 / 1.477 | 1.252 / 1.585 | 53.6 / 77.8 | 1.298 / 1.632 | 1.305 / 1.517 |
| 10 | RMW | 1.409 / 1.719 | 1.418 / 1.721 | 47.3 / 386.4 | 1.467 / 1.943 | 1.438 / 1.895 |
| 20 | Native | 1.204 / 1.467 | 1.221 / 1.486 | 42.2 / 67.8 | 1.265 / 1.543 | 1.262 / 1.564 |
| 20 | RMW | 1.264 / 1.521 | 1.321 / 1.646 | 48.2 / 351.0 | 1.376 / 1.776 | 1.349 / 1.727 |

The median gap was already present at T1. RMW/native T1 median ratios
were 1.133 and 1.081, compared with T2 ratios 1.130 and 1.088.
T1 p95 ratios of 1.086 and 1.108 increased to 1.190 and 1.151 at T2.
Only three of six paired T2 p95 comparisons per rate fell within 1.2×.
The ordinary CPU control was faster at pooled p95 than explicit copying
in each condition. Separate launch batches do not establish a causal
advantage. Timeout-group copy medians were 27–34 µs for 512 KiB,
versus 42–54 µs on complete 768 KiB clouds.

Every standalone launch had one late complete copy above 300 µs, on
zero-based sequence 98, 100 or 102. No native late copy exceeded that
threshold. This descriptive threshold was chosen after seeing the
samples. Six events in 96 observations can determine the p95. Inspect
the per-launch worst copy separately from the aggregate distribution.
Repeat two rounds per rate with a reader-thread minor fault counter
around the two timestamps, excluding those diagnostic runs from the
table. Fail the diagnostic on a major fault.

```bash
for opt in dual-history native-dual-history; do
  experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" "--$opt" --copy-faults
done
bash "$e/compare-history.sh" results dual faults
python3 "$e/copy-tail.py" "$u" > "$e/copy-tail.csv"
```

Each of the four diagnostic standalone runs recorded minor faults on
exactly its slowest late complete copy. At 10 Hz the two copies took
263 and 280 µs with 128 faults each. At 20 Hz they took 435 and 416 µs
with 192 faults each. All other late complete copies, including every
native one, had zero faults. The diagnostic peak shifted to sequence
90 or 94. These counters cover the copying thread and both clock reads.
They cannot attribute faults to a particular address or prove the
uninstrumented spikes had identical causes. Do not transfer this
finding to the ordinary CPU take path without measuring it directly.

The next useful control is to reuse a preallocated private destination
and compare with ordinary copy construction, tracking faults, byte
identity and ownership. Investigate the gap before T1 separately with
matched publisher and callback stage timings. No RMW or executor
implementation change follows from these measurements.

The 24 timed and eight diagnostic launches verified 3,328 output
groups with metadata and 8,320 synchronizer input views. No output
view remained live after verification. Minimum host MemAvailable was
14,820 MiB during runs and 14,618 MiB during builds.

## 2026-12-12 — Reuse the private destination and trace delivery before the copy

Test whether receiver allocation contributes to the late tail found
above. Use the same private view subscribers and T1/T2 boundaries.
Prepare one private CPU PointCloud2 per receiver before subscribing.
Resize its payload to the largest complete group (768 KiB), touching
the pages. Copy all metadata and assign the underlying const vector
into the existing CPU Buffer. Whole-message assignment would invoke
Buffer cloning and replace the prepared storage. Assert the destination
address never changes through alternating 768 and 512 KiB messages,
that it differs from the source, and that all bytes and metadata match.
Only the verifier owns the destination and it processes one cloud at
a time. A consumer retaining messages or processing callbacks in
parallel would need separate live destinations.

This comparison changes both allocation and how the message is copied.
It does not eliminate copying or guarantee that every metadata field
avoids allocation. The earlier fresh-copy control used make_shared and
the generated copy constructor. Reuse it as a separate batch on the
same host. Preserve six alternating rounds per rate for timings and
two per rate for reader-thread faults.

```bash
set -e
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
u=build/dispatch/universe
for opt in dual-history native-dual-history; do
  experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" "--$opt" --reuse
done
bash "$e/compare-history.sh" results dual reuse
for opt in dual-history native-dual-history; do
  experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" "--$opt" --reuse --copy-faults
done
bash "$e/compare-history.sh" results dual reuse-faults
python3 "$e/compare-history.py" "$u/native-dual-history-reuse/results" --dual > "$e/compare-history-reuse.csv"
python3 "$e/copy-tail.py" "$u" --reuse > "$e/copy-tail-reuse.csv"
```

Late complete clouds only, 96 per row. T1 is elapsed time from the
group stamp to the shared view at callback entry. T2 ends after the
private copy. Each cell shows median / p95. Compute copy cost on each
message before taking percentiles.

| Hz | Stack | Fresh copy µs | Reused copy µs | Reuse T1 ms | Reuse T2 ms |
|---|---|---|---|---|---|
| 10 | Native | 53.6 / 77.8 | 35.5 / 79.3 | 1.191 / 1.488 | 1.228 / 1.564 |
| 10 | Standalone | 47.3 / 386.4 | 39.6 / 89.3 | 1.340 / 1.543 | 1.381 / 1.607 |
| 20 | Native | 42.2 / 67.8 | 35.1 / 71.8 | 1.164 / 1.373 | 1.205 / 1.443 |
| 20 | Standalone | 48.2 / 351.0 | 35.0 / 81.7 | 1.261 / 1.523 | 1.296 / 1.566 |

The largest late complete copy across both stacks was 126.817 µs.
All eight diagnostic launches recorded zero minor faults in this
window. Startup still incurred faults. The repeated late spike went
away with reuse. The standalone median was already 149 µs behind at
T1 at 10 Hz and 97 µs behind at 20 Hz. The pooled T2 ratios were
1.124 / 1.027 and 1.076 / 1.085 respectively. Median graph CPU time
per launch remained higher for standalone (3.34 vs 2.40 s at 10 Hz,
3.24 vs 2.24 s at 20 Hz). One private destination is safe only until
the next write. Consumers retaining copies need independent storage.

For a separate view-only diagnostic use the earlier history sinks.
Recompile one object per native component with the original Release
flags and relink private libraries. Match the existing stderr markers
around crop callbacks, synchronizer input and output publication.
Select these libraries only in the traced native launch. Alternate
launch order twice at each rate and join events by sensor stamps.

```bash
experiments/buffer/run-lyrical.sh python3 "$e/build-native-stages.py"
bash "$e/compare-history.sh" stages release stages
python3 "$e/history-stages.py" "$u/native-history/stages" > "$e/history-stages.csv"
```

In all eight traces the top sensor was the last input for every
complete group in both reported windows. Early (indices 4–23),
standalone spent 276–328 µs inside output publication compared with
50–74 µs native. Its earlier crop stages were faster. Late (72–103),
publication took 48–61 vs 41–62 µs. The signed interval from publish
return to sink entry was consistently longer on standalone, by
11–20 µs across the four paired medians. The sink can run before
publication returns, so this interval is not an executor latency
measurement. The whole final hop starts before the publish call.

The traced late total favored standalone in round one at both rates
and native in round two when order reversed. Two rounds with stderr
logging and view-only sinks cannot locate the entire untraced T1 gap.
Do not add stage medians. Next use buffered timestamps on the same
dual receiver, with more balanced repetitions and an untraced control,
before deciding whether to change dispatch.

Across 24 timing, eight fault and eight trace launches, verified
4,160 output groups and 10,400 input views. All 32 reuse launches
verified stable destination storage throughout. Minimum observed
host MemAvailable was 13,468 MiB during builds and 14,242 MiB
during launches. Regenerated the fresh and reused timing and fault
reports and the stage report byte for byte. Only fixtures and
experiment tooling changed.

## 2026-12-12 — Buffer stage events and interleave untraced dual receivers

Does the late delivery difference survive reversing the order and
removing callback log I/O? Use both reusable sinks and the private
native stage DSOs from the previous entry throughout. Keep the same
Release libraries, container memory caps, domain, rates and workload.
In odd rounds launch native first, in even rounds standalone first.
At each rate run both stacks with and without tracing before moving
on. Trace first in rounds 2, 3 and 6. Reverse rate order on even rounds.

For this diagnostic only, interpose the exact stderr format used by
stage_trace.hpp. These binaries call fprintf and ignore its return
value for markers. Reserve a slot atomically in a pre-touched array,
copy the label and two integers, then flush per process at shutdown
inside a private container /tmp. Keep the heaphook first in LD_PRELOAD.
The initial standalone launch failed because the environment override
dictionary omitted that inherited key. Read the inherited value when
absent and start a new series. Reject markers printed before shutdown,
missing records and overflow. The control omits the interposer and
disables markers. Tracing still adds clock reads and memory traffic.

With the earlier Docker runtime wrapper and both history builds intact,
use a fresh output directory for each replay.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
u=build/dispatch/universe
p=$u/native-dual-history-reuse/paired2
experiments/buffer/run-lyrical.sh gcc -O3 -Wall -Wextra -Werror -fPIC -shared "$e/buffer-stages.c" -o "$u/buffer-stages.so"
bash "$e/compare-history.sh" paired2 dual reuse-trace
for mode in control buffered; do
  python3 "$e/compare-history.py" "$p/$mode" --dual > "$e/paired-$mode.csv"
done
python3 "$e/history-stages.py" "$p/buffered" --buffered > "$e/paired-markers.csv"
python3 "$e/paired-stages.py" "$e" > "$e/paired-deltas.csv"
```

Compare standalone minus native within each round. Trace effects are
buffered minus control on the same stack. Report the median of the
six differences and separate the three rounds in each launch order.
Use pooled sample percentiles separately to describe absolute latency.
Signed intervals after return can include concurrent work. In particular
crop_out marks callback exit, not the instant a crop was published.

All 48 launches verified 4,992 output groups and 12,480 synchronizer
input views. The 24 traced launches each buffered 1,144 markers.
The controls emitted none. Minimum host MemAvailable was 14,484 MiB.
All four reports and the earlier two-round stage report regenerated
byte for byte.

Untraced late complete clouds (96 per stack per rate), median / p95
in ms from the source group stamp.

| Hz | Stack | Shared view | Private copy ready | Median graph CPU s |
|---|---|---|---|---|
| 10 | Native | 1.292 / 1.606 | 1.348 / 1.679 | 2.381 |
| 10 | Standalone | 1.408 / 1.628 | 1.470 / 1.675 | 3.398 |
| 20 | Native | 1.171 / 1.485 | 1.229 / 1.544 | 2.245 |
| 20 | Standalone | 1.294 / 1.675 | 1.351 / 1.742 | 3.296 |

Standalone T1 medians were higher in all 12 control pairs. The median
paired gaps were 156 and 123 µs at 10 and 20 Hz. Pooled T2 ratios
were 1.090 / 0.997 and 1.099 / 1.128. Each T2 metric met 1.2× in
six of six pairs at 10 Hz and five of six at 20 Hz.

The buffered T1 gaps were 126 and 189 µs. These separate launches
include host variation, so avoid a fixed correction for instrumentation.
The top sensor reached sync last in all late complete groups. The
interval from top crop exit to sync entry was longer on standalone
in all 12 pairs (median differences 38 and 40 µs). Output publish
return to sink entry also increased in all 12 (34 and 39 µs), as did
the entire final hop (51 and 44 µs). Top publish return to crop entry
increased in 11 of 12 (61 and 71 µs), while top crop duration moved
in either direction (1 and 2 µs). Output publication itself cost an
extra 242 and 203 µs early, falling to 10 and 7 µs late.

These intervals overlap. Their medians cannot be summed or attributed
solely to rclcpp. Next isolate one steady-state receiver with markers
around wakeup, take and callback dispatch before changing either
executor. Keep the early publication behavior separate.

## 2026-12-12 — Follow the output cloud through one receiver at 20 Hz

Keep the three-LiDAR workload and reusable private copy. Focus on
the final hop at the higher rate, where buffered and control results
differed most. Only the output sink loads the extra receiver probe.
The native sink uses bundled CIE. The standalone sink spins a
single-threaded rclcpp executor with both /output and /output_info.
The standalone CIE setting in this graph selects the synchronizer.

An initial trace had two Agnocast callbacks per output on standalone.
A timestamp alone cannot distinguish the cloud from metadata. Editing
the running launch script also interrupted that preliminary series.
Discard the trial, label the native cloud invocation by route and the
successful rcl_take by ROS topic, and repeat all controls. Use the
earlier native stage components, reusable receiver builds, stage buffer
and the Release agnocastlib object tree used by build-stacks.py.
Recompile only the callback object in a private library. Capture worker
identity with each event and use the same system clock as the stage
markers. Alternate launch and probe order as above.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
u=build/dispatch/universe
p=$u/native-dual-history-reuse/tagged
experiments/buffer/run-lyrical.sh bash "$e/build-receiver.sh"
bash "$e/compare-history.sh" tagged dual reuse-receiver-trace
for mode in control buffered; do
  python3 "$e/compare-history.py" "$p/$mode" --double --dual > "$e/receiver-$mode.csv"
done
python3 "$e/receiver.py" "$p/buffered" > "$e/receiver.csv"
```

Join each output publication to its sink by header stamp. Within each
publication interval match the cloud callback to the preceding successful
epoll_wait on that worker. This is userspace return, not the scheduler's
wakeup timestamp. The invoke marker precedes the native application
adapter or the standalone RMW queue callback. For standalone, locate the
cloud's successful take and preceding wait returns on the executor thread.
The signed interval to rmw_wait return can include queue admission, thread
scheduling and work on metadata. Native calls the adapter directly and
has no equivalent cloud rcl_take. The tag check after take is included
in the final dispatch interval.

All 24 launches verified 2,496 output groups and 6,240 input views.
Minimum host MemAvailable was 14,958 MiB. All three reports reproduced
byte for byte, as did the previous dual-rate control and buffered
reports. Controls emitted no stage or receiver events.

For the 96 late complete clouds per stack the untraced pooled T1
median / p95 ratios were 1.132 / 0.985. T2 ratios were 1.122 / 0.987.
Each metric met 1.2× in five of six pairs. Traced T1 ratios were
1.148 / 1.090. Treat the trace as diagnostic.

Median of six per-launch medians in µs, indices 72–103, complete only.

| Interval | Native | Standalone |
|---|---:|---:|
| Output publish return to worker epoll return | 3.19 | 15.68 |
| Worker epoll return to loan callback invocation | 16.98 | 13.75 |
| Loan callback invocation to sink entry | 2.98 | 26.43 |
| Worker epoll return to sink entry | 20.56 | 44.87 |
| Output publish start to sink entry | 72.65 | 120.94 |

On standalone the median interval from loan invocation to the wait
return preceding the cloud take was 16.35 µs. The subsequent intervals
were 0.32 µs to rcl_wait return, 1.79 µs to rcl_take entry, 2.61 µs
inside rcl_take and 0.60 µs from take return to sink entry. The
medians describe separate distributions and do not add up.

Metadata was taken first in 32 of 96 late complete groups. In all
five rounds with both orders, the loan-to-sink median was higher
when metadata came first (31.1–43.8 µs vs 15.7–24.1 µs). The sixth
cloud-only-first round measured 25.6 µs. Order was observed, not
randomized. Worker timing may influence both order and latency.
The interval after take is a small target here. Next compare ordinary
and direct polling of /output on the same standalone sink, keeping
metadata enabled, and check the order distribution alongside T1/T2.

## 2026-12-12 — Poll the output cloud directly on the receiver thread

Does moving cloud acquisition into the existing wait set shorten
delivery in the 20 Hz graph? Use the preceding tagged receiver
builds, source, synchronizer, reusable copy, metadata subscription
and single-threaded standalone receiver unchanged. Compare native,
ordinary standalone and standalone with AGNOCAST_RMW_POLL_TOPIC
set to /output only on the sink. Leave READY_ROUTE and REUSE_WAIT_FD
unset to isolate the basic polling path. This is a blocking wait.
Use all six permutations of the three stacks, each twice in every
position, and alternate control and trace blocks as before.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
u=build/dispatch/universe
p=$u/native-dual-history-reuse/poll-output
bash "$e/compare-history.sh" poll-output dual reuse-direct-trace
for mode in control buffered; do
  python3 "$e/compare-history.py" "$p/$mode" --double --dual --direct > "$e/poll-output-$mode.csv"
done
python3 "$e/receiver.py" "$p/buffered" --direct > "$e/poll-output.csv"
```

Match each tagged cloud invocation to the thread taking /output.
Require different threads for ordinary standalone and the same thread
for direct polling. Measure from successful ppoll return for direct
polling, including the subsequent nonblocking epoll lookup. The
ordinary and native workers wait in epoll. A signed publish-return
interval may include concurrent execution and is not scheduling
latency alone. Compare pooled age percentiles on untraced launches
and per-launch stage medians on traced launches separately.

The 36 launches verified 3,744 output groups and 9,360 input views.
Minimum host MemAvailable was 14,514 MiB. All 624 traced direct cloud
acquisitions ran on the executor thread. Metadata remained enabled.

Untraced late complete groups, 96 per arm. Medians and p95s in ms.

| Receiver | Shared view | Private copy ready | Median graph CPU s |
|---|---|---|---|
| Native | 1.157 / 1.425 | 1.200 / 1.488 | 2.303 |
| Ordinary | 1.293 / 1.507 | 1.321 / 1.566 | 3.371 |
| Direct | 1.307 / 1.603 | 1.347 / 1.650 | 3.479 |

In paired untraced comparisons direct improved the shared-view median
in three rounds and p95 in two. Graph CPU time increased in all six
(median paired difference +91 ms). On the traced graph, direct reduced
the median signed publish-return to poll-return span by 6.6 µs and
the loan invocation to sink span by 9.2 µs across pairs. Poll return
to loan invocation increased in every round (median +6.8 µs), including
a second lookup whose own median was 2.9 µs. The complete final hop
improved in three rounds. Metadata came first in 13 of 96 groups vs
29 of 96 on ordinary reception. These separate medians do not add.

Test the existing route lookup and wait descriptor reuse options
together. Keep ordinary reception as the concurrent control and reverse
stack order each round. The fast arm selects only /output on the sink,
sets AGNOCAST_RMW_READY_ROUTE=1 to use the ready route directly and
AGNOCAST_RMW_REUSE_WAIT_FD=drain to reuse the signal descriptor after
draining stale notifications. Verify no second epoll lookup between
ppoll and invocation on that thread. This comparison measures the
combined configuration and cannot isolate the effect of either option.

```bash
p=$u/native-dual-history-reuse/poll-fast
bash "$e/compare-history.sh" poll-fast dual reuse-fast-trace
for mode in control buffered; do
  python3 "$e/compare-history.py" "$p/$mode" --double --dual --fast > "$e/poll-fast-$mode.csv"
done
python3 "$e/receiver.py" "$p/buffered" --fast > "$e/poll-fast.csv"
```

All 24 follow-up launches verified 2,496 output groups and 6,240 input
views. Minimum host MemAvailable was 14,373 MiB. The fast path had
624 traced cloud acquisitions on the executor thread with no extra
epoll lookup. All six new reports and the earlier tagged receiver
reports reproduced byte for byte. No control emitted trace records.

In the traced late complete window, ordinary vs fast medians of the
six launch medians were 43.8 vs 23.6 µs from poll return to sink and
104.5 vs 81.4 µs from output publish start to sink. Fast saved 21.2 µs
and 20.9 µs respectively by median paired difference, winning six and
five rounds. The loan invocation to wait return span fell from 18.4
to 4.0 µs. The take itself remained near 2.6 µs. Metadata came first
in 45 of 96 ordinary groups vs 2 of 96 fast groups. Check metadata
age separately before interpreting the new order as a benefit.

Untraced shared-view median / p95 was 1.228 / 1.402 ms ordinary vs
1.202 / 1.492 ms fast. Private-ready age was 1.264 / 1.431 ms vs
1.234 / 1.540 ms. Both medians improved in four rounds, both p95s
in two. The paired shared-view median change was only −5 µs.
Graph CPU time rose in all six pairs (median 3.057 vs 3.152 s).
This second series has its own ordinary control. Do not use the
first series' native times to calculate a fast/native ratio.
Keep ordinary reception as default. The next useful measurement
is paired cloud and metadata completion plus CPU per receiver thread
to see whether the shorter handoff shifts work to the other callback.

## 2026-12-12 — Measure both outputs and receiver CPU at 20 Hz

The receiver handles /output and /output_info serially. Does earlier
cloud delivery translate to earlier availability of the pair? Keep
the ordinary and fast configurations and six rounds from poll-fast.
Add a timestamp at metadata callback entry. For each group join by
header stamp, then take the later of private-copy completion and
metadata entry. This measures availability of both inputs to an
application that needs an owned cloud. A shared view may already
have expired when metadata arrives. Compute percentiles after joining.

Measure CPU from before signaling sink readiness until the stream
and stamp list have arrived. Sample process and executor-thread clocks
at these boundaries. Their difference covers all background threads.
For the diagnostic runs join Linux thread IDs in the tagged trace to
/proc/self/task per-thread scheduler runtimes. A zero cloud worker
value on fast means the executor acquired the cloud itself. The
executor figure includes the verifier's work. Per-launch CPU values
cover all 104 groups even in rows reporting a subset of latencies.

Use the previous tagged libraries and Docker wrapper, sequentially.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
u=build/dispatch/universe
p=$u/native-dual-history-reuse/completion
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" --dual-history --reuse --completion
experiments/buffer/run-lyrical.sh bash "$e/build-receiver.sh" completion
bash "$e/compare-history.sh" completion dual reuse-completion-trace
python3 "$e/completion.py" "$p" > "$e/completion.csv"
python3 "$e/receiver.py" "$p/buffered" --fast > "$e/completion-stages.csv"
```

All 24 launches passed, including 2,496 outputs and 6,240 input
views. Minimum host MemAvailable was 14,778 MiB. Of 96 late complete
groups per untraced arm, metadata arrived first 40 times on ordinary
and four on fast. The corresponding traced counts were 20 and three.
Use untraced ordering for the workload and the traces to attribute
thread roles. Pooled median / p95 ages in ms were as follows.

| Receiver | Private copy | Metadata | Both inputs |
|---|---|---|---|
| Ordinary | 1.342 / 1.721 | 1.646 / 2.100 | 1.663 / 2.100 |
| Fast | 1.332 / 1.654 | 1.750 / 2.100 | 1.750 / 2.100 |

Median receiver CPU per stream was 79.97 vs 81.06 ms. The executor
used 51.23 vs 54.13 ms. Traced ordinary cloud and metadata workers
used 4.10 and 3.62 ms respectively. The fast executor took the cloud
itself and the metadata worker used 3.97 ms. This shift cannot account
for the entire previous whole-graph CPU difference. The measurements
cover different scopes and runs.

The cloud callback compares every point against the expected transformed
input. When the cloud arrives first the single executor cannot deliver
metadata until those checks finish. To isolate this effect, use a second
binary that always performs the point checks on the validated private
copy. Compare immediate checking with checking after the second input
arrives, without stage probes. Both variants still compare bytes with
the shared view, check ownership and release that view within the cloud
callback. Fail before overwriting an unverified private buffer. This is
a single-pair fixture, not a general synchronizer. Reverse receiver
order each round and run deferred first in rounds 2, 3 and 6.

```bash
p=$u/native-dual-history-reuse/paired-checks
experiments/buffer/run-lyrical.sh python3 "$e/build-sink.py" --dual-history --reuse --completion --paired
bash "$e/compare-history.sh" paired-checks dual reuse-pair-trace
python3 "$e/completion.py" "$p" --paired > "$e/paired-checks.csv"
```

The follow-up verified another 2,496 outputs and 6,240 input views
across 24 launches. Minimum host MemAvailable was 14,340 MiB.
The three reports regenerated byte for byte. In the first series all
1,248 traced callback orders agreed with the successful take sequence.

Late complete groups, 96 per row. Both-input ages are median / p95.
The final column restricts the median wait after private copy to
groups where the cloud arrived first.

| Receiver | Checks | Metadata first | Both inputs ms | Cloud-first wait µs |
|---|---|---:|---|---:|
| Ordinary | Immediate | 38 | 1.592 / 2.148 | 418.9 |
| Ordinary | Deferred | 44 | 1.290 / 1.593 | 40.1 |
| Fast | Immediate | 3 | 1.697 / 2.005 | 426.2 |
| Fast | Deferred | 14 | 1.330 / 1.582 | 41.8 |

Deferral reduced median and p95 pair ages in all six rounds per
receiver. The paired median reductions for cloud-first waiting were
378 and 382 µs. Point verification still runs after both inputs arrive.
Median paired process CPU increased by 2.7 and 3.0 ms per stream.
This is earlier input availability, not a reduction in total work.
The order-sensitive penalty mostly comes from serial verification.
Do not attribute it to middleware latency or subtract it from the
earlier cloud-only timestamps, which precede verification. Retain
ordinary reception by default. A follow-up on scheduling should time
completion of useful work after the join as well as both inputs, and
compare executor configurations under the same application workload.

## 2026-12-12 — Separate input availability from work completion across executors

Keep ordinary standalone reception, the CIE synchronizer, three crop
nodes and 20 Hz source from paired-checks. Change only the output
receiver. Build a single private executable from the generated
completion-pair verifier. Run a single-threaded executor, a two-worker
MultiThreadedExecutor and standalone CallbackIsolatedExecutor in all
six launch orders. For each order measure immediate and deferred point
checks. Run deferred first in rounds 2, 3 and 6. Leave affinity and
scheduling policy at their defaults. No per-event preload probes.

Assign cloud and metadata to separate mutually exclusive callback
groups. Add just these two groups to each executor. Use spin on a
worker thread in all three cases. The controlling thread waits for the
two counts and joins the executor after shutdown. Immediate checks use
separate callback state. Deferred checks serialize only the join and
point validation and protect the reusable payload from overwrite.
A single pending pair is sufficient for this fixture. Fail on an
unverified previous copy. Record each callback's Linux thread ID.

The first link failed to resolve libthread_configurator and CIE message
dependencies. Add their Release library paths to the linker's
rpath-link. Unmodified CIE then requested KeepAll for its thread
announcement and the standalone RMW rejected publisher creation.
Link the existing synchronizer's cie_benchmark_qos.cpp.o to give
only that announcement KeepLast(16). Verify the announcement count
for every run. This is a benchmark compatibility override. It does
not qualify stock CIE with unrestricted KeepAll.

Use the previously generated completion-pair fixture and launch file,
the standalone Release CIE overlay, the colcon build objects and the
same sequential Docker runner as above.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
u=build/dispatch/universe
p=$u/native-dual-history-reuse/executor-pairs
experiments/buffer/run-lyrical.sh python3 "$e/build-executors.py"
bash "$e/compare-history.sh" executor-pairs dual reuse-executor-trace
python3 "$e/executors.py" "$p" > "$e/executors.csv"
```

For each stamp, both inputs are available at the later of private copy
completion and metadata callback entry. Work finishes at the later of
the last point check and metadata storage. This measures the fixture's
two tasks, excluding loan cleanup and the final offline comparison of
metadata offsets. Callback CPU sums scheduler runtimes of distinct
threads that handled either input, including their wait and dispatch
work. Process CPU includes other sink threads. Both cover 104 groups.

All 36 timed launches verified 3,744 outputs and 9,360 input views.
Minimum host MemAvailable was 14,394 MiB during runs and 14,841 MiB
during the final build. The executor report regenerated byte for byte.
The earlier paired-checks report also reproduced. The initial analyzer
incorrectly assumed point checks always preceded later metadata on one
thread. In deferred mode metadata itself can trigger the point checks.
Check that the copy has completed in that case and that deferred
validation always finishes after metadata storage.

Late complete groups (indices 72–103), pooled median / p95 in ms
over 96 samples per row. CPU is median sink process time per launch.

| Checks | Executor | Both available | Work done | CPU ms |
|---|---|---|---|---:|
| Immediate | Single | 1.727 / 2.034 | 1.734 / 2.036 | 77.2 |
| Immediate | Two workers | 1.297 / 1.571 | 1.716 / 1.988 | 86.7 |
| Immediate | Standalone CIE | 1.245 / 1.473 | 1.644 / 1.879 | 95.8 |
| Deferred | Single | 1.268 / 1.457 | 1.654 / 1.842 | 78.3 |
| Deferred | Two workers | 1.278 / 1.558 | 1.691 / 1.975 | 83.5 |
| Deferred | Standalone CIE | 1.291 / 1.647 | 1.722 / 2.052 | 96.4 |

With immediate checks, metadata entered during copying in 0, 48
and 59 of 96 groups for single, two and CIE. Both parallel executors
improved median availability in all six paired rounds. CIE finished
earlier than single in all six (median paired saving 44.8 µs), two
workers in only two. With deferred checks single finished earlier than
CIE in all six (median paired saving 53.7 µs). CIE process CPU exceeded
single in all 12 comparisons. Distinct CIE callback threads were
confirmed in each launch.

Across all complete groups after the first four outputs (300 per row),
completion medians ranged from 2.035 to 2.067 ms, p95 from 2.959 to
3.102 ms. Do not generalize the late advantage to the whole stream.
For this receiver, single with deferred checks provides comparable
completion to immediate CIE at less CPU cost. CIE remains useful for
independent callbacks that must run during other work. This comparison
uses one laptop and synthetic processing, with no real-time priorities
or CPU pinning. It does not establish a universal executor ranking.

## 2026-12-12 — Wake only wait sets watching the admitted subscription

Test whether the ordinary RMW broadcast wakes unrelated executor
threads. Build a private Release variant across the entire graph.
Use the preceding executors fixture with ordinary reception, no
direct-poll configuration and no application changes. Compare CIE
with immediate checks and single with deferred checks separately
against their unchanged counterparts. The upstream graph includes a
CIE synchronizer in both cases. Reverse library order each round.

The selective patch places a condition variable on each wait set.
Register non-polling waits under the context mutex, before sleeping.
The registration borrows subscription pointers only until the wait
returns or unwinds, before readiness filtering can modify the array.
An ordinary successful admission scans the blocked sets while holding
the same mutex, notifying every set that contains that reader. RPC,
rejections, deadline-enabled admissions and general notifications
remain broad. Keep existing direct descriptor signaling. This avoids
new per-message allocations but introduces a linear search under the
context mutex. The private Context layout changes, so rebuild the
whole candidate library. Compare the saved baseline sources with
src/rmw_agnocast first. Use the previous build-pending baseline and
executors fixture, stripped Lyrical root and Docker runtime wrapper.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
d=build/dispatch/pending
p=build/dispatch/universe/native-dual-history-reuse/selective
for f in src/rmw_agnocast/*.{cpp,hpp}; do cmp "$f" "$d/baseline/${f##*/}"; done
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" --selective
BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" selective
bash "$e/selective.sh"
python3 "$e/executors.py" "$p" --selective > "$e/selective.csv"
experiments/buffer/run-lyrical.sh python3 "$e/build-waiters.py" --selective
for arm in baseline selective; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" "$arm" waiters
done
```

The candidate passed topic event, coalescing, unread teardown,
overflow, typed take and deadline checks. Both direct routes with
three descriptor policies each passed timeout, simultaneous guard and
data, independent take, burst ordering, RPC, deadline and shutdown.

All 24 graph launches verified 2,496 output groups and 6,240 input
views. Minimum host MemAvailable was 14,665 MiB during graph runs
and 14,356 MiB across builds. The new CSV and the earlier executor
matrix reproduced byte for byte.

Late complete groups, median / p95 in ms pooled over 96 samples per
row. CPU is the median sink process time per 104-group launch.

| Receiver and work | Library | Both inputs | Work done | CPU ms |
|---|---|---|---|---:|
| CIE immediate | Baseline | 1.347 / 1.650 | 1.744 / 2.048 | 98.7 |
| CIE immediate | Selective | 1.268 / 1.527 | 1.662 / 1.960 | 97.1 |
| Single deferred | Baseline | 1.360 / 1.751 | 1.746 / 2.149 | 77.9 |
| Single deferred | Selective | 1.322 / 1.659 | 1.709 / 2.048 | 77.3 |

With CIE the paired late median completion time fell in four of six
rounds (median difference −89 µs) and CPU fell in five (−4.9 ms).
Across all complete groups after four outputs the completion median
fell in only three rounds (−13 µs). For single the late completion
median fell in three rounds (+8 µs median difference), and the longer
window improved in four (−72 µs). Each graph includes multiple RMW
processes, so these results do not isolate the final hop.

The separate waiter probe intercepts pthread_cond_wait on the three
test threads. Two independent wait sets block on the same reader and
a third on an idle reader. Both interested waits must report ready
before a single take. Empty the queue and check for duplicates each
time. Repeat the last two commands above in reverse then original
order. All three runs per library delivered 64 samples, passed 128
matching waits and released all three waiters on shutdown. The idle
thread returned from the condition variable 66 times on baseline
and twice on selective in every run, including shutdown. The probe
does not attribute the two residual returns.

Keep this as an experimental patch. The wakeup reduction is repeatable,
but latency evidence is mixed. Before promotion, measure the cost of
scanning larger overlapping wait sets and stress concurrent teardown,
timeouts and mixed descriptor waits. The current private variant also
checks readiness twice before blocking. No new production policy or
executor requirement follows from this run.

## 2026-12-12 — How many wait sets share the active reader?

Compare the current context broadcast with three private variants.
Selective signals each interested wait individually. Grouped shares a
condition variable among blocked waits with identical ordered reader
lists. Unlocked keeps the last matching condition variable alive and
broadcasts to it after releasing the context mutex. Earlier groups
still wake under the mutex. This variant also moves allocation into
the exception boundary in rmw_wait. All variants keep direct polling.

Reuse the previous baseline and selective libraries, poll_check build
and bounded Docker runner. Each timing directory must be new.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
d=build/dispatch/pending
experiments/buffer/run-lyrical.sh python3 "$e/build-waiters.py" --scale
for arm in grouped unlocked; do
  experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" "--$arm"
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" "$arm"
done
for arm in baseline selective grouped unlocked; do
  for reuse in 0 1 drain; do
    BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped env AGNOCAST_RMW_REUSE_WAIT_FD=$reuse bash "$e/check-pending.sh" "$arm" scale stress
  done
done
bash "$e/scale-waits.sh"
bash "$e/scale-waits.sh" grouped
bash "$e/scale-waits.sh" unlocked
python3 "$e/scale-waits.py" "$d/scale-results" > "$e/scale-waits.csv"
python3 "$e/scale-waits.py" "$d/grouped-results" > "$e/replicate.csv"
python3 "$e/scale-waits.py" "$d/grouped-results" --grouped > "$e/grouped.csv"
python3 "$e/scale-waits.py" "$d/unlocked-results" --unlocked > "$e/unlocked.csv"
```

The O3 probe times an Int32 publish through the first and last matching
rmw_wait returns in one context. Interested threads share one reader.
Check one ordered take and an empty second take after all have returned.
Allow 2 ms for reentry without requiring proof of sleep. Each cell uses
eight warmups and 96 measured publishes. Process CPU includes publication,
synchronization and take. Idle CPU sums just the unrelated wait threads.
Each CSV reports medians of six launch statistics, paired differences
and counts of lower measurements. The second batch repeats selective
alongside grouped in all six orders. The third adds width eight with
different ordered idle lists to separate overlap from identical lists.

All 42 launches completed (912 cells, 87,552 measured publishes).
Minimum observed available host memory was 14,629 MiB. With 32 sets
of 16 readers and one match, selective reduced median wait latency
from 51.6 to 29.3 µs and CPU from 40.3 to 6.0 ms. The replicate gave
54.5 to 27.9 µs and 37.9 to 6.3 ms. With all 32 matching, the second
batch took 62.5 µs to wake the last waiter on baseline, 153.9 µs on
selective and 145.5 µs on grouped.

Third batch, 32 wait sets. Each pair shows baseline → unlocked.

| Readers per set | Matches | Last median µs | Last p95 µs | Process CPU ms |
|---|---:|---:|---:|---:|
| 16 | 1 | 53.8 → 28.1 | 70.3 → 57.1 | 33.6 → 6.6 |
| 16 | 16 | 60.9 → 63.3 | 77.8 → 92.1 | 64.0 → 59.5 |
| 16 | 32 | 62.3 → 90.5 | 83.5 → 115.3 | 103.8 → 130.1 |
| 8 | 32 | 57.8 → 116.1 | 76.3 → 159.3 | 95.8 → 115.2 |

Both new libraries passed check-pending including guards, burst,
deadline, RPC and shutdown. Across 12 stress runs a mixed descriptor
wait and an ordinary wait both saw each of 3,072 samples. Four other
threads completed 24,576 temporary wait sets with zero or 300 µs
timeouts. Churn overlapped 242–246 publishes per run. Shutdown released
both workers in every run. Each owner destroyed its set after returning
from wait. Concurrent destruction of a handle still in use was excluded.

Keep the production broadcast. Even with the final notification outside
the lock, all six pairs regressed at full overlap for each width at 16
and 32 sets. The probe measures readiness on a shared reader, separate
from callback entry, copy completion and end-to-end Universe latency.
Next isolate the linear removal scan under the mutex with constant-time
unlinking before considering more elaborate routing.

## 2026-12-12 — Remove a blocked wait in constant time

The previous candidate scans the blocked list for every departing
waiter while holding the context mutex. When all N waits match, removing
them can visit O(N²) links. The private unlink patch records the address
of the incoming link on each registration. Insertion and removal repair
the successor's incoming pointer under the same mutex. This keeps the
stack registration valid even when its predecessor returns first.
Group lookup at registration and the admission scan are unchanged.

Reuse the previous stripped Docker setup, scale probe and baseline and
unlocked libraries. Check the baseline sources against the working tree.
The script requires a fresh unlink-results directory.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
d=build/dispatch/pending
for f in src/rmw_agnocast/*.{hpp,cpp}; do cmp "$f" "$d/baseline/${f##*/}"; done
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" --unlink
BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" unlink
for reuse in 0 1 drain; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped env AGNOCAST_RMW_REUSE_WAIT_FD=$reuse bash "$e/check-pending.sh" unlink scale stress
done
bash "$e/scale-waits.sh" unlink
python3 "$e/scale-waits.py" "$d/unlink-results" --unlink > "$e/unlink.csv"
python3 "$e/scale-waits.py" "$d/unlink-results" --unlink --reference unlocked > "$e/unlink-vs-unlocked.csv"
for arm in baseline unlocked unlink; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" "$arm" waiters
done
```

All 18 launches passed, covering 26 cases each and 44,928 measured
publishes. Minimum observed available host memory was 14,869 MiB.
For 32 wait sets the median time in µs from publish to the last
matching wait's return was as follows (median of six launch medians).

| Readers | Matches | Production | Previous | Constant-time removal | Production / new p95 |
|---|---:|---:|---:|---:|---:|
| 16 | 1 | 60.8 | 43.6 | 25.5 | 77.7 / 45.8 |
| 16 | 16 | 59.9 | 62.6 | 47.3 | 78.1 / 59.6 |
| 16 | 32 | 63.5 | 90.2 | 72.6 | 82.9 / 90.4 |
| 8, varied | 32 | 58.8 | 117.3 | 107.3 | 78.7 / 149.9 |

At 32 sets with 16 or 32 matches, removal improved the last median
over unlocked in all six rounds for all three widths. With only one
match the change relative to unlocked varied by width. With full
overlap production won every round at every width. For varied lists
the first median was already 63.4 µs versus 29.1 on production.
The previous candidate took 64.4 µs to the first return. Removal alone
cannot account for this gap. Test signaling every matching group after
releasing the context mutex, retaining the condition variables until
signaled. Keep the production broadcast while evaluating this.

The new library passed topic, deadline and all six direct route and
descriptor combinations. Three stress runs observed both matching
waits for each of 768 samples, 6,144 temporary wait-set cycles and six
shutdown releases. The interposed probe saw 66 idle returns on baseline
and two on each candidate including shutdown. These are same-context
readiness measurements. No application latency or native Agnocast ratio
was measured. The updated analyzer reproduced all four previous CSVs
byte for byte.

## 2026-12-12 — Signal matching groups after unlocking

Compare production, constant-time removal (unlink) and the same code
with all matching condition variables collected under the context
mutex and signaled after unlocking (batch). The previous algorithm
signaled all but the last group while holding the mutex. With varied
reader lists this could delay even the first return.

Hold a shared reference for the first group and reuse a thread-local
vector for additional groups. Copy no wait-set pointers out of the
critical section. A group that cannot be appended on allocation failure
is signaled immediately under lock so an admitted sample still wakes
waiters. The fallback was not fault-injected. The scratch vector assumes
collection through notification cannot reenter on the notifying thread.
Direct descriptor signaling remains separate.

Reuse the previous Docker root, stripped runtime, checked baseline,
unlink library and scale probe. Start with no batch-results directory.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
d=build/dispatch/pending
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" --batch
BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" batch
for reuse in 0 1 drain; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped env AGNOCAST_RMW_REUSE_WAIT_FD=$reuse bash "$e/check-pending.sh" batch scale stress
done
bash "$e/scale-waits.sh" batch
python3 "$e/scale-waits.py" "$d/batch-results" --batch > "$e/batch.csv"
python3 "$e/scale-waits.py" "$d/batch-results" --batch --reference unlink > "$e/batch-vs-unlink.csv"
experiments/buffer/run-lyrical.sh python3 "$e/build-waiters.py" --lifetime
for test in lifetime waiters; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" batch "$test"
done
```

All 18 launches passed (44,928 measured publishes). Minimum observed
available host memory was 14,820 MiB. Values below are medians of six
launch statistics in µs for 32 wait sets. The previous column uses the
unlink library from this same run.

| Readers | Matches | Production last | Previous last | Batch last | Production / batch last p95 |
|---|---:|---:|---:|---:|---:|
| 16 | 1 | 55.6 | 28.7 | 30.4 | 71.2 / 58.1 |
| 16 | 16 | 60.5 | 44.8 | 45.9 | 82.9 / 60.2 |
| 16 | 32 | 63.7 | 69.2 | 68.8 | 80.0 / 85.2 |
| 8, varied | 16 | 54.7 | 58.4 | 44.5 | 75.0 / 59.3 |
| 8, varied | 32 | 58.1 | 108.5 | 70.5 | 76.6 / 82.5 |

With varied lists and all 32 matching, the first median fell from
64.9 to 23.8 µs (production 28.4). Batch beat unlink for both first
and last medians in every pair. Production still won the last median
in all six. Equal lists already needed only one notification so the
change there is less conclusive. With 16 readers and one match,
process CPU over 96 publishes was 34.4 ms on production and 6.4 ms
on batch. At full overlap those figures were 104.9 and 112.7 ms.

Topic, deadline and six direct route and descriptor combinations
passed. Across three stress runs both workers saw all 768 samples
during 6,144 temporary wait cycles. The interposed probe counted two
idle returns including shutdown. The separate lifetime probe calls
the private collection helper with four real blocked waits, lets all
four time out and destroy their sets, then signals. In four rounds,
all 12 selected condition variables survived teardown and expired
after the batch. All four unrelated ones expired before signaling.
The analyzer reproduced all six prior CSVs byte for byte.

Keep the change experimental. Full overlap still costs time, while
partial overlap benefits at 16 and 32 wait sets. Measure the frequency
of these shapes in Universe before optimizing for the synthetic worst
case. This test measures readiness only.

## 2026-12-12 — Verify notification lifetime and replay three LiDARs

The batch prototype shared its overflow vector between all notifications
on a thread. A nested batch could signal or clear another batch's entries.
No such failure was observed. Remove that assumption in the private
owned variant. Keep the first shared reference inline and store any
additional groups in a vector owned by this notification. Growth may
allocate under the mutex. Allocation failure wakes that group immediately
under lock. The admission queue and descriptor path remain unchanged.

Use the previous bounded Docker runtime, stripped ROS overlay, poll
probes and native and standalone O3 fixtures. Check baseline source
identity first. Rebuild all private RMW objects for each layout.
Use fresh output directories for timed and diagnostic launches.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
d=build/dispatch/pending
p=build/dispatch/universe/native-dual-history-reuse
for f in src/rmw_agnocast/*.{cpp,hpp}; do cmp "$f" "$d/baseline/${f##*/}"; done
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" --owned
for mode in fault address thread; do
  experiments/buffer/run-lyrical.sh python3 "$e/wait-safety.py" "$mode"
done
experiments/buffer/run-lyrical.sh python3 "$e/build-waiters.py" --owned-lifetime
for test in "" waiters lifetime lifetime lifetime; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" owned "$test"
done
for reuse in 0 1 drain; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped env AGNOCAST_RMW_REUSE_WAIT_FD=$reuse bash "$e/check-pending.sh" owned scale stress
done
bash "$e/compare-history.sh" owned dual reuse-owned
python3 "$e/compare-history.py" "$p/owned" --owned --dual --double > "$e/owned-history.csv"
python3 "$e/executors.py" "$p/owned" --owned > "$e/owned-executors.csv"
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" --shapes
bash "$e/selective.sh" owned-shapes shapes
python3 "$e/shapes.py" "$p/owned-shapes/control/double-shapes-1.log" > "$e/shapes.csv"
```

The sanitizer harness compiles the actual context.cpp wait, shutdown
and registration code with synthetic reader predicates, excluding the
native allocator, transport, RPC, events and direct descriptors. The
Lyrical root lacked Clang sanitizer runtimes. GCC 15 supplied both.
TSan encountered startup address conflicts in Docker. Link non-PIE and
retry only that startup error with ASLR enabled. Both ASan and TSan
completed 32,000 wait cycles each with eight waiters, three concurrent
writers, four seeded schedules and a separate eight-waiter shutdown.
Neither reported a finding. The Clang fault run wrapped operator new
only during collection, forced all seven overflow additions to fail
and verified eight successful wakes without a subsequent publication.

Live checks passed the topic, deadline, guard, RPC and six direct
route configurations. Three mixed-wait runs delivered 768 samples
to both waits during 6,144 temporary wait-set cycles. The interposed
probe saw two unrelated returns including shutdown. In three live
churn launches, two publishers and a guard thread ran while 192
subscriptions joined and left. All 768 checked takes had increasing
values on the expected topic. The lifetime probe destroyed 48 wait
sets before signaling and retained only the 36 selected targets.
No test destroyed a handle during its own wait. These checks do not
prove race freedom or a bound on runtime allocation latency.

### Three-LiDAR replay

Rotate all six launch orders at 20 Hz for the fast sources. Compare
native with bundled CIE against two standalone CIE runs that differ
only by the mapped RMW. Native uses its own fixture and integration.
All 18 timed launches verified 1,872 groups including 936 deliberate
partial timeouts, 4,680 input views, zero synchronizer input copies,
stable private output buffers and no live retained outputs at exit.
Minimum available host memory across builds and runs was 14,553 MiB.

Complete groups, pooled median / p95 in ms from the source stamp.
The first window excludes four startup groups (300 complete samples
per arm). The late window uses groups 72–103 (96 complete per arm).

| Window | Stack | Shared view | Private copy complete |
|---|---|---:|---:|
| After four | Native | 1.632 / 3.033 | 1.679 / 3.066 |
| After four | Production | 1.712 / 2.514 | 1.757 / 2.602 |
| After four | Owned | 1.739 / 2.544 | 1.770 / 2.652 |
| Late | Native | 1.231 / 1.581 | 1.287 / 1.680 |
| Late | Production | 1.344 / 1.774 | 1.391 / 1.821 |
| Late | Owned | 1.332 / 1.665 | 1.388 / 1.715 |

After four, owned met the 1.2× native guideline for both timestamps
and both statistics in all six pairs. Late medians missed once in six.
Against production, owned improved the copy completion median in three
of six rounds after startup and four of six late. Sink process CPU fell
in five rounds (paired median −2.46 ms), but whole-launch CPU medians
were 2.305 s native, 3.503 s production and 3.524 s owned. These include
startup and different native launch machinery.

One separate diagnostic launch counted non-polling registrations under
the mutex. Across five processes no context exceeded two blocked sets
at collection. Of 729 reader admissions, 128 matched no blocked set,
534 matched some, 67 matched all and none matched multiple groups.
General notifications did match multiple groups 283 times. These are
snapshots of sleeping registrations, not a census of subscribers.
The measured graph provides little incentive to add this complexity.
Keep production unchanged and retain the candidate for graphs with
many independently blocked waits in one context.

## 2026-12-12 — Attribute three-LiDAR CPU and update only changed graph leases

Whole-launch shell CPU includes overlay setup, launch supervision,
discovery and shutdown. To bound the actual streaming cost, rerun
the previous O3 three-LiDAR comparison at 20 Hz with native bundled
CIE, production standalone CIE and one private RMW starting from
production. No selective wakeup patches are applied.

The first observer pilot saw a forked child under the parent's old
executable name and rejected the duplicate process. Discard the pilot.
In a fresh private PID namespace follow the five direct children of
ros2 launch. Sample Linux process CPU clocks and per-thread schedstat
about every 100 ms. Match the nearest snapshots to source stamps 4
and 100 (zero based), each within 100 ms, then normalize by the actual
elapsed seconds. Before includes startup and four warmup groups.
Tail stops at the last observed sample, so it misses final teardown.
Only threads present at both boundaries contribute thread deltas.
The process clocks include exited workers. Thread IDs alone do not
identify callback functions. Record the main thread, sum of other
persistent workers and the busiest worker per process for each phase.

The production GraphWatch calls endpoint_snapshot on every batch
of lease notifications or listener registrations. It opens, locks,
reads and parses the entire directory each time. During startup
many nodes simultaneously create leases. Test a watcher-local map
keyed by lease filename, seeded with a full scan. On a dirty filename
check the current file and lease lock even after delete or close.
A process may have died or the name may have been reused. Rebuild
after queue overflow, previous failure or missed changes with no
listeners. Keep synchronous graph queries on their original inventory.
The candidate still compares listeners with all peers. Its extra
memory scales with the number of peers per observing node.

Use the same baseline, native and standalone fixtures and Docker
runtime as the previous replay. Start with fresh cpu-window and watch
output directories. Run one container at a time.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
d=build/dispatch/pending
p=build/dispatch/universe/native-dual-history-reuse
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" --watch
BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" watch
for reuse in 0 1 drain; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped env AGNOCAST_RMW_REUSE_WAIT_FD=$reuse bash "$e/check-pending.sh" watch scale stress
done
bash "$e/compare-history.sh" cpu-window dual reuse-profile
python3 "$e/cpu-report.py" "$p/cpu-window" > "$e/cpu-window.csv"
python3 "$e/compare-history.py" "$p/cpu-window" --dual --double --watch > /dev/null
bash "$e/compare-history.sh" watch dual reuse-watch
python3 "$e/compare-history.py" "$p/watch" --dual --double --watch > "$e/watch-history.csv"
python3 "$e/executors.py" "$p/watch" --watch > "$e/watch-executors.csv"
experiments/buffer/run-lyrical.sh python3 "$e/check-watch-index.py"
BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" watch matches
bash "$e/setup-cpu.sh"
```

Median CPU from six profiled launches per stack, ms. The active rows
give CPU milliseconds per second of elapsed time. Totals use per-run
sums before taking the median.

| Measurement | Native | Production | Incremental |
|---|---:|---:|---:|
| Before active window | 1108.9 | 1499.9 | 1156.0 |
| Persistent workers excluding main, before | 67.3 | 422.2 | 80.3 |
| Active TF | 0.1 | 1.5 | 1.5 |
| Active source | 17.8 | 28.5 | 28.9 |
| Active crop | 16.9 | 22.9 | 23.4 |
| Active synchronizer | 20.1 | 13.1 | 12.4 |
| Active sink | 19.4 | 12.2 | 12.0 |
| Active total | 74.4 | 78.2 | 78.4 |
| Observed tail | 49.5 | 137.7 | 70.1 |

The source's main thread accounted for 130.9 ms on production versus
84.7 ms native during the active window. In the crop container the
extra work was concentrated on other threads (33.9 vs 0.1 ms).
Synchronizer and sink workers offset much of that difference.
This is a whole-stack comparison with different source and sink
implementations. It cannot attribute every difference to transport.

The CPU observer itself used CPU in the launch process tree. Its
native control uses the private native stage build with markers off.
Use the independent unprofiled runs for launch CPU and latency.
Both matrices ran all six possible orders. Whole-launch shell CPU
medians were 2.313 s native, 3.5135 s production, 3.069 s incremental.
The watcher reduced CPU in six of six pairs, with a median paired
saving of 0.4305 s. The primary saving is outside active processing.

The setup-only control stops each launcher before ros2 launch. It
measures sourcing, RMW selection, package resolution and dependency
checks. In three rotated runs the medians were 0.499, 0.812 and
0.813 CPU s respectively. The benchmark wrappers themselves therefore
explain part of the remaining difference. The separate controls and
incomplete tail samples cannot account for every millisecond.

Unprofiled complete-group ages, pooled median / p95 in ms. The first
window has 300 samples per arm, the late window 96.

| Window | Stack | Shared view | Copy complete |
|---|---|---:|---:|
| After four | Native | 1.578 / 2.629 | 1.617 / 2.678 |
| After four | Production | 1.635 / 2.391 | 1.672 / 2.436 |
| After four | Incremental | 1.634 / 2.500 | 1.682 / 2.565 |
| Late | Native | 1.203 / 1.450 | 1.248 / 1.530 |
| Late | Production | 1.312 / 1.619 | 1.364 / 1.674 |
| Late | Incremental | 1.277 / 1.596 | 1.315 / 1.644 |

After four groups the candidate met the native 1.2× milestone in
all six rounds on both timestamps at median and p95. In the late
window the copy p95 missed twice and the view p95 once. Against
production the candidate had a higher copy p95 in five of six
rounds after warmup. Repeat with alternating order to check that
observation. The paired report uses per-launch statistics, distinct
from the pooled statistics above.

```bash
bash "$e/compare-history.sh" watch-repeat dual reuse-watch-pairs
python3 "$e/executors.py" "$p/watch-repeat" --watch > "$e/watch-repeat.csv"
python3 "$e/watch-pairs.py" "$p" > "$e/watch-pairs.csv"
```

The watcher passed topic, deadline, guard and RPC checks for both
routes with all three descriptor policies and three mixed-wait stress
runs. Graph counts survived peer removal, kill and restart. The live
callback test observed 146 changes in each direction including peers
already present at registration, burst joins and removals and an
unclean exit. The private index test injected an overflow event,
replaced a filename before processing its delete, and closed a lease
without unlinking it. The QoS contract probe also passed. This is a
focused regression, not exhaustive graph conformance.

In the repeat the whole-launch CPU median dropped from 3.5885 to
3.1225 s, lower in all six pairs (paired median −0.4195 s). After
warmup, paired copy p95 changed by +38 µs with three wins, versus
+162 µs with one win initially. Late copy p95 was lower in four
pairs in each replay. CPU savings reproduced, but the apparent tail
penalty was less consistent. No claim of improved steady throughput
or latency follows. Keep the patch private pending broader graph
review, especially listener churn and the cost of per-node indexes.

All 48 accepted launches verified 4,992 groups, including 2,496
intentional partial timeouts, and 12,480 synchronizer input views.
Minimum host MemAvailable was 14,204 MiB. The CPU and latency reports
regenerated identically, as did the previous owned comparison.

## 2026-12-12 — Review incremental graph consistency before promotion

Do not promote watch.patch. A match callback can stall the graph
worker while legitimate lease updates accumulate. The candidate
delivered intermediate peer lists after each 4096-byte inotify read.
A listener added during that pause could see a writer which had
already left. A requested deadline could be disarmed because a
writer's creation had not reached the first read. Catching up the
index later does not undo a reported match or rearm a timer.

The private test links the actual watcher, lease, event and deadline
code. It holds the watcher inside a callback, creates unrelated node
leases, removes a writer, announces another writer, records a deadline
sample and adds a new listener for the departed writer. Release the
watcher only after measuring the queued bytes. An end marker confirms
processing before checking the result. The test calls Deadline::sample
directly and bypasses executor scheduling and payload transport.

With 240 bytes queued both libraries passed. With 9,792 bytes queued,
production reported zero phantom matches and a missed deadline in
all three runs. The original incremental watcher reported one phantom
match and no missed deadline in all three runs even though the final
peer set was correct. Ordinary graph tests missed this distinction.

Try bounded.patch over watch.patch. Select listeners before reading
the queue. Retry interrupted inotify reads. If there is insufficient
room left for the largest Linux inotify record, invalidate the delta
and rebuild from the directory. This conservative check bounds work
per iteration relative to draining an indefinitely busy queue. All
three backlog trials and the small control passed. The private index
probe, both directions of the 146-change match test, process death,
QoS, guard, deadline and RPC checks also passed.

Reuse the previous baseline and watch libraries, O3 fixtures and
bounded Docker runner. The reproduction for watch should return 1.
Run the bounded comparison in a fresh directory.

```bash
set -eo pipefail
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
export DISPATCH_RUNNER=build/dispatch/runtime.sh
e=experiments/rmw-agnocast/standalone/dispatch
p=build/dispatch/universe/native-dual-history-reuse
experiments/buffer/run-lyrical.sh python3 "$e/build-pending.py" --bounded
experiments/buffer/run-lyrical.sh python3 "$e/check-watch-index.py" bounded
BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/watch-review.sh" baseline bounded
BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/watch-review.sh" watch || test "$?" = 1
for test in contracts matches; do
  BUFFER_RUNTIME_ONLY=1 bash "$DISPATCH_RUNNER" --stripped bash "$e/check-pending.sh" bounded "$test"
done
bash "$e/compare-history.sh" bounded dual reuse-bounded-pairs
python3 "$e/executors.py" "$p/bounded" --bounded > "$e/bounded.csv"
python3 "$e/watch-pairs.py" "$p" bounded > "$e/bounded-pairs.csv"
experiments/buffer/run-lyrical.sh python3 "$e/check-watch-index.py" bounded --recovery
```

The last command is a negative regression test and currently exits 1.
Inject one EINTR at pread while processing the arrival of a valid
publisher. The read_record helper returns false on a short or failed
read just as it does on removal. The index erases the key, then marks
itself valid. The next listener-only update and a later unrelated lease
update both returned zero publishers. A fresh scan returned one. This
is a forced I/O fault, not an observed failure rate on laptop tmpfs.
A full-scan watcher can also miss that first read, but retries the
record on the next update. The bounded candidate can retain the wrong
answer until the affected filename changes or a rebuild occurs.

Across six alternating pairs on the three-LiDAR graph, bounded used
less whole-launch CPU every time. Medians were 3.5155 s production
and 2.922 s bounded (median paired saving 0.5725 s). All 1,248 outputs
and 3,120 input views passed. After four warmup groups, medians of
per-run complete-group copy p95 were 2.608 and 2.502 ms. Late paired
copy medians moved both ways. No native arm was rerun here. Minimum
observed available memory was 14,339 MiB.

Keep production on the full scan. Preserve both reproductions before
considering the bounded variant. Retry interrupted operations, separate
definite absence from failed inspection, and leave uncertain snapshots
invalid with an explicit retry path that also works on an idle graph.
Require recovery without touching the live writer, then compare match
and deadline transitions with production under concurrent churn.
The measured CPU benefit is mostly at launch, and does not justify
a persistent divergence between graph queries and event listeners.

## 2026-12-12 — Replay recorded traffic through concurrent Autoware branches

The earlier three-LiDAR tests controlled message geometry. Here the laptop's
sample-rosbag drives three real Universe crop components, concatenate/time
sync, Euclidean clustering and multi-object tracking while Core gyro
odometry and stop filtering run alongside them. A separate rosbag2 process
records the merged cloud and a GNSS trajectory fixture to default MCAP.
This exercises traffic and scheduling. It cannot establish driving accuracy.

Use the existing Release perception/tracker and dispatch overlays from the
Universe CPU experiment, including the production full-scan baseline and
control rclcpp. Reuse the Docker runtime copy with UID 65534 because the
login UID failed to start the graph watch. Keep the 1200 MiB container
limit and sequential host memory guard. Use the local sample bag and
sample-map-rosbag under ~/autoware_data, host NumPy, PyYAML and proj.

The gyro odometer needed logging_demo/srv/config_logger.hpp. Stage the
logging_demo 0.37.9 source from the local RCR checkout in the Bazel cache.
The demo executable also needs example_interfaces, absent in this root.
Build only the service from that package using colcon. No Bazel binaries
or compiler cache are involved. The service digest is checked at staging.

```bash
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
x=experiments/rmw-agnocast/standalone/road
b=build/road
bash "$x/stage.sh" ~/.cache/bazel/_bazel_*/*/external/logging_demo+
experiments/buffer/run-lyrical.sh bash "$x/build.sh"
OPENBLAS_NUM_THREADS=1 /usr/bin/python3 "$x/prepare.py"
bash build/dispatch/runtime.sh --stripped bash "$x/run.sh" standalone "$b/road-a" 285 fine
experiments/buffer/run-lyrical.sh bash "$x/run.sh" check "$b/road-a" 285
```

Use a new output directory for each run. Substitute coarse for fine to
change only the clustering adapter voxel size from 0.25 m to 0.5 m.
For cyclone and zenoh omit --stripped and change standalone to the mode.
Only standalone uses the CIE synchronizer. The others run the ordinary
synchronizer. Compare whole configurations, never attribute the difference
to middleware alone. Native Agnocast has no equivalent source and recorder
in this fixture. No native ratio can be inferred.

The packet adapter approximates VLP16 and VLS128 firing angles at block
resolution using Nebula calibration and sample-kit transforms. It skips
deskew, matches unique side scans within 50 ms of each top stamp, then
uses the top bag reception time for the entire triple. The input has
299 left, 299 right and 288 top scans. Only 285 triples qualify. The
remaining scans are excluded before replay. IMU and velocity use bag
reception times because sensor headers use another epoch. The fixture
rotates IMU vectors and supplies twist in an odometry envelope. A static
map transform, fixed cluster footprints and a sliding GNSS reference
stand in for pose estimation, shape estimation and planning. The largest
distance to a map vertex was 17.36 m. There is no route planner, control
loop, camera inference or physical sensor driver in this test.

Measure wall time from the source beginning to read a triple through
materialization in the Python callback. This includes file access, ROS
publication, copies and scheduling. The tracking measurement also includes
projection, voxel selection, clustering and detection conversion. CPU is
cgroup time over the replay window including source and recorder.
Check every merged width independently against the strict crop bounds,
match stage stamps, deserialize MCAP, compare cloud CRCs with the live
adapter and count nonempty reference trajectories. Missing output fails
the run even when every recorded cloud is valid.

Run the whole matrix with a fresh directory, or pass a list of cases.

```bash
bash "$x/matrix.sh" "$b/matrix"
bash "$x/matrix.sh" "$b/repeat" fine-standalone coarse-cyclone coarse-zenoh
```

The 40 ms smoke run tripped the cloud assertion. At 80 ms the short
standalone run delivered 40/40 and the following full runs used 80 ms.
Do not interpret this as a guarantee. Even at 80 ms the first coarse
Cyclone run produced two fragments of 22,602 and 133,254 points with
the same stamp and the harness aborted. The first coarse Zenoh run
delivered 285 live clouds and cluster messages, 280 tracking outputs
and recorded 283 clouds and 812 references. The first fine standalone
run recorded all 285 clouds and 825 references but returned only 230
cluster and tracking messages. The cluster subscription uses keep-last
one. Large delays coincide with the losses, but the precise source of
the delay and where each loss occurred are unresolved.

The IMU and velocity fixtures sent 848 and 868 samples during each
complete replay. Gyro odometry produced 825 fused samples and the stop
filter returned 825. Startup diagnostics reported missing inputs before
replay began. The synchronizer reported 855 input views and zero input
copies on the complete standalone runs. Python endpoints materialize
messages, so this is not a zero-copy claim for the whole graph.

Cross-run CRCs differed on frame 213 even though all successful fine
runs had identical per-frame cluster and track counts. Reassembling
the cropped input blocks explained the difference. The left and right
blocks exchanged order behind the top block. The checker now accepts
all six sensor orders while still requiring the recording to match the
live cloud byte CRC for that run.

All three failed cases passed on the unchanged repeat. This table includes
only complete runs, one per configuration. Each delivered 37,341,060
merged points, 285 tracking outputs and 285 recorded clouds plus 825
recorded references. Per-frame cluster and track counts agreed across
the three stacks at each grid size. The two grid sizes yield different
objects. Times are in milliseconds, median / p95, with CPU in seconds.

| Grid | Stack | Attempt | Cloud | Tracking | CPU |
| --- | --- | --- | --- | --- | --- |
| 0.25 m | rmw_agnocast | 2 | 15.0 / 25.1 | 70.9 / 141.1 | 26.52 |
| 0.25 m | Cyclone DDS | 1 | 28.3 / 41.9 | 86.4 / 155.5 | 29.26 |
| 0.25 m | Zenoh | 1 | 16.4 / 22.2 | 75.6 / 107.2 | 24.79 |
| 0.50 m | rmw_agnocast | 1 | 19.8 / 27.6 | 36.4 / 50.2 | 13.82 |
| 0.50 m | Cyclone DDS | 2 | 22.4 / 30.4 | 39.3 / 56.7 | 16.21 |
| 0.50 m | Zenoh | 2 | 14.2 / 18.0 | 30.5 / 40.5 | 13.11 |

Three failures in nine launches warrant repeated runs with stage-specific
queue and scheduling traces before a performance ranking. Keep the fine
case as a stress test. A successful replay alone does not establish
reliable delivery under load.

## 2026-12-12 — Compare native Agnocast on the recorded road workload

Reuse the preceding road setup and the two -O3 Universe pipeline builds.
A Python publisher cannot directly use the native C++ loan API. Build
one C++ edge fixture twice from the sync fixture's compile/link settings.
The standalone build adds the CIE include and link directories and the
existing KeepLast override for CIE thread announcements only.

```bash
experiments/buffer/run-lyrical.sh python3 "$x/build-edge.py"
bash "$x/matrix.sh" "$b/compare" fine-native fine-paired coarse-paired coarse-native
python3 "$x/compare.py" "$b/compare/fine-native" "$b/compare/fine-paired"
bash "$x/matrix.sh" "$b/reverse" fine-paired fine-native
bash "$x/matrix.sh" "$b/retry" coarse-native
python3 "$x/compare.py" "$b/retry/coarse-native" "$b/compare/coarse-paired"
```

Both arms use separate C++ source and handoff processes. The source
prepares three private clouds at each scheduled bag time. Start the
local clock immediately before publishing the first one. Stop it at
the handoff callback once the merged bytes are readable and again
after copying into a private ROS message. Neither local interval includes
the subsequent ROS republish. The Python cloud and tracker times start
earlier, before reading the triple from disk, and include the handoff.
Telemetry remains in its own Python process. These changes require a new
paired baseline instead of dividing by the previous Python-source times.

Native uses the Agnocast crop container, bundled CIE synchronizer and
bundled CIE receiver. The explicit handoff republishes to /perception/cloud
on Cyclone DDS for the downstream ROS nodes and MCAP. Native automatic
bridging is disabled. The paired run uses the production full-scan RMW,
standalone CIE synchronizer and receiver, then republishes on rmw_agnocast
in the Cyclone-stripped runtime. Both cases use the same offline cloud,
telemetry, tracking, recording and CRC checks. Downstream delays and
cgroup CPU describe those whole configurations. They cannot isolate
the cost of the local middleware.

Both 16-frame smoke tests passed. Seven full launches each produced
285 merged views from 855 shared inputs with zero synchronizer input
copies. All four native runs released all 855 input owners. Five runs
passed every downstream check. The first native coarse run missed
zero-based frame 32 in MCAP only. In the reversed native fine run the
live adapter missed frame 46 and MCAP missed frame 111. Both losses
were downstream of the measured native receiver. Their cause remains
open. The checker reports both sets of missing frames and exits with
failure. It never substitutes a partial recording for a complete run.

Complete pairs below use the first fine pair and the coarse native
retry with the original paired coarse run. Each pair matched all
285 per-frame widths, detection and track counts and verified MCAP
payloads and 825 references. Values are median / p95 in milliseconds.

| Grid | Stage | Native | RMW | RMW / native |
| --- | --- | --- | --- | --- |
| Fine | View | 2.598 / 6.486 | 4.766 / 7.251 | 1.83 / 1.12 |
| Fine | Copy complete | 2.752 / 6.677 | 4.923 / 7.896 | 1.79 / 1.18 |
| Fine | Tracking | 62.62 / 103.67 | 68.70 / 109.84 | 1.10 / 1.06 |
| Coarse | View | 2.693 / 6.346 | 2.862 / 6.190 | 1.06 / 0.98 |
| Coarse | Copy complete | 2.853 / 6.575 | 3.017 / 6.989 | 1.06 / 1.06 |
| Coarse | Tracking | 26.66 / 37.87 | 28.11 / 41.01 | 1.05 / 1.08 |

CPU seconds were 22.17 native versus 24.08 RMW fine, 12.03 versus
12.50 coarse. The reversed fine pair still had complete local traces.
View median / p95 was 2.54 / 6.46 native versus 2.96 / 7.03 RMW
(1.17 / 1.09). The first 1.83 median ratio did not reproduce. The
three RMW copy-only p95s were 1.08–1.12 ms versus about 0.26 ms for
native in the complete pairs. Investigate allocation and scheduling
before attributing that gap to transport. Republishing was substantially
cheaper on the RMW side, partly offsetting the local delay. These few
laptop runs support the tracking milestone for the two complete pairs,
without establishing a general bound or a delivery reliability ranking.

## 2026-12-12 — Separate heaphook interception from borrowed-message allocation

Repeat the Python-source road workload to investigate the earlier slow
clustering tail and source preparation gap. Use the same recorded triples,
full pipeline, 80 ms sync timeout and MCAP checks as the original replay.
In zenoh-hook preload packaged 2.4.1 only in source and cluster. Check both
process maps after discovery for the selected RMW and hook. A plain Zenoh
publisher never borrows an Agnocast message. This isolates ordinary hook
use plus its initialization effects. It cannot test TLSF during a loan.

Use the preceding Docker and dispatch environment. Keep each run sequential.
The grid is the part before the first dash, since zenoh-hook contains a dash.

```bash
bash "$x/matrix.sh" "$b/hook-c" fine-zenoh-hook fine-zenoh
bash "$x/matrix.sh" "$b/hook-d" fine-zenoh fine-zenoh-hook
python3 "$x/hook-report.py" "$b"/hook-{c,d}/fine-zenoh{,-hook}
```

For each triple the source measures elapsed time, the sum of three Python
publish calls (including Python-to-C conversion), and thread CPU. Subtract
publication time per sample for preparation, including file reads and array
construction. Measure clustering process user plus system CPU in /proc
over replay. The cloud-to-cluster wall interval includes projection,
communication, waiting and the Python callback. It is not callback CPU.

For a separate diagnostic, override ordinary C++ new and new[] in just
the source and cluster processes. Count calls and requested bytes by the
thread-local Agnocast loan depth at entry. The hook still routes malloc.
Capture writable Agnocast pool bounds while the endpoints are live. Use
the low/high returned pointer range to check placement of loan allocations.
Counts include startup and teardown. Direct malloc, Python pools and
over-aligned new are outside the counter. Time only malloc requests of
at least 64 KiB, excluding page touches during later payload copies. Do
not use the instrumented run for end-to-end comparisons.

```bash
experiments/buffer/run-lyrical.sh clang++-21 --gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -O3 -std=c++20 -fPIC -shared "$x/loan-count.cpp" -o "$b/loan-count.so"
bash build/dispatch/runtime.sh --stripped bash "$x/run.sh" standalone "$b/audit-standalone" 32 fine audit
bash build/dispatch/runtime.sh bash "$x/run.sh" zenoh-hook "$b/audit-zenoh-hook" 32 fine audit
```

```bash
python3 "$x/check-loans.py" "$b/audit-standalone" "$b/audit-zenoh-hook"
bash "$x/matrix.sh" "$b/hook-a-repeat" fine-standalone
bash "$x/matrix.sh" "$b/hook-coarse-repeat" coarse-zenoh coarse-standalone coarse-zenoh-hook
```

The initial matrix parser failed on the two-word mode name. The corrected
matrix selects the prefix before the first dash. Editing the shell runner
while it was waiting for a plain Zenoh child also caused a shell error
after that child completed. Verified its saved results with the same
independent check as the other cases. For the original split coarse run,
validated the saved plain Zenoh recording separately and used a fresh
directory for the remaining modes.

```bash
experiments/buffer/run-lyrical.sh bash "$x/run.sh" check "$b/hook-coarse/coarse-zenoh" 285
bash "$x/matrix.sh" "$b/hook-resume" coarse-standalone coarse-zenoh-hook
python3 "$x/hook-report.py" "$b/hook-a/fine-standalone" "$b/hook-coarse/coarse-zenoh" "$b"/hook-resume/coarse-{standalone,zenoh-hook}
```

The 32-triple allocation runs found zero in-loan calls on hooked Zenoh.
For rmw_agnocast, all 96 large source allocations made during loans
landed inside the writable pool. Their combined 107,203,632 bytes
exactly matched the raw fixture payloads. The 96 malloc calls took
195,270 ns total, about 2 microseconds each, excluding subsequent copies,
faults on first touch, frees and all other allocator calls. In the
cluster process only 611 of 2,959,004 observed allocations occurred
during a loan, totaling 1,079,772 bytes with none at least 64 KiB.
This does not support attributing the clustering slowdown to wholesale
replacement of its ordinary allocation path by TLSF.

Fine grid, hook first then hook last. Values are medians / p95 in ms
apart from total cluster process CPU seconds.

| Mode | Publish three | Cloud to clusters | Cluster CPU | Tracking |
| --- | --- | --- | --- | --- |
| Zenoh with hook C | 2.15 / 2.83 | 44.25 / 65.67 | 10.63 | 60.97 / 83.29 |
| Zenoh C | 2.21 / 2.86 | 44.45 / 65.34 | 10.70 | 60.19 / 84.93 |
| Zenoh D | 2.19 / 2.99 | 45.00 / 66.16 | 10.77 | 61.48 / 84.26 |
| Zenoh with hook D | 2.15 / 3.02 | 45.32 / 66.61 | 10.89 | 60.92 / 82.96 |
| rmw_agnocast A | 2.85 / 4.46 | 44.31 / 66.39 | 10.83 | 60.42 / 86.16 |

Coarse grid, one launch per mode. The plain Zenoh baseline was recorded
before the pause and the other two launches after it. Treat the timing
comparison as descriptive.

| Mode | Preparation | Publish three | Cloud to clusters | Cluster CPU | Tracking |
| --- | --- | --- | --- | --- | --- |
| Zenoh | 4.93 / 7.24 | 2.30 / 3.16 | 12.59 / 16.49 | 2.06 | 30.21 / 39.11 |
| rmw_agnocast | 3.84 / 6.25 | 3.23 / 4.79 | 12.46 / 16.75 | 2.23 | 32.23 / 41.16 |
| Zenoh with hook | 3.13 / 5.14 | 2.23 / 3.35 | 13.25 / 21.31 | 2.29 | 29.36 / 42.32 |

Every listed full replay passed all 285 frame and 825 reference checks.
The two diagnostic recordings passed the same check with 32 frames and
89 references each. Neither fine-grid run order showed a large ordinary
interception penalty. The previous long tail and 5.9 ms coarse median
gap did not reproduce. The coarse hooked Zenoh cluster tail warrants
repetition if it matters. The most consistent lead is the higher cost
inside Python publish calls with the standalone RMW. Split message
conversion, RMW publication and payload writes before proposing allocator
changes. These process-level observations cannot isolate mutex contention.

## 2026-12-12 — Trace rclpy PointCloud2 publication on the road fixture

The heaphook controls left a reproducible cost inside the Python publish
calls. Use the preceding coarse replay, Lyrical userspace, Docker memory
guard and dispatch baseline. Keep the graph and recorder unchanged. Select
a private RMW only in the Python sensor source. Build against the verified
-O3 baseline objects after comparing their source snapshots to the tree.
No production implementation or installed package changes are required.

```bash
x=experiments/rmw-agnocast/standalone/road
b=build/road
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh clang-21 -O3 -fPIC -shared "$x/publish-clock.c" -ldl -o "$b/publish-clock.so"
experiments/buffer/run-lyrical.sh python3 "$x/build-publish.py" trace
bash "$x/trace.sh" trace-a zenoh-a
experiments/buffer/run-lyrical.sh python3 "$x/build-publish.py" direct
bash "$x/trace.sh" direct-a direct-b trace-b
python3 "$x/report-publish.py" "$b"/pub-{trace-a,zenoh-a,direct-a,direct-b,trace-b}
experiments/buffer/run-lyrical.sh python3 "$x/build-publish.py" clean-direct
bash "$x/trace.sh" baseline-clean clean-c
python3 "$x/hook-report.py" "$b"/pub-{baseline-clean,clean-c}
```

The source wraps the generated PointCloud2 conversion capsule and times
the original rcl_publish and rmw_publish calls. A thread-local clock
records CDR serialization and deserialization, host cloud construction
and send inside the private RMW. Use the same monotonic clock for all
stages. Sum the three calls within each replay tick before computing
percentiles. Nested intervals overlap. Do not sum their medians.
The Zenoh control has the same outer clocks and no internal probes.

The RMW obtains canonical C++ type support for C messages. In the
existing host-cloud route this means serializing a C message to CDR,
deserializing to a temporary C++ cloud, then copying the data to the
Agnocast loan. The private alternative builds the metadata explicitly
and copies a plain C byte sequence straight into the shared vector.
It retains one payload copy and leaves Buffer-backed sequences on the
existing path. The subscriber and shared layout stay unchanged. The
clean-direct build omits the conversion and call wrappers and compiles
out the internal marks. The production baseline needs no rebuild.

Tracing results for the three publish calls together, median / p95 ms.

| Arm | Python conversion | CDR round trip | Host construction | Total publication |
| --- | --- | --- | --- | --- |
| Baseline A | 0.139 / 0.210 | 2.549 / 3.784 | 0.168 / 0.386 | 3.027 / 4.744 |
| Zenoh | 0.142 / 0.218 | unmeasured | unmeasured | 2.192 / 3.195 |
| Direct A | 0.144 / 0.287 | bypassed | 0.180 / 0.569 | 0.403 / 1.016 |
| Direct B | 0.163 / 0.273 | bypassed | 0.246 / 0.736 | 0.504 / 1.182 |
| Baseline B | 0.160 / 0.285 | 2.861 / 4.054 | 0.173 / 0.484 | 3.390 / 4.935 |

The baseline A median serialization and deserialization intervals were
1.247 and 1.310 ms. The combined CDR interval accounted for about 84%
of median publication time in both orders. Moving the same private CPU
bytes directly into shared storage removed that interval. All traced
runs matched per-frame widths, cluster counts and tracked counts.
Median tracking times were 30.35 vs 25.43 ms for A and 30.07 vs
29.18 ms for B (baseline vs direct). Source preparation and downstream
processing varied enough to affect the end-to-end gain.

Editing the running shell wrapper caused an EOF error after the last
traced case. Checked all five recorded runs independently. The original
untraced launcher passed an empty fifth argument to drive.py. Omit it
when the clock is disabled. Both script syntax and the clean launcher
were rechecked.

Without the tracing library, baseline vs direct publication was
3.37 / 5.00 vs 0.50 / 1.17 ms. Tracking was 32.87 / 39.78 vs
27.80 / 40.68 ms and graph CPU 14.04 vs 12.86 seconds. The tracking
tail did not improve. All seven full runs passed 285 cloud and 825
reference checks, and matched per-frame widths and object counts.

This is a source-only experiment for generated C PointCloud2 messages.
C++ publication already skips this conversion. No conclusion about
the C subscriber path, other types or high-load clustering follows.
Before adoption, test empty and padded clouds, metadata fidelity,
non-host buffers, invalid C sequences and allocation failure cleanup.
Keep the production package unchanged pending review.

## 2026-12-12 — Generated C PointCloud2 publish and take

Continue the preceding road fixture on the experimental branch. The dispatch
baseline sources in build/dispatch/pending/baseline matched dab4b0040
byte for byte. Build the old source-only variant from those frozen files
because the experimental checkout now differs. Keep the standalone repository
and production install unchanged.

Ordinary C sequences can populate the same HostCloud representation used
by C++. Check the backing storage and string terminators before borrowing.
Copy exactly the supplied bytes including row padding. Opaque Buffer inputs
still go through the generated codec. For a C take, prepare a complete
replacement before swapping with the destination. The generated sequence
finalizer checks owns_rosidl_buffer. This matters for a borrowed destination
because the installed Lyrical C deserialization template deletes an existing
Buffer unconditionally on CPU fallback. The C reader still receives a
private CPU copy. Python conversion, serialized recording and the C++ view
contract remain separate.

Use the previous Docker environment and build roots. Run the builds one
at a time with a fresh build/road/c-cloud directory. A stale CMake cache
selected migration-guide headers lacking get_registered_domain_id. Verify
agnocastlib_DIR in the RMW cache and both loaded paths in the replay.

```bash
x=experiments/rmw-agnocast/standalone/road
b=build/road
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
experiments/buffer/run-lyrical.sh bash "$x/build-cloud.sh" agnocastlib
experiments/buffer/run-lyrical.sh bash "$x/build-cloud.sh" rmw_agnocast
grep agnocastlib_DIR "$b/c-cloud/obj/rmw_agnocast/CMakeCache.txt"
experiments/buffer/run-lyrical.sh bash "$x/cloud-contract.sh" build
bash build/dispatch/runtime.sh --stripped bash "$x/cloud-contract.sh" candidate
for mode in baseline candidate candidate baseline; do
  bash build/dispatch/runtime.sh --stripped bash "$x/cloud-contract.sh" "$mode" bench
done
bash "$x/trace.sh" baseline-validation2 clean-validation2 candidate-validation2 network-validation2
python3 "$x/hook-report.py" "$b"/pub-*-validation2
```

The initial loan counter increment precedes both raw storage and control
block allocation. Unwind it on failure and release any raw storage.
Fault injection then exposed a second problem at allocation index 7.
TypeErasedPublisher copied the topic name while validating a completed
loan. An exception there left a live unpublished type-erased pointer,
whose destructor deliberately aborts. Compare in place during both publish
and cancel, including when cancellation follows an allocation failure.

The contract probe checked padded two-row data, negative timestamp seconds,
long names, field offsets, byte order, density, independent ownership,
an empty cloud, malformed strings, size/capacity violations and null storage.
Both CPU Buffer and agnocast_host_view input passed. The latter exercises
the non-default backend conversion on host memory. Owned and borrowed
destination views released exactly the expected backing references.
Serialized take, deserialize, serialized publish and plain take also passed.
No CUDA device transfer was tested.

All seven publisher-side allocation failures returned RMW_RET_BAD_ALLOC
and left the thread loan count at zero. Each retry delivered a complete
cloud. Failing destination byte allocation retained the old contents and
the queued sample for retry. An early test assumed the very first take
would find the sample. It returned OK with taken=false and the fault still
armed. Poll until delivery or error and exclude empty calls and sleeps
from the timing.

Same-process C endpoint timings in microseconds, median / p95 over 100
padded 1 MiB clouds after ten warmups. Both RMWs used the same rebuilt
Agnocast runtime. The probe interposes allocation functions in both arms
with fault injection disabled for timing. The checks compare each output
to the original after stopping the clock.

| Order | RMW | Publish | Successful take |
| --- | --- | ---: | ---: |
| 1 | Baseline | 102.9 / 884.0 | 59.4 / 831.5 |
| 2 | Candidate | 35.9 / 69.4 | 21.0 / 32.0 |
| 3 | Candidate | 49.8 / 105.1 | 27.7 / 60.1 |
| 4 | Baseline | 96.9 / 879.2 | 61.1 / 815.0 |

These measure local call costs. They exclude waiting for delivery and
the subsequent rclpy conversion. The two endpoint gains do not add
directly to a predicted tracking latency.

Coarse road replay with the final code in validation2. Times are ms
median / p95. Publication sums the three source calls per frame. Cloud
ends at Python callback entry after private materialization. Tracking
includes the entire chain from the start of source preparation.

| Configuration | Publish | Cloud | Tracking | Graph CPU s |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 3.51 / 7.14 | 16.72 / 37.04 | 34.19 / 76.43 | 17.63 |
| Source-only prototype | 0.47 / 1.10 | 10.74 / 27.38 | 29.79 / 66.90 | 15.25 |
| Candidate across graph | 0.47 / 0.86 | 10.18 / 17.52 | 30.01 / 52.79 | 14.80 |
| Zenoh | 2.35 / 3.94 | 14.68 / 22.67 | 32.89 / 54.28 | 14.78 |

An earlier reverse-order pass (candidate, source-only, baseline)
preceded the allocation-free topic checks and destination ownership
fix. Tracking medians were 27.35, 51.70 and 59.31 ms. Cluster process
CPU alone ranged from 3.10 to 4.96 s. Treat that pass as a functional
check under variable load. Across all seven runs, each passed the
285 live and MCAP cloud checks and 825 reference checks. Comparing
by original stamp after subtracting the replay shift gave identical
widths, cluster counts and tracked counts. The full candidate changed
both the adapter and the source. The isolated receive test is stronger
evidence for the take improvement than the difference between graph
tails. This does not establish a repeatable ranking against Zenoh
or a new native Agnocast ratio.

The existing standalone check.sh suite passed against the candidate,
including ordinary, loan and batch endpoints, rosout, services, graph,
filters, serialized transport and deadlines. Reuse the existing qualified
probe executables in the stripped runtime.

```bash
bash build/dispatch/runtime.sh --stripped bash -ec '
source build/agnocast-lyrical/install/local_setup.bash
source build/migration-guide/install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
source build/road/c-cloud/install/local_setup.bash
export RMW_IMPLEMENTATION=rmw_agnocast LD_PRELOAD=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
test "$(ros2 pkg prefix rmw_agnocast)" = /ws/build/road/c-cloud/install/rmw_agnocast
bash experiments/rmw-agnocast/standalone/check.sh build/standalone/qualified-probe/topic_check
' >$b/contract-smoke.log 2>&1
```

### 2026-12-13 — C PointCloud2 qualification and road replay

Use the previous entry's O3 C cloud overlay, baseline, extracted road
data, Lyrical root and guarded Docker runtime. Run serially from the colcon
worktree. The candidate includes both the C adapter and the Agnocast
publisher fixes. The earlier same-runtime call measurements separate the
C change from those fixes. Fault injection exercises borrow cleanup.
No naturally throwing borrow was observed in the road workload.

```bash
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root)
x=experiments/rmw-agnocast/standalone/road
b=build/road
q=$b/qualification
mkdir -p "$q"
experiments/buffer/run-lyrical.sh bash "$x/cloud-contract.sh" build
bash build/dispatch/runtime.sh --stripped bash "$x/cloud-contract.sh" candidate contract
bash build/dispatch/runtime.sh --stripped bash "$x/cloud-contract.sh" candidate mixed
sed 's@--device=/dev/agnocast@--device=/dev/nvidia0 --device=/dev/nvidiactl --device=/dev/nvidia-uvm --device=/dev/agnocast@' build/dispatch/runtime.sh >"$q/gpu.sh"
bash "$q/gpu.sh" --stripped bash "$x/cloud-contract.sh" candidate cuda
bash build/dispatch/runtime.sh --stripped bash -ec '
source build/agnocast-lyrical/install/local_setup.bash
source build/universe-sync/install/local_setup.bash
source build/perception-replay/install/local_setup.bash
source build/migration-guide/install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
source build/road/c-cloud/install/local_setup.bash
export RMW_IMPLEMENTATION=rmw_agnocast LD_PRELOAD=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
python3 experiments/rmw-agnocast/standalone/check-cloud.py --nested
' >$b/qualification/nested.log 2>&1
```

The contract passed malformed and empty inputs, row padding, owned and
borrowed buffer replacement, allocation failure and retry, and serialized
operations. Python checked typed and serialized metadata and nested
clusters. The mixed fixture sent 512 padded 1 MiB round trips between C
and C++ and tore down endpoints with unread data. RSS was 65,948 KiB at
round 64 and 65,956 KiB at every 64-round sample from 128 through 512.
On the laptop GPU, a CUDA-backed C input retained its backend while
the subscriber received a byte-identical private CPU sequence. This
covers the generated serializer fallback. C++ still requires CPU input.

Build the gateway against that overlay and use loopback in the normal
Lyrical root for the network side.

```bash
experiments/buffer/run-lyrical.sh bash -ec '
source build/agnocast-lyrical/install/local_setup.bash
source build/migration-guide/install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
source build/road/c-cloud/install/local_setup.bash
export CC=clang-21 CXX=clang++-21
q=build/road/qualification
colcon --log-base "$q/log" build --paths src/rmw_agnocast_gateway --build-base "$q/obj" --install-base "$q/install" --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15
ctest --test-dir "$q/obj/rmw_agnocast_gateway" --output-on-failure'
bash build/dispatch/runtime.sh bash -ec '
source build/agnocast-lyrical/install/local_setup.bash
source build/migration-guide/install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
source build/road/c-cloud/install/local_setup.bash
source build/road/qualification/install/local_setup.bash
export TEST_GATEWAY_EXECUTABLE=/ws/build/road/qualification/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway
export TEST_HEAPHOOK=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
python3 experiments/rmw-agnocast/manual-gateway/network-check.py build/road/qualification/routes
' >$b/qualification/gateway.log 2>&1
```

The sender test passed. Each network delivered 20/20 for String export,
PointCloud2 export and import, and inferred PointCloud2 export. This
checks automatic gateway startup on one host.

```bash
experiments/buffer/run-lyrical.sh python3 "$x/build-edge.py"
bash "$x/qualify.sh" "$q/matrix" >"$q/matrix.log" 2>&1
python3 "$x/qualification-report.py" "$q/matrix"
```

Use a fresh matrix directory. The runner retries a failure once. It
keeps failed bags, traces and checksums and removes each successful
temporary MCAP after independent readback. Set ROAD_BAGS=keep with
sufficient disk space to retain everything. The C++ comparison requests
shared host views on Agnocast and accepts ordinary CPU data on Cyclone
and Zenoh. All handoffs explicitly copy before forwarding. The native
front end uses bundled CIE with Cyclone downstream. The remaining arms
use standalone CIE at synchronization. The Python source uses the C ABI
and has no matching native arm. Compare within each family. For the
network C++ controls the readable time already includes materialization.
The Python publish metric sums the three calls and excludes preparation.
Tracking starts at source preparation in both families. CPU spans the
replay to source completion. Cgroup peak includes startup and file cache
and is constrained by the 1200 MiB container limit.

For the retained view and abandoned publisher loan checks use the existing
loadable probe with the candidate overlay in a clean working directory.

```bash
bash build/dispatch/runtime.sh --stripped bash -ec '
source build/agnocast-lyrical/install/local_setup.bash
source build/universe-sync/install/local_setup.bash
source build/perception-replay/install/local_setup.bash
source build/migration-guide/install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
source build/road/c-cloud/install/local_setup.bash
export RMW_IMPLEMENTATION=rmw_agnocast LD_PRELOAD=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
probe=/ws/build/rmw-agnocast/load-install/agnocast_rmw_loan_probe/lib/agnocast_rmw_loan_probe/loadable_probe
export AGNOCAST_RMW_HOST_VIEW=1 AGNOCAST_VIEW_ADDRESS_FILE=view-address ROS_DISABLE_LOANED_MESSAGES=0
for mode in view loan; do
  cd "$(mktemp -d)"
  if [[ $mode == loan ]]; then export AGNOCAST_RMW_HOST_LOAN=1; fi
  timeout 25 "$probe" reader host-cloud &
  reader=$!
  timeout 25 "$probe" writer host-cloud
  wait "$reader"
done
' >$b/qualification/ownership.log 2>&1
```

Both modes passed address identity, independent mutation, retention across
subscription teardown and final release, typed and serialized payloads.
The loaned writer reported eight loans and one expected private copy
for storage prepared outside the pool.

#### Results

36 checked replays from 38 attempts. Each accepted run passed live crop
CRC, MCAP readback for 285 clouds and 825 references, and frame-by-frame
width, detection count and track count comparisons within its grid.
The C++ Agnocast paths reported 855 synchronizer views and zero input
copies each. Native released all 855 input owners per run. Minimum host
MemAvailable across the matrix was 16,770 MiB.

Two Python Cyclone controls failed the independent payload check despite
285 live outputs. In forward coarse frames 150 and 153 and reverse fine
frame 34 (zero-based), recomputing the crop CRC over subsets of the three
inputs matched indices [1, 0] alone. Widths were 22,510, 22,741 and
22,588 instead of 101,096, 89,835 and 133,119. Source to callback times
of 83.90, 83.09 and 82.58 ms are consistent with the 80 ms synchronization
timeout. The location of the loss or delay is unresolved. Both repeated
successfully unchanged. The failed bags remain under their original names.
Only complete attempts contribute to timings.

Each pair is median/p95 in milliseconds across 285 frames in one run.
Readable and copied start immediately before the three publishes and
end at the synchronized C++ callback and its explicit copy respectively.
Cloud ends at the Python callback. CPU is seconds and peak is MiB.

| Order, family, grid, arm | Publish | Readable | Copied | Cloud | Tracking | CPU | Peak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| forward-cpp-coarse-native | 0.179/0.321 | 2.604/6.450 | 2.711/6.551 | 11.213/16.811 | 28.786/38.680 | 11.442 | 1201.285 |
| forward-cpp-coarse-baseline | 0.200/0.333 | 3.046/6.649 | 3.167/7.139 | 8.123/13.566 | 27.607/37.132 | 12.694 | 1006.098 |
| forward-cpp-coarse-candidate | 0.196/0.320 | 3.091/6.522 | 3.198/7.134 | 7.041/11.727 | 26.577/35.432 | 12.392 | 990.965 |
| forward-cpp-coarse-cyclone | 2.547/3.307 | 13.040/16.773 | 13.178/17.031 | 19.714/24.127 | 35.754/43.808 | 14.920 | 948.469 |
| forward-cpp-coarse-zenoh | 2.238/2.790 | 8.243/10.433 | 8.311/10.490 | 11.498/14.611 | 29.779/37.722 | 13.159 | 1042.473 |
| reverse-cpp-coarse-native | 0.186/0.309 | 2.783/6.737 | 2.885/6.901 | 9.480/14.551 | 29.264/38.086 | 12.375 | 989.984 |
| reverse-cpp-coarse-baseline | 0.200/0.331 | 3.007/6.549 | 3.128/7.269 | 8.164/14.060 | 27.808/37.120 | 12.582 | 997.629 |
| reverse-cpp-coarse-candidate | 0.191/0.322 | 3.013/6.734 | 3.130/7.391 | 6.898/12.062 | 26.594/35.296 | 12.442 | 993.348 |
| reverse-cpp-coarse-cyclone | 2.564/3.263 | 13.128/17.299 | 13.226/17.405 | 19.861/25.683 | 36.119/45.399 | 15.040 | 948.770 |
| reverse-cpp-coarse-zenoh | 2.380/2.955 | 8.707/10.528 | 8.770/10.597 | 12.372/14.958 | 32.191/38.915 | 13.699 | 1044.023 |
| forward-python-coarse-baseline | 3.245/4.464 | — | — | 13.827/19.078 | 32.911/42.349 | 13.592 | 973.742 |
| forward-python-coarse-candidate | 0.342/0.505 | — | — | 6.858/11.747 | 26.288/35.102 | 11.801 | 965.746 |
| retry-forward-python-coarse-cyclone | 2.780/3.490 | — | — | 19.568/24.447 | 35.004/44.200 | 14.531 | 920.301 |
| forward-python-coarse-zenoh | 2.402/2.938 | — | — | 11.888/15.279 | 30.414/37.531 | 12.932 | 996.660 |
| reverse-python-coarse-baseline | 3.276/4.408 | — | — | 15.723/19.292 | 34.901/42.373 | 13.809 | 965.535 |
| reverse-python-coarse-candidate | 0.338/0.555 | — | — | 6.799/11.360 | 26.275/35.273 | 11.830 | 965.367 |
| reverse-python-coarse-cyclone | 2.849/3.504 | — | — | 19.866/24.709 | 36.165/44.756 | 14.808 | 918.992 |
| reverse-python-coarse-zenoh | 2.378/3.128 | — | — | 11.732/16.251 | 30.718/39.850 | 13.078 | 996.582 |
| forward-cpp-fine-native | 0.173/0.312 | 2.323/5.140 | 2.401/5.256 | 7.893/11.958 | 55.482/79.617 | 19.309 | 992.652 |
| forward-cpp-fine-baseline | 0.189/0.328 | 4.231/5.779 | 4.361/6.060 | 8.478/11.596 | 56.444/80.325 | 20.353 | 989.754 |
| forward-cpp-fine-candidate | 0.192/0.325 | 2.492/5.284 | 2.604/6.101 | 5.909/10.010 | 54.376/78.956 | 19.734 | 996.441 |
| forward-cpp-fine-cyclone | 2.421/2.878 | 12.386/15.051 | 12.492/15.198 | 18.809/22.204 | 67.095/89.955 | 23.031 | 951.359 |
| forward-cpp-fine-zenoh | 1.843/2.404 | 6.886/8.478 | 6.923/8.531 | 10.102/12.384 | 58.666/82.444 | 20.920 | 1040.168 |
| reverse-cpp-fine-native | 0.177/0.383 | 2.337/5.261 | 2.446/5.489 | 7.854/12.189 | 56.023/80.582 | 19.325 | 995.227 |
| reverse-cpp-fine-baseline | 0.190/0.295 | 2.537/5.732 | 2.647/6.231 | 6.791/11.425 | 54.991/81.059 | 20.094 | 998.281 |
| reverse-cpp-fine-candidate | 0.193/0.325 | 2.515/5.404 | 2.608/5.936 | 5.862/9.900 | 54.120/79.325 | 19.887 | 991.906 |
| reverse-cpp-fine-cyclone | 2.387/2.825 | 12.204/14.905 | 12.310/15.009 | 18.663/22.161 | 66.468/90.028 | 22.897 | 951.414 |
| reverse-cpp-fine-zenoh | 1.855/2.261 | 6.828/8.662 | 6.881/8.708 | 10.071/12.663 | 57.825/80.541 | 20.461 | 1037.594 |
| forward-python-fine-baseline | 2.703/3.680 | — | — | 11.659/15.666 | 60.059/84.285 | 21.097 | 976.672 |
| forward-python-fine-candidate | 0.310/0.488 | — | — | 5.651/9.693 | 54.085/78.758 | 19.291 | 966.121 |
| forward-python-fine-cyclone | 2.571/3.130 | — | — | 18.908/22.293 | 67.423/89.615 | 22.645 | 923.566 |
| forward-python-fine-zenoh | 2.024/2.504 | — | — | 10.762/12.815 | 58.793/80.320 | 20.345 | 990.242 |
| reverse-python-fine-baseline | 2.706/3.760 | — | — | 11.614/15.707 | 59.412/84.198 | 20.829 | 976.422 |
| reverse-python-fine-candidate | 0.312/0.526 | — | — | 5.715/9.398 | 53.922/77.638 | 19.251 | 968.332 |
| retry-reverse-python-fine-cyclone | 2.569/3.180 | — | — | 18.618/21.764 | 66.618/89.385 | 22.654 | 923.918 |
| reverse-python-fine-zenoh | 1.996/2.446 | — | — | 10.438/12.888 | 58.404/80.523 | 20.256 | 996.234 |

#### Stage 3 — adoption

Keep the C PointCloud2 path. Across both orders and grids the Python
source spent 88–90% less median time in publish calls and the graph used
8–14% less CPU than the previous RMW. Against the native C++ configuration,
the candidate took 1.07–1.19× as long to reach the readable view at the
median and 1.07–1.16× as long to finish the private copy at p95. Tracking
was within the engineering target in all four comparisons. The downstream
middleware differs, so the tracking result alone cannot isolate IPC cost.

The colcon branch takes the dispatch history by fast-forward from
1ae90371c. Only the two loan fixes and C adapter change shipped source.
Other dispatch prototypes remain experiment files. The standalone
repository has independent history and receives just the package changes.

| Scope | Colcon | Standalone |
| --- | --- | --- |
| Borrow cleanup | 6a5d33be9 | 26dc909 |
| Topic validation | 503ec523a | e87043b |
| C cloud adapter | 8505e0024 | ad1d81e |

Compared the committed Git trees for all seven shared packages, including
the rclcpp package inside its source repository. They matched exactly.
Reused the runtime checks above for unchanged source. Repeating the
report from saved traces reproduced the original output byte for byte.

### 2026-12-13 — Separate native delivery from RMW reader policy

Start at `503078aff` with the full native library. Leave the package list,
agnocastlib and application binaries unchanged. The earlier IPC prototype
is isolated at `a39a35878`. Its ROS-only application overlay and replay
fixtures can be reused without loading its modified middleware.

The adapter in `transport.cpp` uses the existing native node, executor,
publisher and subscription. It controls startup, route registration,
polling, background delivery and shutdown. Reader admission, filtering,
queue limits and notifications stay in `reader.cpp`. Initialize Agnocast
before constructing the executor. Reversing that order failed the
subscriber-first check. Stop the worker before destroying callback state.
A retained cloud view shares the node and route registrations and drops
its loan before releasing them. It does not extend the worker lifetime.
Replacing the native receiver later should be local to the adapter.
That replacement has not been validated on this branch.

Use the Lyrical Docker runner with the same patched rclcpp, packaged hook
and original agnocastlib in both arms. With those overlays sourced,
stage each revision of src/rmw_agnocast in its own directory and build
one at a time. For example, inside the container for the candidate:

```bash
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 ENABLE_AGNOCAST=0
d=build/early
colcon --log-base "$d/log" build --executor sequential --paths "$d/rmw_agnocast" \
  --build-base "$d/obj" --install-base "$d/install" --cmake-args \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DRMW_IMPLEMENTATION=rmw_zenoh_cpp \
  -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 \
  -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,defs
source "$d/install/local_setup.bash"
export RMW_IMPLEMENTATION=rmw_agnocast
```

The 97 exported RMW entry points matched. In stripped Lyrical, rerun
the standalone topic and QoS contract scripts, nested clouds, C cloud
contract and mixed modes, view and loan lifetime probes, and direct
poll checks with descriptor reuse unset, 1 and drain, both with and
without AGNOCAST_RMW_READY_ROUTE=1. These passed, including 256 samples
retained and 16 reported lost, RPC recovery and expiry. Dynamic load
and unload delivered 78 raw and 59 expected cropped clouds and shut
down in 63.6 ms. With network packages restored, the automatic gateway
delivered 20/20 in each of eight Cyclone DDS and Zenoh checks.

For the road comparison use the IPC qualification harness from
`a39a35878` with the ROS-only application overlay, standalone CIE and
the same baseline libagnocast.so for both arms. Select the two RMW
prefixes after sourcing the application overlay and check loaded paths
in the driver. Run C++ paired and Python input, coarse and fine grids,
both orders. Require matching output signatures, bag checks and 285
groups per run, including 855 views and zero input copies in C++.
Sixteen slots passed after retries. The first forward Python coarse
baseline delivered 747/825 gyro and stop outputs. Repeat both arms.
The first reverse C++ fine candidate missed five cluster and tracker
outputs during a 598 ms source delay. Its repeat passed. Exclude those
two incomplete attempts from latency comparisons.

Against pre-refactor production, median tracking ratios ranged from
0.96 to 1.13, p95 from 0.90 to 1.27 and CPU seconds from 0.95 to 1.10.
Median Python cloud callback latency rose in all eight pairs (1.06–1.39).
C++ readable medians rose 1.70× and 1.46× in forward coarse and fine,
but only 1.05× and 1.00× in reverse. Copy completion followed the same
pattern. These ratios use the previous RMW as the denominator.

Repeat coarse paired C++ with SYNC_STAGE_TRACE=1. For each timestamp
subtract the last sync_in from out_start. In both orders that interval
grew from 0.52–0.55 to 2.48–2.66 ms while the final handoff remained
near 0.17 ms. Restoring per-view registration copies still gave a
4.69 ms readable median. An in-place endpoint variant gave 4.54 and
2.99 ms on consecutive launches of the same binary. Neither variant
is retained. Loading production through both prefixes gave 2.81 and
2.88 ms. A rebuild of the original candidate was byte-identical.

Finally enable SYNC_OUTPUT_PROFILE=1 alongside stage tracing. Bind
mount each library read-only at the same baseline library path in Docker,
source only the baseline environment for both arms and verify the
mounted file hash and process mappings. Run candidate first, then
baseline twice, then candidate. Each replay passed the same checks.

| Order and build | Readable median/p95 ms | Copied median/p95 ms | Median append ms |
| --- | ---: | ---: | ---: |
| Reverse candidate | 4.665/6.572 | 4.834/7.072 | 0.772 |
| Reverse production | 4.855/6.532 | 5.050/7.031 | 0.804 |
| Forward production | 2.951/6.384 | 3.072/6.937 | 0.085 |
| Forward candidate | 4.584/6.559 | 4.796/7.154 | 0.763 |

Across the four initial C++ pairs and four traced pairs, six candidate
runs and one production run had a readable median above 4 ms. These
runs mix grids and instrumentation. They show that both builds can
enter the slow mode and leave open whether the refactor increases its
frequency. Hold promotion pending a matched comparison of allocation
and minor faults in the synchronizer. Append timing alone cannot
establish the cause. Host MemAvailable remained above 13 GiB during
the initial road matrix.

#### Follow-up — Does the synchronizer pay to touch reclaimed pages?

Compare `503078aff` and `514dae70c` with the fixed-path mounts above.
Use the same 285-group coarse C++ replay, CIE, MCAP checks and trace
flags. Run one container at a time. Only instrument the benchmark copy
of `loan-input/combine_cloud_handler.cpp`. Recompile it with the existing
Clang Release flags from CMakeFiles/universe_sync.dir/flags.make and
relink using that target's link.txt with the replacement object. Mount
the resulting libuniverse_sync.so over the installed plugin read-only.
Leave the middleware, hook and Universe sources unchanged.

Use differences in `getrusage(RUSAGE_THREAD, &usage)`'s ru_minflt
immediately around each dst.data.insert, accumulated per group. Count
processing faults separately from just after initialize_concatenated_cloud
until the return from combine_pointclouds. Record frame order, thread ID,
output bytes and address, faults and cumulative append time. Join by
output order only after checking out_start stamps match the sent and
received sequences. For callback timing subtract the last sync_in for
the stamp from out_start.

With normal allocator settings the earlier gap reversed. Readable
median/p95 was 4.902/6.826 ms for production and 2.942/6.174 ms for
the refactor. In production, 238/285 frames had over 500 processing
faults, versus 53/285 on the refactor. Median append time in these
groups was 865 and 990 µs respectively, compared with 98 and 103 µs
on the remaining frames. Both groups occurred at the same output
address within a run. These are observations, with different payloads
and no control over allocator history.

For a controlled intervention, set glibc's M_MMAP_THRESHOLD to 8 MiB
with mallopt on the first combine call in the synchronizer process.
After five warm-up frames, change only M_TRIM_THRESHOLD at the start
of each 35-frame block. Use 131072 for 0 and -1 for 1. Check each
mallopt return. Run candidate then production with sequence 01101001.
Invert to 10010110 and reverse launch order. This exposes each of the
280 measured inputs once per build and policy. The settings affect all
threads in the test synchronizer. They are diagnostic and should never
be set by the RMW. Both policies use the same mmap threshold so neither
is a reproduction of the default adaptive allocator.

| Build and trim policy | Processing faults, median | Readable median/p95 ms | Copied median/p95 ms |
| --- | ---: | ---: | ---: |
| Production, 128 KiB | 914 | 4.333/6.757 | 4.549/7.190 |
| Refactor, 128 KiB | 915 | 4.250/6.567 | 4.396/7.271 |
| Production, disabled | 0 | 2.833/4.588 | 2.972/5.086 |
| Refactor, disabled | 0 | 2.856/4.136 | 2.994/4.885 |

The paired median readable improvement with trimming disabled was
1.421 ms in production (252/280 improved) and 1.349 ms after refactoring
(257/280 improved). Both builds had 204 high-fault frames with trimming,
versus seven and six respectively with retention. This reproduces the
latency shift without changing the RMW. It does not establish how often
the default allocator selects each behavior or justify changing the
application's memory policy globally.

All six accepted launches passed the graph, 855-view, MCAP and frame
signature checks. One additional forward candidate launch passed the
payload and recording checks but differed at zero-based frame 148.
The 108,911 points matched a different allowed sensor ordering (CRC
2510848290 versus 2750171521). Detection count was 21 versus 22 and
12 later tracker counts differed. The ordering is a possible contributor.
An unchanged retry matched the reference and is used in the table.
Keep this separate from the timing conclusion. No native class duplication
or allocator override was retained.

#### Final writer ownership

Writer owns TransportWriter by value. Its publisher is a direct member
and is destroyed before the private node returned by the existing
factory. Remove the aliasing shared pointer and its separately allocated
registration. Keep native construction in the transport files because
the IPC prototype uses a node name in place of the native node pointer.
Reader registrations still have a separate lifetime for retained views.

Repeat the Release build and stripped checks above on the final package.
All 97 RMW entry points matched production. The topic, cloud, loan,
RPC, QoS and six direct polling cases passed. Dynamic loading delivered
78 raw and 59 expected cropped clouds with 63.5 ms shutdown. The eight
gateway cases delivered 20/20 each. Repeat the forward coarse paired
C++ road case with default allocator settings and no instrumentation.
All 285 frame signatures matched production, including 855 synchronizer
views without input copies and successful MCAP readback. Readable
median/p95 was 2.863/5.965 ms, copied 3.029/6.439 ms. This single run
checks functionality. Its container peak reached the 1900 MiB cap and
does not establish memory headroom or a change in default latency.

#### 2026-12-13 — Prepare reader failure handling before changing transport

Start at 99031bb25. Keep the full agnocastlib and all application
packages. Stage A is optional housekeeping. The later IPC implementation
should replace the native transport in transport.hpp and transport.cpp
and reduce agnocastlib to one implementation. The archived Stage B
demonstration and its build switch are outside this dependency graph.

Associate the receiving transport with its Reader once. Reader records
the first exception under the same mutex as its queue and wakes waiters.
A failed worker has no future samples to signal. The calling thread sets
the RMW error for typed, serialized and sequence takes. Direct take
uses the same path. Exceptions during direct wait dispatch already have
an error boundary in rmw_wait. Recovery from a stored terminal failure
requires recreating the subscription.

Rebuild only rmw_agnocast in the early Release overlay described above
with the original agnocastlib. For the failure check compile
experiments/rmw-agnocast/standalone/reader_failure_check.cpp with the
same C++20 compiler, definitions and include flags as rmw_agnocast,
adding its source directory for endpoints.hpp. Use the topic_check
link libraries with the same patched rclcpp. Run under the packaged
heap hook in the stripped Lyrical environment. With RMW_IMPLEMENTATION
set to rmw_agnocast, run the resulting probe as follows.

```bash
unset FAIL_ALLOC AGNOCAST_RMW_POLL_TOPIC
build/early/error
FAIL_ALLOC=1 build/early/error
export AGNOCAST_RMW_POLL_TOPIC=/failure
build/early/error
FAIL_ALLOC=1 build/early/error
```

All four runs passed. The probe substitutes a throwing filter before
publishing, so normal sample readiness cannot conceal a missed wake.
Ordinary exceptions returned RMW_RET_ERROR and allocation failures
returned RMW_RET_BAD_ALLOC with zero samples taken. In all four cases
the probe recreated the subscription on the same topic and reused the
publisher and wait set. The first zero-timeout wait expired, then the
next publish woke the replacement with the expected payload. The probe directly
accesses private layout and must match the loaded RMW revision.

Repeated the full-library checks above. The loan, C/C++, event, QoS,
RPC and six direct descriptor cases passed. Dynamic loading delivered
78 raw and 59 expected cropped clouds. The eight gateway cases each
delivered 20/20. Both coarse C++ road replays passed payload, MCAP
and graph counts with 285 frames and 855 synchronizer views. In the
first run ten tracker counts differed from the reference starting at
frame 154, despite matching cloud widths and detection counts. Seven
cloud CRCs differed within the allowed sensor permutations. The order
experiment below explains the tracker differences. The first container
reached its 1900 MiB cap. The unchanged repeat peaked at 989 MiB and
matched all frame signatures. Readable median/p95 was 4.74/6.31 and
4.75/6.35 ms respectively. These default-allocator runs do not test
the controlled trimming comparison or establish a latency improvement.

#### Isolate the ten tracker count differences

Compare the recorded reference and rework launches with the offline
helper after the usual payload and MCAP checks. It needs NumPy and the
original recording. For example, from the replay workspace run

```bash
d=build/early
python3 experiments/rmw-agnocast/standalone/road/compare-order.py \
  "$d/verified/forward-cpp-coarse-baseline" "$d/rework/forward-cpp-coarse-candidate" \
  --data build/road
```

The three sensor blocks share a timestamp. Match their six possible
concatenations against each log's CRC and reconstruct the coarse grid
projection in drive.py. All seven differing CRCs matched valid orders.
Only frame 150 (zero-based) changed the projected XYZ bytes. Selecting
the first point per occupied cell makes this fixture sensitive to sensor
order. Top/right/left and left/top/right occupied the same 2,810 cells
but chose different points in nine, up to 0.574 m apart.

For a causal check, rebuild 99031bb25 and use the same native library
and patched rclcpp for that build and the working-tree reader changes.
Bind each RMW at the same path in an isolated container. In a copy of
the driver, after recording the received cloud CRC, split xyz at the
cumulative cropped widths in observed order. Reassemble the views in
the original reference order before applying the grid filter. Leave
the incoming message and bag untouched. In the intervention arm use
left/top/right on frame 150 only. Record each projected XYZ CRC and
the per-stamp detection and track XY positions. Run production then
candidate for the intervention and reverse the order for the reference.
This diagnostic changes callback work and is unsuitable for timing.

Both builds produced 6,211 summed per-frame tracks with reference
ordering and 6,201 with the single change. All four runs passed MCAP,
285 cloud/cluster/tracker callbacks, 825 gyro and stop callbacks and
855 synchronizer views without copies. With the same order, projected
CRCs and sorted detection and track XY positions matched across builds.
There were 23 detections on frame 150 in both conditions, but two
positions moved about 0.72 and 0.75 m. Each build then reported one
fewer track at 154–158, 160, 161, 163, 164 and 167. The intervention
reproduced the original discrepancy exactly. No missing message or
RMW change is needed to explain it. The runs do not establish how
often either build produces a given sensor order.

For an offline control, enumerate all six block orders per group in
the coarse grid. Compare projected bytes. The original first-point
rule varied on 227/285 groups. An alternative varied on zero. For each
point use squared distance to the cell center in grid units, then
lexicographically break exact ties with the three uint32 bit patterns
of the float32 coordinates. Sort by cell key, distance and tie breakers,
then take the first point in each cell. This changes the benchmark's
input selection and computational cost. Keep existing timings separate
and validate the alternative on the complete pipeline before adoption.

#### Additional regression checks for the full-library reader

Use the same stripped Release environment with the tested library
first in LD_LIBRARY_PATH. Run check-matches.py for peer churn and
check-stock.py with the stock examples_rclcpp_minimal_publisher
publisher_member_function. Both matched counts survived QoS and type
changes, peer removal, kill and restart. The stock C++ to Python
exchange and parameter request passed, the SQLite recording decoded
12 samples, and killing the talker removed its graph endpoints.

Use dispatch/build-waiters.py's selective and scale probes. For the
scale probe put an identical copy of librmw_agnocast.so first on the
search path under pending/final so its loaded-path check selects that
build. Run waiters without a direct topic, then scale final stress
with AGNOCAST_RMW_POLL_TOPIC=/idle_0 and AGNOCAST_RMW_REUSE_WAIT_FD
set to 0, 1 and drain in turn. With ROS_DISABLE_LOANED_MESSAGES=1
the two interested waits observed 64 samples each. The unrelated
wait returned from the underlying condition variable 65 times
including shutdown. Each stress case matched 512 waits on 256 samples
and completed 2,048 timeout cycles. Compile and run just live_churn
from dispatch/batch-lifetime.cpp three times with the topic_check
link libraries. The experimental WakeBatch internals are absent from
production. All 192 temporary subscriptions and 768 ordered takes
passed under concurrent publication and guard triggers.

Complete the forward road matrix on the same binary with the unchanged
first-point rule. Reuse the matching coarse C++ repeat, then run paired
C++ fine and Python coarse and fine sequentially. Use the early road
runner with the candidate overlay and compare the three per-frame
signature fields with the validated forward references by original
timestamp. All four matched on 285 cloud widths, detection counts and
track counts each. MCAP readback verified 285 clouds and 825 references
per launch. Both C++ cases reported 855 input views and zero copies.
This is a functional regression check on one laptop. It does not
repeat the four-stack performance comparison or change the grid rule.

#### 2026-12-13 — Stage B transport migration with the full native library

Start at 26b04468f (standalone a77a846). Keep the native APIs, tests,
bundled CIE packages and build entries. Add constructors for resolved
routes and an IpcSubscription that uses SubscriptionBase registration
and cleanup. The RMW transport waits on the kernel notification descriptors
without a private native node or executor. Both wait-set and worker paths
use the same batch receiver. Retained views keep registrations alive.
The earlier combined removal trial is excluded from these results.

Use the preceding guarded Lyrical recipe with a new build/early/transport-only
prefix. Source the existing 2.4.1 CIE packages and patched Release rclcpp.
Build agnocastlib then rmw_agnocast sequentially with Clang 21, Release,
BUILD_TESTING=OFF and -Wl,-z,defs. Prepend both new library directories
and the two bundled CIE library directories. Check the resolved libagnocast.so
with ldd. The native library and all component containers built.

With the released hook, run a typed std_msgs/String loan through a native
Node and AgnocastOnlySingleThreadedExecutor, cancelling on receipt. The
first native probe attempted service registration with an absent bridge
manager. Set AGNOCAST_BRIDGE_MODE=off for the isolated native and direct
IPC probes. The native round trip passed. Publish 13 transient-local
integers before creating the IPC subscription, poll and receive until all
13 arrive in order. Cancellation, retained first loan, continuation and
unregistration passed. No bridge setting was needed for the RMW checks.

Repeat the preceding reader_failure_check in both modes with both errors,
standalone/check.sh, check-cloud.py --nested, the C cloud contract and
mixed cases, poll_check with reuse unset, 1 and drain, retained view and
loan checks, dynamic-graph.py standalone and check-qos-contract.sh. All
passed, including 78/78 raw samples during component churn. This pass did
not exercise the native bridge, full road replay or performance matrix.

#### Stage B production adoption review

Use the transport-only overlay above. Verify both source packages against
the standalone checkout with diff -qr and check loaded library paths.
Run manual-gateway/network-check.py with loopback Cyclone DDS and Zenoh,
then the stripped-runtime stock, selective wait, churn and scale checks
from the full-library review. For scale use a byte-identical copy of the
candidate under its own pending/final directory. Each of eight gateway
routes delivered 20/20. The stock bag decoded 12 samples. Two interested
waiters observed 64 samples each. Three churn runs each completed 64
subscriptions and 256 takes. Each of three descriptor reuse settings
completed 512 matched waits and 2,048 timeouts.

The initial check-matches.py failed the immediate post-exit node inventory
assertion. Alternate three rounds of two unchanged runs per build using
the finalized 26b04468f overlay and Stage B. Production passed 6/6 and
Stage B 5/6. Leave that failure visible. To distinguish persistent stale
records from a timing window, instrument a scratch copy only. After
peer.communicate returns, time the original check_inventory(node, False)
with monotonic_ns. On assertion failure retry immediately, then at 1 ms
intervals for at most one second. Still check zero matches and peer
restart. Repeat the forced-kill case 12 times per process, alternating
three production and three Stage B processes. The first inventory was
stale in 4/36 production and 3/36 Stage B exits. All seven passed on the
next query, 0.45–0.61 ms from the first query including query overhead.
This reproduces on both builds. The timings are observations, not a
convergence guarantee. No change to graph code or test assertions.

Replay the four forward 285-frame road cases from the full-library
review with standalone CIE, the same ROS-only applications and the
transport-only prefix for both libraries. Verify each process mapping,
MCAP checksums and readback, then compare cloud width, detection count
and track count by original timestamp against the verified reference.
All 1,140 signatures matched. Compare against the recorded finalized
production runs (rework2 and final-*). Tracker median/p95 in ms follows.

| Case | Production | Stage B |
| --- | ---: | ---: |
| C++ coarse | 25.01 / 30.85 | 26.49 / 33.56 |
| C++ fine | 57.84 / 82.02 | 57.85 / 81.94 |
| Python coarse | 24.40 / 34.62 | 24.56 / 35.67 |
| Python fine | 58.52 / 81.58 | 57.34 / 82.77 |

The first coarse C++ container reached its 1,900 MiB peak limit. Repeat
unchanged, saving memory.events and memory.stat alongside memory.peak.
The repeat matched all signatures at 977 MiB with no limit or OOM events
and tracker 24.26 / 31.37 ms. Readable and copy-complete p95 were
6.59 / 7.08 ms then 6.56 / 7.51 ms against 6.35 / 6.74 ms previously.
Keep copy tails and container pressure under observation. These are
regression screens, not a new native Agnocast performance comparison.

Adopt Stage B as the next local production baseline. Keep native packages
intact. Track post-kill graph convergence separately. This review does
not qualify a vehicle deployment or a physical multi-host network.

#### 2026-12-13 — Separate removal of native adapters from IPC simplification

Use the two published Stage B trees as the reference. A1 (49940d456
in Autoware and 21bd27b in standalone) removes native TF2, message
filters, diagnostic updater, three component containers and their
associated tests, includes and build entries. In the larger Autoware
tree it also removes the native metapackage, component registration,
sample and end-to-end packages, ros2agnocast CLI, discovery agent and
messages, and the userspace ioctl wrapper. The standalone tree already
excluded those packages. The executors still have
callers in the native bridge and tests. Their removal belongs with A2.
The A1 source list and test entries resolve after the deletions.
Keep this record outside the removal commit.

A2 replaces the remaining native node, executor, callback and bridge
dependencies with the IPC operations used by Stage B. Keep the ROS
QoS and logging interfaces, kernel ABI, heap hook entry points, mapping
lock, pool cleanup and publish tracepoint. The RMW sources are identical
to Stage B for both steps. The two bundled CIE support packages leave
the middleware overlay in A2. Build native comparison binaries against
a separate pre-removal overlay. A2 is incompatible with applications
that use the upstream Agnocast C++ API despite sharing its library name.
For native ENABLE_AGNOCAST=1 builds, the old bridge-restart.py ioctl
probe and the plugin-comparison generator, use the pre-A1 checkout
748a25851 with its own overlay. Leave the upstream Autoware callers
unchanged. For the RMW path, keep ENABLE_AGNOCAST disabled.

After extending A1, compare the staged library file hashes with the
tested A1 input. They matched. Run colcon list --names-only on each
Agnocast source subset. A1 lists agnocastlib and its two CIE packages.
A2 lists only agnocastlib. Rerun all four reader failure probes against
each verified build. All eight passed.

Use the guarded Lyrical Docker procedure from the Stage B review with
separate clean build and install directories for each step. Copy the
two working packages into build/early/a1 or build/early/a2 in the
replay workspace. Source the existing bundled CIE dependencies for
A1 only, then the validated patched rclcpp prefix. Use Clang 21,
Release, one job and -Wl,-z,defs. Build agnocastlib then rmw_agnocast,
sourcing the fresh install before the latter. Enable BUILD_TESTING
only for the A2 library. Run the probes under the released 2.4.1 hook
and matching device in the stripped runtime, confirming the library
prefix via ldd. The native node and IPC probes from Stage B both
passed on A1 with native bridging disabled. The A2 test can be run
directly inside this runtime.

```bash
d=build/early/a2
source "$d/install/local_setup.bash"
export LD_PRELOAD=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
export ROS_DOMAIN_ID=177
timeout 15 "$d/obj/agnocastlib/test_ipc"
```

The test returned zero. It checked cancellation, alias invalidation,
13 retained samples across a batch boundary, delayed loan release,
deregistration and continuation after an admission exception. A missing
hook returns 77 and does not constitute a pass.

Repeat the Stage B reader failure, check.sh, nested cloud, C cloud,
poll_check, host view and loan, dynamic-graph.py standalone and QoS
contract checks in each overlay. Both passed all four reader failure
cases and the functional checks. Churn delivered 78 raw and 59 cropped
clouds on each build. The full upstream native test suite was outside
the scope of this RMW regression.

With A2 selected, repeat manual-gateway/network-check.py over loopback.
All eight Cyclone DDS and Zenoh cases delivered 20/20. Replay the
forward coarse C++ road case from the Stage B review twice, checking
both mapped libraries in each application. Both runs matched Stage B
cloud widths, detection counts and track counts for every one of 285
timestamps. MCAP readback verified 285 clouds and 825 references each.

The first container peaked at its 1,900 MiB cap. Repeat with the same
binaries and record memory.events and memory.stat. Peak was 1,085 MiB
with no limit or OOM events. Tracker median/p95 was 27.39/37.86 ms
then 25.67/33.92 ms versus the two recorded Stage B results of
26.49/33.56 and 24.26/31.37 ms. Readable p95 was 6.38 then 6.65 ms.
Copy-complete p95 was 6.63 then 7.13 ms. These runs verify function
and leave some tracker-tail variation to monitor. They do not establish
performance equivalence or repeat the full four-stack comparison.

## 2026-12-13 — Generic Buffer transport, Stage 1

Measure the cost of removing the PointCloud2 representation from fcd53663f.
Use the generic CDR route for any message with a Buffer field, including
nested fields. Keep the typed shared-memory route for other messages.
Both endpoints must change together. A top-level cloud now uses cdr_v1
instead of cpu_cloud_v1. The experimental RMW no longer installs the
specialized view header. Keep a copy with the road comparison fixtures
so the same benchmark adapter can consume the original representation.

Build separate base and cdr prefixes with the A2 transport, patched
rclcpp, Clang 21, Release, one job, -Wl,-z,defs and the matching 2.4.1
hook. Use the guarded Lyrical Docker setup with a separate test UID.
Enable BUILD_TESTING on cdr and run CTest under the stripped ROS prefix
with AGNOCAST_HOOK set. All 19 cases passed. The baseline view lifetime
test is replaced by a CPU round trip for Image and PointCloud2 with
publisher loans enabled in ROS but unsupported for these endpoints.
The old shared-view lifetime guarantee is absent on this branch.

Replay the Stage B 285-frame coarse road workload, including the three
crops, standalone CIE synchronizer, clustering, tracking, odometry,
stop filter and local MCAP recorder. Reuse the same application binaries
and A2 library for both arms. Prepend the selected RMW install to the
library path and verify the mapped prefixes in drive.py. Set BENCH_WIRE
to base or cdr. Only base requests the specialized crop and sync views.
Use the standalone Python source in base, cdr, cdr, base order. Run
road/check.py on each bag before removing the temporary MCAP files.
The scratch runner and per-run checks are under build/early/generic
in the replay workspace.

| Python source | Cloud median/p95 ms | Tracker median/p95 ms | CPU s |
| --- | --- | --- | --- |
| base 1 | 10.75 / 14.01 | 28.28 / 36.27 | 11.07 |
| cdr 1 | 14.73 / 18.94 | 30.45 / 38.42 | 12.24 |
| cdr 2 | 14.82 / 20.27 | 30.34 / 38.57 | 12.29 |
| base 2 | 8.93 / 13.08 | 26.89 / 35.52 | 10.98 |

All four runs matched per-frame cloud width, detection count and track
count. MCAP readback and live checks passed for 285 clouds and 825
reference messages per run. These timings include the Python adapters.

For the paired C++ source, rebuild edge.cpp once with the Release
sync_fixture flags and standalone CIE from the ROS-only overlay. Run
the same executable on both arms with ROAD_EDGE=paired and
SYNC_SHORT_WAIT=1. Set AGNOCAST_RMW_HOST_VIEW only on the base arm.
Measure from immediately before the first of three publications to
callback data access and then completion of the same explicit private
copy. The CDR callback already receives private CPU storage. Its second
timestamp includes an additional copy for the handoff fixture.

| C++ source | Readable median/p95 ms | Copy done median/p95 ms | Tracker median/p95 ms | CPU s |
| --- | --- | --- | --- | --- |
| cdr 1 | 7.66 / 12.72 | 8.57 / 13.78 | 29.67 / 43.05 | 12.81 |
| base 1 | 5.03 / 6.86 | 5.19 / 7.78 | 27.64 / 36.82 | 11.57 |
| base 2 | 4.91 / 6.41 | 5.06 / 7.28 | 27.63 / 36.36 | 11.44 |
| cdr 2 | 7.74 / 11.78 | 8.63 / 12.69 | 30.28 / 38.70 | 12.67 |

The C++ runs passed the same live, bag and per-frame signature checks.
Minimum host MemAvailable across replay and readback was 12983 MiB.
Both run orders show an early latency cost. The comparison changes
encoding and view availability together, so it cannot assign that
cost to serialization alone. These are two pairs on one laptop and
one grid, with fcd53663f as reference. There is no new native
Agnocast comparison.

Keep Stage 1 as a control. For Stage 2 first disable view consumption
on the specialized control to separate encoding from reader copies.
Then test writing CDR directly into loan storage to avoid the scratch
copy. Evaluate a field-based payload path using introspection with
Image, PointCloud2 and nested messages. Preserve serialized readers
and plain C consumers. For Stage 3, require the generic backend to
hold a loan across reader destruction, handle cancellation and
release exactly once before considering a production switch.

## 2026-12-13 — Borrowed CPU access and copy-on-write feasibility

See experiments/rmw-agnocast/standalone/cow/README.md for the replay.
Use the earlier PointCloud2 transport as a fixture to separate the
consumer API question from generic wire layout. Clang 21 Release built
the RMW and three reader variants in the guarded Lyrical container.
The writer and reader ran in different processes with the real hook.
No installed ROS headers or production packages were changed.

A first attempt advertising cpu failed when the installed generated
serializer tried to cast the Buffer to an owned CPU vector. A distinct
borrowed_cpu name selects the existing to_vector fallback. This makes
a copy during serialization. With the updated fixture, stock headers
and patched Buffer alone both gave private storage by default. Explicit
borrowed_cpu selection with patched Buffer and automatic selection with
both header patches each shared the 1 MiB publication address. The four
cases passed forwarding, retained reads and isolated mutable edits.
Both sharing cases passed the generated codec round trip.

GCC 15 Release flags with ASan and UBSan passed the alias probe. Clang's
sanitizer runtime archives were missing. Weak ownership showed the last
const pointer can expire on mutable data() access without a write. The
test never dereferences it after expiry. The prototype is unsuitable as
a transparent default. Prefer a distinct read-only lifetime contract
with owned mutable copies. No timing or generic transport claim follows.

## 2026-12-13 — Park explicit COW borrowing

The option C alias probe passed 10,000 scoped read/edit cycles with
GCC 15 -O3, ASan and UBSan. The program ends all reads on a Buffer
before requesting mutable access and reacquires them after editing.
Keep that stricter lifetime contract opt-in. Reproduction and patches
are under experiments/rmw-agnocast/standalone/cow.

## 2026-12-13 — Check option B subscription negotiation

Return to option B using the original fcd53663f fixture. Follow the
standalone/negotiation README under experiments/rmw-agnocast.
All ten two-process cases passed using 1 MiB samples and Clang 21
Release. Initially the UniquePtr case expected a shared view.
AnySubscriptionCallback copy-constructs the unique message in this
path and the view clone materializes a CPU vector. Correct the test
to expect private storage and cover mutable SharedPtr separately.
With any and the view enabled, const and mutable shared callbacks
and manual take received borrowed data. Manual take worked on a
subscription registered with a const callback and never dispatched it.
Default subscriptions retained CPU data. Explicit negotiation is
viable for backend-aware code. No automatic eligibility rule based
only on callback signature follows from these results.

## 2026-12-13 — Audit Universe borrowers for option C

Reviewed the Universe subtree 584433ae8b4273f91ab1d82cad45cd6065d2e2ee
under src/universe/autoware_universe. Lyrical generates Buffer fields
for Image, CompressedImage and PointCloud2 data. The parked transport
fixture only lends PointCloud2. Image findings concern extending that
policy. This was a source audit plus a local OpenCV probe.

From the subtree root, search application code and trace the owner,
the first mutable access and the last use of each candidate view.

```bash
git grep -nE 'toCvShare|const_cast|const_pointer_cast|as_const|span<|PointCloud2(Const)?(Iterator|View|Modifier)|[.>]data(\[|\.(data|c?begin|c?end|front|back|at)\()|& .* = .*([.]|->)data;' -- '*.cpp' '*.hpp' '*.h' '*.cu' '*.cuh' '*.hxx' '*.cxx' '*.cc' '*.ipp' '*.inl' | grep -Ev '(^|/)(test|example)[^/]*/'
```

No confirmed case of using a saved const view after the same Buffer
detached. This search cannot rule out indirect aliases, accesses in
external libraries or asynchronous work that outlives the owner.

* In sensing/autoware_pointcloud_preprocessor/src, distortion_corrector/
  distortion_corrector.cpp lines 327–332 creates mutable iterators before
  the const timestamp iterator. Lyrical's iterator takes addresses from
  front() and back(), so the first mutable iterator already detaches.
  The crop box filter reads a const input vector and resizes a separate
  output. Ring outlier filtering likewise separates input and output.
* time_synchronizer/time_synchronizer_node.cpp lines 438–445 and 488–491
  and concatenate_data/concatenate_pointclouds.cpp lines 362–369 and
  425–427 copy the input message and read the copy with mutable iterators.
  Under C that forces a private payload even for reads. Pass the original
  const input and use PointCloud2ConstIterator to avoid that copy.
* A different hazard exists in localization/yabloc/yabloc_image_processing/
  src/line_segments_overlay/line_segments_overlay_core.cpp lines 46–49,
  74–75 and 89–91. A cached const image stays alive while cv::line draws
  through a shallow Mat. In the inspected cv_bridge/src/cv_bridge.cpp
  lines 299 and 439–455, matching bgr8 and native byte order allow
  toCvShare to expose the original bytes through a const_cast. A draw
  can change another reader's pixels or fault on read-only memory.
  Conversion takes the copy path. Use toCvCopy before drawing. This
  alias also exists with ordinary shared images. C never sees a mutable
  Buffer call here. BEVDet and BEVFormer clone immediately, and VAD
  reads a view then converts or clones before processing.

Reproduce the shallow Mat behavior with the prepared cow include tree
(v from standalone/cow/README.md), stock BUFFER_INCLUDE and OpenCV 4.
Run from the experiment repository root.

```bash
g++ -std=c++17 -O3 -I"$v/include" -I"$BUFFER_INCLUDE" $(pkg-config --cflags opencv4) experiments/rmw-agnocast/standalone/cow/overlay.cpp -lopencv_imgproc -lopencv_core -o "$v/overlay"
"$v/overlay"
```

OpenCV 4.6.0 reported peer_green=255 with a shallow Mat and 0 with
clone. Both draws changed the output. This models the matching-format
bridge path with writable local bytes. It does not run YabLoc or write
to a transport mapping. Keep C opt-in.

## 2026-12-13 — Discover option B payloads through C++ introspection

Use the stock Lyrical generated messages, default allocator and C++
introspection libraries. This local probe uses the previous view class
as a stand-in for an immutable loan. The collector knows no message
names. It visits initialized submessages, including sequence elements,
and selects uint8 Buffer fields using is_rosidl_buffer_. Typed addresses
serve as an independent check of the slots and their order.

From the experiment repository, point d at the exported Lyrical prefix
(build/standalone/distro in the replay workspace) or a matching install.

```bash
d=/opt/ros/lyrical
e=experiments/rmw-agnocast/standalone
t=$(mktemp -d)
includes=()
for dir in "$d"/include/*; do includes+=("-I$dir"); done
g++ -std=c++20 -O3 "${includes[@]}" -I"$e/road" "$e/negotiation/fields.cpp" -L"$d/lib" -Wl,-rpath-link,"$d/lib" -l{sensor_msgs,stereo_msgs,visualization_msgs,std_msgs}__rosidl_typesupport_introspection_cpp -o "$t/fields"
LD_LIBRARY_PATH="$d/lib" "$t/fields"
```

GCC 13.3 passed at -O3 and with -fsanitize=address,undefined
-fno-omit-frame-pointer added. LeakSanitizer could not inspect threads
in the sandbox, so the same sanitized executable ran outside it.
String and empty MarkerArray yielded zero slots. PointCloud2, Image
and DisparityImage each yielded one. Two markers yielded four slots
in texture and mesh order. Each view retained the original address,
message copies owned independent CPU bytes and clearing the original
released the last owner.

The Agnocast device was absent. This checks local field placement only.
Next reconstruct sequence sizes and other metadata before attaching
views, validate the payload count and retain a real IPC loan across
reader destruction. Keep C and serialized subscribers on the CDR path.

## 2026-12-13 — Option B implementation and plugin deferral

Resume from the generic CDR control. Keep option C isolated. Use agnocast
as the backend identifier. The agnocast_buffer package implements
BufferImplBase for immutable host bytes. The RMW constructs it locally
from a retained loan. Request agnocast explicitly, or any only when the
caller handles all backends. Keep CPU as the default. Message copies
materialize independent writable storage.

Defer a pluginlib BufferBackend until another RMW needs to exchange
Agnocast descriptors independently. Queuing a descriptor alone failed
to pin the destination loan in the earlier delayed-reader test. See
“Reserve the destination loan before descriptor publication” above.
The RMW already owns the queue and registration lifetime. Revisit a
plugin only with a policy for delayed take, lost descriptors, peer exit,
bounded reservations and CPU fallback. Local RMW delivery needs no
plugin registration or separate reservation service.

C++ publication copies the non-payload fields into a local generated
message, serializes that metadata and copies each Buffer into the
publisher pool. The /buffer_v1 route separates this layout from /cdr_v1.
All payloads in a sample share one retained reader loan. A view can
therefore keep sibling fields and route registrations alive. C and
serialized publications carry complete CDR and yield CPU storage.
Serialized readers of split frames reconstruct CDR in the reader.
No end-to-end zero-copy or performance claim follows.

Reproduce with the Stage 1 stripped Lyrical environment and A2 transport,
adding src/agnocast_buffer to the colcon paths before src/rmw_agnocast.
Use Clang 21 Release, one job, BUILD_TESTING=ON and the 2.4.1 hook.
Run the suite in src/rmw_agnocast/test/README.md and the generic Python
case in experiments/rmw-agnocast/standalone/negotiation/README.md.

The desktop UID passed 18/20. concurrent_clients and topic_domain failed
to watch the graph. A probe could create only two inotify instances
before EMFILE. Repeating the expanded suite with an isolated container
UID passed 20/20 with no skips. The nested MarkerArray test checks equal
payload addresses across explicit and any subscriptions, CPU and serialized
readers, changing sequence lengths, private edits, forwarding, serialized
replay and a retained 1 MiB payload after subscription teardown. The
mixed Python check received 1, 2, 2 and the C++ echo comparison passed.
Minimum host MemAvailable across builds and checks was 12965 MiB.

Next measure the added metadata and recorder work against the CDR control
and the specialized baseline. Stress cancellation and stalled consumers
before adopting the layout outside this branch.

## 2026-12-13 — Generic host views on the recorded Universe road graph

Compare option B on b65140300 plus the working implementation with
fcd53663f (specialized PointCloud2) and d022a69e6 (generic CDR).
Reuse the archived native build in the IPC replay tree as a separate
reference. No native API was restored to agnocastlib. All runs used
Clang 21 Release -O3, a single laptop and the 2.4.1 hook and driver.
Use the Stage 1 road fixture, C++ source, 285 triples, coarse 0.50 m grid,
three crops, concatenation, clustering, tracking, gyro odometry, stop
filter and a concurrent local MCAP recorder. Each arm ran twice.
Native used bundled CIE and handed off to Cyclone DDS. The three RMWs
used standalone CIE and continued through the same selected RMW.

The replay scratch directory is build/early/generic/compareB in the IPC
replay workspace. Keep the separate base, cdr and option-b installs
under build/early/generic. Use the Stage 1 C++ adapter for the first two.
For option B rebuild only the crop and sync adapters and the handoff
using the same colcon object flags and link inputs. Replace the old view
cast with agnocast_buffer::try_share and request agnocast at sync and
handoff. Crop already accepts any and checks the backend. Mount the two
rebuilt libraries only for option B. The source and handoff processes
share the same executable within each arm. Check the loaded RMW prefix
and hook in drive.py. Use the stripped Lyrical container for RMW replays.
Use the full environment for MCAP readback and the archived native graph.

Run serially with the existing memory guard. Set LYRICAL_ROOT to the
exported Lyrical filesystem, BUFFER_BENCHMARK_ENGINE=docker and
BENCH_ROAD_CIE=1. The scratch commands below require fresh result paths.

```bash
v=build/early/generic/compareB
bash "$v/native.sh" 1
bash "$v/rmw.sh" base-1 cdr-1
experiments/buffer/run-lyrical.sh python3 "$v/adapters.py"
bash "$v/rmw.sh" option-b-1
bash "$v/remaining.sh"
```

The remaining order was CDR bulk, option B, CDR, CDR bulk, specialized
and native. The ordinary CDR fixture uses per-point iterators. The
extra CDR control sets SYNC_BYTE_INPUT=1 to run the same bulk XYZIRC
conversion on owned CPU data. The counters must show 855 owned inputs
for this control and 855 views in each shared arm.

Pool both runs including the first frame. Measure readable and private
copy completion from immediately before the first of three publications.
Tracking starts before preparing the private source clouds and includes
the handoff. CPU is the mean cgroup CPU seconds during each replay.
Use local timings to compare native because its downstream middleware
differs. Times below are median / p95 in milliseconds.

| Arm | Readable | Copy complete | Tracker | CPU s |
| --- | --- | --- | --- | --- |
| Native + bundled CIE | 2.477 / 5.834 | 2.617 / 6.019 | 25.687 / 34.043 | 11.114 |
| PointCloud2 | 3.808 / 5.932 | 4.027 / 6.468 | 23.487 / 30.499 | 10.867 |
| CDR | 8.211 / 12.103 | 9.068 / 13.030 | 30.187 / 38.163 | 12.670 |
| CDR bulk | 7.096 / 11.372 | 7.942 / 12.394 | 29.931 / 37.979 | 12.617 |
| Option B | 2.746 / 5.913 | 2.876 / 6.355 | 22.474 / 29.975 | 10.389 |

All ten MCAP readbacks passed with 285 clouds and 825 reference paths
each. Live cloud, cluster and tracker coverage was complete. Every
payload passed the crop CRC check allowing sensor concatenation order.
The scratch summary.py checks the per-frame cloud width, detection and
track counts against native with timestamps aligned. All matched.
The native input audit released 855/855 owners on each run.

Option B reached 1.11x / 1.01x native for readable and 1.10x / 1.06x
for copy completion. Its medians were 2.781 and 2.692 ms versus native
2.520 and 2.434. The specialized medians varied from 4.378 to 2.809 ms.
Avoid claiming a reliable speedup over that implementation. The first
frame was the slowest in every run. Option B took 27.92 and 28.22 ms
versus native 8.12 and 9.08 ms. The copy-only p95 was 0.964 ms versus
0.243 ms native. Investigate these separately if startup or private
handoff tail matters. The publication of all three clouds took 0.219 ms
median with B versus 1.428 ms with CDR bulk. The conversion algorithm
alone cannot explain the observed gap.

Minimum host MemAvailable was 14678 MiB including the adapter build.
Native cgroup peak reached the 1900 MiB limit once, then 992 MiB.
Option B peaked at 971 and 967 MiB. No memory advantage inferred.
This single-host replay does not qualify default CPU-only consumers,
other graphs, long-held views or fine-grid pressure.

## 2026-12-13 — Qualify option B for the same-host pilot

Use the previous Release prefixes and isolated test UID. Add buffer_pressure
to the RMW CTest suite. In the second field's to_cpu() throw bad_alloc
after copying the first 1 MiB field into the publisher pool. Check
RMW_RET_BAD_ALLOC and that the thread has left shared allocation mode.
Alternate 128 such cancellations with 128 valid publications. Wait for
each valid admission, take the first and leave the rest unread until
the end. Check KeepLast(4) delivers only 125 through 128. Destroy the
subscription, wait for publisher process exit, read the retained first
payload and drop its last shared pointer on a different thread.

All 21 contract tests passed. Repeat the Buffer subset using the test
README and CTest arguments `-R '^buffer_' --repeat until-fail:10`.
All 30 invocations passed, including 1280 injected cancellations.
The weak owner expired after final release and the runner observed
shared pool cleanup. These checks do not establish a leak bound for
unlimited application retention.

Reuse the preceding compareB replay environment. cpu.sh selects the
RMW prefix before disabling adapter opt-in, with SYNC_BYTE_INPUT=1
for both implementations. fine.sh keeps opt-in and changes the grid
to 0.25 m. Compare each pair by unshifted timestamp, cloud width,
detection count and track count. Verify MCAP and live coverage with
the original road/check.py. Reproduction order in the scratch workspace:

```bash
v=build/early/generic/compareB
bash "$v/cpu.sh" option-b-cpu base-cpu
bash "$v/fine.sh" base-fine option-b-fine
bash "$v/fine.sh" option-b-fine2 base-fine2 option-b-fine3
bash "$v/pause.sh" base-pause
bash "$v/pause.sh" option-b-pause
```

Default CPU subscribers used 855 owned inputs on each arm. Both passed.
Readable median / p95 was 3.97 / 8.32 ms for B versus 4.93 / 8.33 ms
specialized. Tracker p95 was 32.21 versus 31.56 ms. Both specialized
fine runs and two of three B fine runs passed with all 285 frames,
825 reference paths, 6810 objects, 855 sync views and matching per-frame
signatures. Successful B fine runs reached 84.15 and 83.17 ms tracker
p95 versus 82.58 and 88.80 ms specialized.

Keep the first B fine run as a failure. After 252 frames the C++ LiDAR
and Python telemetry sources had simultaneous 6.64 and 6.71 second
gaps between starts. Both preceding publishes had completed in under
1 ms. The last 33 triples were emitted in 46 ms. Only 273 handoffs,
264 live clouds and 252 tracked frames arrived. The initial pause is
unexplained. The host clock monitor ran only on the three repeats and
observed a maximum sampling interval of 50.63 ms at a 50 ms target.

To reproduce catch-up pressure, pause.py stops only the two replay
source children after 252 sent triples for 6.6 seconds. Keep the rest
of the graph running and resume both without changing the schedule.
The normal coverage check remains enabled and is expected to fail.
The specialized and B runs delivered 270 and 269 handoffs respectively,
with 252 tracked frames each. Catch-up duration differed (69 and 33 ms),
so the single-frame difference cannot rank the implementations. Both
graphs lose samples when the source floods bounded queues. Minimum
host MemAvailable across the additional checks was 14863 MiB.

Decision: select option B to replace the PointCloud2 specialization in
the same-host pilot, with owned CPU delivery by default. Update all
processes together because the wire layout changed. Keep the plugin
deferred. The evidence covers paced operation on this laptop and
application-controlled retention. It does not qualify lossless burst
delivery or a vehicle deployment. Track cold-start latency, interruption
recovery and sustained load on the target system separately.

### Option B production branch promotion

Built the standalone copies of agnocast_buffer and rmw_agnocast in a fresh
Lyrical Release overlay (Clang 21, one job, build/early/generic/standalone-b)
on the matching patched rclcpp and A2 agnocastlib underlays. The two
repositories share package trees 862206d90784 and 325c87711cec respectively.
All 21 contract tests passed with /dev/agnocast. The negotiation fixture
verified C++ to Python, Python to C++ and serialized delivery to Python.
Minimum host MemAvailable during the build and these tests was 15407 MiB.

Checked the rehearsal build and staging scripts with bash -n and ran
stage.sh against the example and schema inputs. Both staged packages
matched their sources. The full workspace rebuild and historical four-stack
replay were outside this promotion check. The replay instructions pin the
older implementation required by those fixtures.

### Private RMW source layout

Moved all 12 implementation files and six private headers under
src/rmw_agnocast/src. Only reader_failure_check needs the private include
path. The rmw_agnocast namespace distinguishes middleware state from
agnocast transport objects. Older experiment patches still target their
original revisions.

Rebuilt agnocast_buffer and rmw_agnocast in a fresh Lyrical Release
overlay (build/early/generic/layout, Clang 21, one job) with the same
underlays as the promotion check. Ran the package contract suite with
the real driver and heap hook. All 21 tests passed. Compared the sorted
rmw_* names from nm -D --defined-only on librmw_agnocast.so against
standalone-b. All 97 names matched. Private C++ symbols changed.

### Missing heap hook at startup

Rebuilt the layout overlay after refining the rmw_init diagnostic.
In Lyrical Docker with RMW_IMPLEMENTATION=rmw_agnocast, ran the package
api_check /probe and Python rclpy.init() followed by rclpy.shutdown().
Repeated each with LD_PRELOAD unset and with the matching hook, both
with and without Docker --device=/dev/agnocast. The host driver stayed
loaded. Without the hook both clients reported the new LD_PRELOAD
guidance regardless of device visibility. The uncaught C++ exception
caused SIGABRT and Python exited 1. With the hook, hiding the device
produced the Agnocast device error and exit 1 in both processes. Both
succeeded with both prerequisites. All 21 contract tests passed.

### Gateway configuration cleanup and direct publisher ownership

The gateway now accepts a single deployment schema with an explicit
dynamic_discovery boolean. A positional CLI invocation still starts one
fixed route. Updated the ownership fixtures to submit one-entry deployments.
Renamed endpoint nodes and the discovery exclusion together. The runtime
checks the RMW identifier. The network test inspects the live native
worker's mapped libraries to detect a Cyclone dependency. The first test
revision confused a sink with the destination worker and read a removed
type field in the inferred case. The corrected check selects the worker
by direction and keeps the expected type independently of the route file.

Install rmw_agnocast and rmw_agnocast_gateway together because they share
the renamed recovery lease variable. The writer owns TypeErasedPublisher
directly and shares the node name helper with the reader. No route or
payload layout changed.

Rebuilt agnocast_buffer, rmw_agnocast and rmw_agnocast_gateway with
BUILD_TESTING=ON, Release, Clang 21 and one job in the layout overlay.
Used the matching A2 transport, patched rclcpp and released hook. All 21
RMW tests passed in stripped Lyrical. For network tests use the full
Lyrical runtime with both network RMWs and the discovery messages sourced.
Both gateway CTest targets, islands/check-policy.py and all five
plugin-comparison/check_destination_frame.py cases passed with
BENCH_DESTINATION_WORKER set to the installed export_destination.

With TEST_GATEWAY_EXECUTABLE and TEST_HEAPHOOK pointing to the installed
program and hook, loopback Cyclone and ROS_DOMAIN_ID=175, run from
experiments/rmw-agnocast with a fresh output path for each command.

```bash
python3 manual-gateway/network-check.py /tmp/ab-network
python3 manual-gateway/group-check.py /tmp/ab-groups
RMW_IMPLEMENTATION=rmw_cyclonedds_cpp python3 manual-gateway/ownership.py /tmp/ab-owners
RMW_IMPLEMENTATION=rmw_cyclonedds_cpp TEST_OWNER_CRASH=crash python3 manual-gateway/ownership.py /tmp/ab-crash
TEST_RACE_NETWORK=rmw_cyclonedds_cpp python3 islands/cold-race.py /tmp/ab-cyclone
TEST_RACE_NETWORK=rmw_zenoh_cpp python3 islands/cold-race.py /tmp/ab-zenoh
```

Each of eight network cases delivered 20/20 and passed the native worker
isolation check. All four three-route groups delivered 60/60. Manual and
automatic ownership each delivered 40/40. All twelve discovery elections
passed. Killing the automatic owner produced one replacement and resumed
delivery after 526.3 ms. The receiver saw 220/240 in order without
duplicates. Recovery does not replay outage traffic. The tests used one
laptop and private Docker IPC. Minimum host MemAvailable was 15570 MiB.

### Stage C — remove client library links from the IPC and RMW libraries

The trimmed transport needed only QoS fields and a logger. Pass a resolved
rmw_qos_profile_t and use rcutils named logging. The RMW now owns temporary
serialized buffers with rmw_serialized_message_init/fini. For C clients,
look up the generated C++ library in the interface package's ament prefix
and retain it on the endpoint while its ROSIDL callbacks are in use.
This relies on the Lyrical package/module/type naming and Linux lib layout.
Build both libraries together because the publisher and subscription
constructor signatures changed. The C++ client loan patch remains necessary
for retained subscription loans. The gateway's C++ worker still uses rclcpp.

For a fresh Lyrical production check, use the experiment toolchain (Clang
21, GCC 15 headers, one job), the matching device and released hook.
The equivalent checkout build from the experiment root is

```bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export CMAKE_BUILD_PARALLEL_LEVEL=1
colcon build --paths src/agnocast_buffer src/core/agnocast/src/agnocastlib src/rmw_agnocast --executor sequential --build-base build/stage-c/obj --install-base build/stage-c/install --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_DISABLE_FIND_PACKAGE_rclcpp=TRUE -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,defs
source build/stage-c/install/local_setup.bash
ldd build/stage-c/install/agnocastlib/lib/libagnocast.so
ldd build/stage-c/install/rmw_agnocast/lib/librmw_agnocast.so
```

The run used matching staged sources in build/early/generic/stage-c.
Neither dependency tree contained librclcpp or librcl. A Python String
roundtrip checked both library paths and the absence of librclcpp.so
in /proc/self/maps. Configured separate test prefixes with BUILD_TESTING
on, normal package discovery and the patched rclcpp overlay. The driver
IPC test and all 21 RMW contract cases passed. Repeated the mixed
MarkerArray test including serialized input, the eight startup checks
and the eight gateway network cases from the previous entries. All
passed and each network case delivered 20/20. Minimum host MemAvailable
was 15725 MiB. No full Universe replay or multi-host run.

The upstream Agnocast library still exposes rclcpp::QoS and native ROS
node and executor APIs. A reusable lower-level transport would require
a separate upstream design preserving those APIs.

### Stage C production decision — hold after Universe regression

Compared the pushed A/B baseline (98204b797, standalone 0670fcd) with
the uncommitted Stage C Release libraries. Verified the staged sources
against both revisions. Reused the option B comparison adapters, standalone
CIE, recorded inputs, 285 triples, normal QoS and the same Universe binaries.
Select each pair of RMW and transport prefixes in LD_LIBRARY_PATH before
preloading the hook. Check the mapped paths for both libraries in the
driver and workers. Keep the option B adapter selection independent of
the library prefix. Use road/check.py with 285 after each launch,
including MCAP readback. The scratch drivers in build/early/generic/stage-c
were adopt-fine.sh and adopt-cpu.sh. Run serially, with layout for A/B
and stage-c for the candidate. Fine order was A/B then C, C then A/B,
C then A/B. CPU order was C then A/B and A/B then C.

All six fine-grid runs recorded 285 clouds and 825 reference paths.
Each synchronizer used 855 views. The three baseline runs and first C
run matched per-frame width, detection and track counts. C runs two
and three each returned 284 cluster and tracker results. The missing
one-based frames were 269 and 265. Track counts also differed from the
baseline on 9 and 12 subsequent frames, respectively. Exclude both
failed runs from latency comparisons. The next cloud callback ran before
the previous cluster result arrived in both cases. The cluster input
uses KeepLast(1), but the traces do not prove where it lost a sample.

All four coarse CPU runs used 855 copies and matched all frame signatures.
In run order within each implementation, baseline vs C readable medians
were 4.14/4.15 vs 5.38/5.59 ms, copy completion medians 4.58/4.36 vs
5.49/5.72 ms, tracker p95 38.86/39.43 vs 46.35/47.42 ms and total CPU
12.05/12.32 vs 12.94/13.27 s. Minimum host MemAvailable was 15499 MiB.
The laptop was under other load and CPU temperatures reached 96.5 C.
These comparisons do not isolate a dependency change as the cause.

Keep A/B in production. Next isolate the transport and RMW changes
with an ABI-compatible intermediate build, check a baseline-versus-
baseline control and trace cluster input publish, take and completion
under comparable CPU conditions before reconsidering promotion.

### Stage C production decision after cooldown

Adopt the paired transport and RMW change for the same-host pilot.
The previously observed slowdown and missed cluster outputs did not
repeat under the conditions below. Retain the two earlier failed runs
as unresolved evidence for sustained load. Cooling was not isolated
from background load, so the experiment cannot establish causation.

Reused the identical Release binaries, library path checks, three-LiDAR
input, standalone CIE and unmodified QoS from the preceding comparison.
The scratch runner build/early/generic/stage-c/cool/run.py called the
same adopt-cpu.sh and adopt-fine.sh scripts. For reproduction, use A
for the A/B baseline and C for Stage C. Run CPU A A C, fine A C C A,
then CPU C A. The first CPU A is a control. Wait at least 15 seconds
between runs and check k10temp Tctl each second for at most 50 seconds,
targeting 86 C or lower before starting. All repeats met this target
at 15 seconds. Start temperatures were 75.25–84 C. Minimum host
MemAvailable was 16323 MiB.

Sample host CPU busy time from /proc/stat, Docker cgroup cpu.stat,
Tctl, MemAvailable and mean scaling_cur_freq across logical CPUs at
one-second intervals. Between first and last send, run averages ranged
from 83.05 to 90.32 C and 2.90 to 3.56 GHz with an estimated 0.68–1.05
other busy cores. Sampled Tctl peaked at 92.63 C in those intervals.
These host readings cannot identify the clock of a particular callback.

Every replay passed MCAP and live coverage with 285 clouds, 285 cluster
and tracker results and 825 reference paths. Within each workload all
timestamps after shift removal, cloud widths, detection and track counts
matched. Fine runs had 855 input views, CPU runs 855 copies. No retries.
The initial two identical CPU baselines differed by 22% in readable
median. The table gives individual runs in order within each arm.
Latency is in milliseconds and CPU time in seconds.

| Input and arm | Readable median | Copy done median | Tracker p95 | CPU |
| --- | --- | --- | --- | --- |
| CPU A control | 5.42 | 5.54 | 33.27 | 11.19 |
| CPU A | 4.42 / 5.31 | 4.57 / 5.47 | 30.62 / 33.52 | 10.87 / 11.38 |
| CPU C | 5.01 / 3.72 | 5.21 / 4.16 | 31.36 / 32.43 | 10.98 / 11.23 |
| Fine A | 2.60 / 2.55 | 2.73 / 2.68 | 78.92 / 79.61 | 19.31 / 19.16 |
| Fine C | 2.63 / 2.61 | 2.74 / 2.71 | 80.10 / 79.51 | 19.24 / 18.96 |

Rebuild both libraries together because the C++ transport constructors
changed. Keep the patched client overlay for shared loan retention.

### Stage D — private service request and reply frames

Compared with 8f1afe5b7, services no longer use std_msgs/String as a
binary envelope. A single loan contains the request ID and length, the
existing sample header and inline CDR. The reader keeps that loan alive
while decoding outside the context lock. Timestamps now reflect publication
and queue admission. Sending still copies serialized bytes into the loan.
The service hash stays in the route. A new frame tag separates versions
even on raw and timed routes.

Used the Stage C Lyrical Docker setup with the same hook, kernel module,
patched client overlay, Clang 21 Release and one job. Built agnocast_buffer,
agnocastlib and rmw_agnocast in fresh prefixes with BUILD_TESTING=OFF,
CMAKE_DISABLE_FIND_PACKAGE_std_msgs=TRUE and CMAKE_DISABLE_FIND_PACKAGE_rclcpp=TRUE.
Checked both libraries with ldd for missing libraries and dependencies on
std_msgs, rcl and rclcpp. None appeared. Python pub/sub passed. Rebuilt
with testing enabled and both discovery restrictions removed. The IPC
test and all 21 RMW cases passed, including two clients with two outstanding
requests each, lease recovery and timed QoS. Mixed-language Buffer checks
passed. The tested package matched both working trees byte for byte.

Additional local probes exercised 96 calls from 12 successive Python
clients to a C++ server, get_parameters, and 1,100 calls in reverse
with 8 KiB replies. The Python server harness needed to catch rclpy's
ExternalShutdownException on intentional SIGINT. The rerun exited cleanly.
Direct rmw_send_request/take_request/send_response/take_response checked
100 varying replies for exact payloads, matching GUIDs and sequence numbers,
and ordered nonzero timestamps. Cross-version clients in either direction
timed out waiting for a server after three seconds as intended.

For timing, source the same client overlay and select one RMW install
in both shells. Use RMW_IMPLEMENTATION=rmw_agnocast and the packaged hook.
Build the probe once per block, then switch only the runtime libraries.

```bash
cmake -S experiments/rmw-agnocast/standalone -B build/service-probe -DCMAKE_BUILD_TYPE=Release
cmake --build build/service-probe --target service_timing -j1
LD_PRELOAD="$AGNOCAST_HOOK" build/service-probe/service_timing server /bench 8
# In the second shell
LD_PRELOAD="$AGNOCAST_HOOK" build/service-probe/service_timing client /bench 8
```

Stop the server after each client. Use 8 then 65536 bytes with C D D C
D C C D, then reverse both orders. The first block used the service test
compiler and linker flags, the second the explicit CMake target. Each
pair ran 100 warmups and 1,000 checked sequential SetBool calls. Medians
of eight per-run statistics in microseconds follow.

| Reply bytes | C median | D median | C p95 | D p95 |
| --- | ---: | ---: | ---: | ---: |
| 8 | 30.19 | 29.78 | 35.39 | 35.69 |
| 65536 | 37.70 | 36.19 | 46.91 | 46.61 |

Large-reply p95 ranged from 42.84 to 50.85 us on C and 40.40 to 59.94
on D. Prefer the simpler dependency and ownership model. These laptop
measurements do not establish a consistent tail improvement.

### Stage E — blocking wait reuse and callback registration

Used the Stage D Lyrical environment, Clang 21 Release, one build job,
matching kernel module and packaged hook. Rebuilt separate test-off and
test-on overlays as for Stage D. Minimum host MemAvailable was 16325 MiB.
The optional direct topic selector still controls initial admission.
A mixed wait set now owns a single eventfd from first use to destruction.
Before blocking, discard accumulated wake tokens and recheck readiness
under the context mutex. Immediate polls consume tokens during ppoll.
The deployed RMW no longer reads AGNOCAST_RMW_REUSE_WAIT_FD. Ready route
selection was already unconditional. The current Path smoke profile sets
only the topic selector. Keep historical flags for the pinned full replay.

Build the timing probe in the experiment checkout and switch the sourced
RMW overlay between arms. Use RMW_IMPLEMENTATION=rmw_agnocast and the
absolute AGNOCAST_HOOK from the contract suite.

```bash
cmake -S experiments/rmw-agnocast/standalone -B build/wait-probe -DCMAKE_BUILD_TYPE=Release
cmake --build build/wait-probe --target wait_timing -j1
export AGNOCAST_RMW_POLL_TOPIC=/wait_input
LD_PRELOAD="$AGNOCAST_HOOK" build/wait-probe/wait_timing
unset AGNOCAST_RMW_POLL_TOPIC
LD_PRELOAD="$AGNOCAST_HOOK" python3 experiments/rmw-agnocast/standalone/check-idle-reader.py
```

On 25e5f136c compare the unset, 1 and drain values of
AGNOCAST_RMW_REUSE_WAIT_FD. Then compare unset, Stage E and drain.
Run all six permutations per block. Each launch measures 20,000 empty
polls after 200 warmups, then 5,000 waits through take after 200 warmups
on two threads in one process. CPU includes sender and warmup. Medians
of launch statistics in microseconds follow. These are local handoffs,
not interprocess or Universe latency.

| Block | Policy | Empty | Wait median | Wait p95 | CPU per handoff |
|---|---|---:|---:|---:|---:|
| 1 | Per wait | 3.35 | 12.63 | 16.05 | 19.15 |
| 1 | Reuse | 0.70 | 11.45 | 14.03 | 18.61 |
| 1 | Drain | 1.64 | 10.99 | 14.12 | 17.31 |
| 2 | Per wait | 3.33 | 12.36 | 16.23 | 19.35 |
| 2 | Stage E | 0.69 | 11.36 | 14.78 | 17.73 |
| 2 | Drain | 1.65 | 10.75 | 13.42 | 16.81 |

Registration of a new-message callback starts a worker on a direct reader.
It stays alive after callback removal. The IPC test, all 20 current RMW
tests, mixed C++/Python Buffer checks and production dependency checks
passed. Replaced three policy cases with one lifetime test and a handoff
from a wait set to EventsCBGExecutor and then SingleThreadedExecutor.
The handoff passed 20 further repetitions. The smoke script passed bash -n.
The full historical replay was not run.

A separate one-object experiment replaced the selector in reader.cpp
with `direct = !rpc && !deadline && !admission_loss;`. It passed 18 tests
excluding the two explicitly requiring background injection. The idle
reader probe exposed a regression. Publish eight integers at depth four,
wait 250 ms, exit the writer and only then spin the reader. Three paired
runs retained 4 through 7 with normal background admission and nothing
with automatic direct reception. The same outcome appeared in an earlier
three pairs. agnocast_ioctl_remove_publisher deletes entries without a
subscriber reference. An eventfd wake does not establish that reference.
Keep automatic direct selection out of production. The opt-in mode still
requires the writer to remain alive until the reader acquires its data.

#### Stage E adoption

Adopt descriptor reuse and the one-way callback handoff. Keep direct
reception opt-in. For one focused Universe check, use the Stage C cooldown
procedure with the Stage E Release prefix and the fine three-LiDAR graph.
Set AGNOCAST_RMW_POLL_TOPIC=/perception/cloud in the replay shell before
launching adopt.py paired with 285 groups. Use standalone CIE, the
option-b Buffer inputs and the released hook. Run road/check.py on the
output with 285 expected groups. The scratch run was stage-e-cf0.
The launcher verified the staged library paths. Live results contained
285 clouds, 285 cluster outputs, 285 tracker outputs, 825 gyro and 825
stop-filter outputs. MCAP verification found 285 clouds and 825 references.
Tracker median and p95 were 58.80 and 81.37 ms. This single run checks
delivery and recording. It has no paired control for latency claims.

### Stage E regression and comparisons after adoption

[Results and per-launch CSVs](../rmw-agnocast/standalone/workload-results/stage-e-3af78acec/README.md)
cover 3af78acec, standalone 9bc83d1 and Stage D 25e5f136c. The source
directories matched the previously built Release packages, including the
transport, Buffer backend and gateway. Used the Lyrical container setup
above. Ran one graph at a time with the host memory monitor, no container
swap, 512 MiB for focused runs and 1900 MiB for the road graph. Used the
existing test overlays in the a39a35878 replay workspace. The old full
four-stack launcher requires a retired PointCloud2 layout. Use the
generic Buffer road fixtures instead of treating that suite as current.

The scratch root is build/early/generic/stage-e/regression. In that
provisioned workspace, tests.sh runs the production dependency checks,
CTest contracts, mixed Buffer readers, delayed take, cross-language
services, the Stage A/B gateway checks and both Stage D/E probes. Use
the Stage E commands above for wait_timing, alternating D default,
E and D drain in all six orders. For SetBool use D E E D E D D E at
each size. The gateway is the matching layout build with the Stage E
runtime, ROS domain 175 and loopback network peers.

Use the recorded three-LiDAR setup from option B qualification. For D
and E select the respective pair of transport and middleware libraries,
check process maps, and keep the generic crop, sync and handoff adapters
identical. For native, Cyclone DDS and Zenoh use road/run.sh with 285
groups and the coarse grid, adding network-edge to the two network arms.
Set BENCH_ROAD_CIE=1. For direct polling export AGNOCAST_RMW_POLL_TOPIC
as /perception/cloud before launching the graph. Use road/check.py on
each run. Keep failed recordings, checksum successful bags before
reclaiming the temporary MCAP, and compare signatures after removing
the timestamp shift. The scratch commands in run order were

```bash
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
r=build/early/generic/stage-e/regression
BUFFER_RUNTIME_ONLY=1 bash "$r/tests.sh"
python3 "$r/replay.py" native-coarse-1 d-coarse-1 e-coarse-1 cyclone-coarse-1 zenoh-coarse-1
python3 "$r/replay.py" zenoh-coarse-2 cyclone-coarse-2 e-coarse-2 d-coarse-2 native-coarse-2
python3 "$r/extra.py" old-coarse-1 e-coarse-3 epoll-fine-1 dpoll-fine-1 old-coarse-2
bash experiments/buffer/run-lyrical.sh --stripped python3 "$r/build-path.py"
BUFFER_RUNTIME_ONLY=1 bash "$r/path.sh"
python3 "$r/replay.py" native-coarse-3 d-fine-1 e-fine-1
BUFFER_RUNTIME_ONLY=1 bash "$r/reverse-path.sh"
```

Use fresh output names on replay. extra.py inserts cyclone-coarse-3
before the last archived build. The Path binary links native Agnocast
directly. Keep that executable for native only. For ROS arms build the
same Path source with the native includes, overload, native and bundled
executor branches removed, relinking with the Release standalone CIE
flags without libagnocast.so. Use path-case.py to verify messages,
addresses, the loaded RMW for Agnocast and the observed frequency. Run
10 and 50 Hz with native, D direct, E direct, E ordinary, Cyclone and
Zenoh, then reverse both orders. Poll on /path_latency.

All five Stage E road launches passed. The local coarse median gap
against native remains open and was also present on D. The tracker and
CPU results do not show a similar gap. The recorder callback handoff
fixed the direct-mode startup failure reproduced on D. No middleware
or QoS changes were made for this regression.

### Stage E coarse replay — isolating heap trimming

The same archived Option B binary produced 5.227 and 3.115 ms readable
medians on replay after previously measuring 2.781 and 2.692 ms. Stage D
already measured 5.23 ms. In the first fast B and slow E traces, the three
publishes took 0.218 and 0.209 ms median, the interval from publish return
to readable took 2.533 and 4.929 ms, and the final private copy took 0.104
and 0.097 ms. The coarse run uses background notification.

Reused the earlier glibc flip probe in the isolated Lyrical Docker workspace
with the generic agnocast_buffer::try_share path and Clang 21 Release.
Local scratch commands with the replay environment and fresh output paths:

    q=build/early/generic/stage-e/diagnose
    bash experiments/buffer/run-lyrical.sh --stripped python3 "$q/probe.py"
    python3 "$q/replay.py" e-coarse-default e-coarse-forward e-coarse-reverse

Count thread minor faults with getrusage across synchronizer processing and
around the append subset. Match cloud stamps to the edge CSVs. Exclude five
warmups. Default measured 5.183 ms readable median and 1,339.5 median
processing faults. For both controlled replays fix M_MMAP_THRESHOLD at
8 MiB and alternate M_TRIM_THRESHOLD between 128 KiB and disabled in
35-frame blocks (01101001 and its inverse, 1 retains memory). Changes
apply only inside the synchronizer process.

| Policy | Readable median / p95 ms | Copy complete median / p95 ms | Median processing / append minor faults |
| --- | --- | --- | --- |
| 128 KiB | 4.748 / 6.969 | 4.881 / 7.750 | 914.5 / 485 |
| Retain | 3.087 / 4.638 | 3.214 / 5.124 | 0 / 0 |

Retention improved 257/280 paired readable latencies, median paired saving
1.524 ms. Each replay had 855 views, zero input copies, 285 cloud,
cluster and tracker outputs and 825 gyro and stop outputs. Relative stamps,
widths and cluster/tracker counts matched regression e-coarse-1.
This demonstrates sensitivity to allocator policy, with possible carryover
between blocks. The initial cause of differing default heap states remains
open. Investigate bounded synchronizer scratch reuse before considering
process-wide allocator changes. No production changes.

### Stage E coarse replay — avoid the second XYZIRC cloud

In Universe's CPU CombineCloudHandler, process_input_cloud converts each
input into private XYZIRC storage. The sensor transform then copies it
with out = in before updating XYZ through output iterators. For the
scratch experiment move the unique conversion result to the transformed
pointer and skip assignment when the arguments alias. Leave motion
compensation, original shared inputs and published storage alone. A third
arm also saves one private conversion buffer per thread (data capacity
at most 2 MiB, only with synchronized per-sensor publishing off).

Use the preceding Docker setup and local scratch scripts in
autoware-buffer-clean. The build script applies change.py to the probe.
Keep default glibc policy. The same Release plugin selects each path
through SYNC_VARIANT via road.sh. Run in fresh output directories.

    q=build/early/generic/stage-e/reuse
    bash experiments/buffer/run-lyrical.sh --stripped python3 "$q/probe.py"
    python3 "$q/replay.py" eb-coarse-1 er-coarse-1 ei-coarse-1 ei-coarse-2 er-coarse-2 eb-coarse-2

Each row excludes five warmup frames for latency and thread faults.
CPU covers the whole graph replay. Latencies start before first publish.

| Run | Readable median / p95 ms | Copy complete median / p95 ms | Frames with ≥500 processing faults / 280 | CPU s |
| --- | --- | --- | --- | --- |
| eb original 1 | 5.069 / 6.606 | 5.260 / 6.858 | 233 | 12.04 |
| er in place + cache 1 | 2.889 / 4.247 | 3.018 / 4.793 | 15 | 11.21 |
| ei in place 1 | 2.922 / 4.448 | 3.010 / 5.496 | 18 | 11.19 |
| ei in place 2 | 2.924 / 4.846 | 3.036 / 5.889 | 18 | 11.41 |
| er in place + cache 2 | 2.982 / 4.754 | 3.097 / 5.398 | 15 | 11.58 |
| eb original 2 | 5.464 / 7.041 | 5.615 / 7.356 | 233 | 12.34 |

All six passed payload permutation and MCAP checks with 855 views, zero
input copies and 285 cloud, cluster and tracker messages each. The second
original run diverged at zero-based frame 148 (different valid sensor
order, 21 versus 22 clusters), with 12 fewer tracked objects in total
(6199 versus 6211). Cause unconfirmed. Both candidate arms matched the
reference counts per frame. Host available memory stayed above 16,100 MiB.
The first original cgroup peaked at its 1900 MiB cap. The second peaked at
964 MiB and reproduced the slowdown. Both originals had median 1339.5
processing faults versus zero in both alternatives.

Prefer testing a dedicated in-place transform helper without the cache.
This is an application experiment on the adapted coarse workload only.
No middleware, Universe source or allocator policy change was adopted.

### Stage E — validate the private XYZIRC transform across four stacks

Use the same local Lyrical Docker workspace as the coarse replay. Link
the Release (-O3, Clang 21) handler into each matching sync library
(native, ROS for CycloneDDS/Zenoh, generic Buffer for Stage E). Keep
the original output, motion compensation, worker setup and allocator.
Select the in-place path once on first transform via SYNC_INPLACE. Move
the private converted cloud, skip out = in on alias, then run the same
coordinate loop. No cache or fault counters. Check matrix_sync for the
actual library and switch. Use bundled CIE for native, standalone CIE
for the others. Local scratch commands with fresh output paths:

    q=build/early/generic/stage-e/matrix
    bash experiments/buffer/run-lyrical.sh python3 "$q/build.py"
    python3 "$q/replay.py" native-coarse-b native-coarse-i e-coarse-i e-coarse-b cyclone-coarse-b cyclone-coarse-i zenoh-coarse-i zenoh-coarse-b \
      zenoh-fine-b zenoh-fine-i cyclone-fine-i cyclone-fine-b e-fine-b e-fine-i native-fine-i native-fine-b
    python3 "$q-retry/replay.py" cyclone-fine-b cyclone-fine-i

Replay 285 groups per launch. Verify every width and payload CRC against
permutations of the three cropped sensors and read back the MCAP. Exclude
five warmups for timing. Subtract column 3 of edge-sent.csv from columns
2 and 3 of edge-received.csv matched by stamp. Tracker uses result.json
frame index 5 minus column 2 of edge-sent.csv. CPU covers the full graph.
Each cell shows original → in place, times in ms except CPU.

| Stack and grid | Readable median | Readable p95 | Copy complete median | Tracker median | CPU s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native coarse | 2.757 → 2.651 | 6.347 → 4.210 | 2.882 → 2.744 | 28.108 → 29.376 | 11.74 → 12.14 |
| Stage E coarse | 4.499 → 2.984 | 6.390 → 4.705 | 4.727 → 3.088 | 24.299 → 27.035 | 11.33 → 11.43 |
| CycloneDDS coarse | 12.699 → 11.852 | 17.116 → 16.446 | 12.822 → 11.966 | 35.120 → 35.691 | 14.77 → 14.59 |
| Zenoh coarse | 8.734 → 8.344 | 11.042 → 10.069 | 8.791 → 8.389 | 31.616 → 30.993 | 13.41 → 13.12 |
| Native fine | 2.292 → 2.189 | 5.601 → 3.491 | 2.382 → 2.278 | 54.895 → 54.414 | 19.78 → 18.87 |
| Stage E fine | 4.344 → 2.465 | 5.513 → 3.492 | 4.458 → 2.566 | 55.726 → 53.787 | 19.62 → 18.83 |
| Zenoh fine | 6.937 → 6.877 | 8.595 → 8.738 | 6.991 → 6.920 | 58.912 → 58.244 | 20.91 → 20.81 |
| CycloneDDS fine (repeat) | 12.667 → 10.827 | 15.395 → 13.923 | 12.803 → 10.915 | 67.197 → 64.121 | 23.25 → 22.29 |

17/18 runs passed including all nine in-place runs. First CycloneDDS fine
baseline reported 285 clouds but frames 0, 1 and 3 had the CRC and width
of cropped inputs 1 and 0 alone. Readable times of 83–86 ms fit the
80 ms timeout. Late versus dropped input remains unresolved. Preserved
its MCAP. Reversed that pair with unchanged binaries and timeout, both
passed. All eight complete pairs matched widths and cluster/tracker
counts by frame. Host available memory stayed above 16 GiB.

Stage E improved on 241/280 coarse and 267/280 fine frames. Its optimized
median was 1.13 times optimized native in both grids. Fine Zenoh improved
on only 125/280 frames and its p95 rose slightly. Coarse tracker median
rose for three stacks. One complete pair per condition supports further
testing of the simpler transform, with no general graph speedup established.
These replays use benchmark-adapted handlers and same-frame clouds.
Validate nonidentity and motion compensation separately before adoption.

### Universe CPU synchronizer — validate the in-place transform on ordinary ROS inputs

Isolated experiment/xyzirc-inplace at 3af78acec, package
src/universe/autoware_universe/sensing/autoware_pointcloud_preprocessor.
Extract the coordinate loop in combine_cloud_handler.cpp. Move the unique
XYZIRC conversion result and transform its points directly. Keep the
copying wrapper for motion correction and sensor-frame output. No cache,
middleware switch or benchmark instrumentation. Added one collector test
with a marked point, 90-degree yaw, translation and 2 m/s over 50 ms.
Check output XYZ, the reverse sensor-frame shift, stamp and unchanged
input. All 10 unit cases passed on the original handler first.

Used the Lyrical Docker workspace and local scratch directory below.
Copy the package to pre/ there. The scratch CMake project uses the
universe_sync_benchmark source list and dependencies with host views off,
GTest and a temporary component resource pointing to libuniverse_sync.so.
Source build/agnocast-lyrical/install/local_setup.bash and
build/universe-sync/install/local_setup.bash for the sensing interfaces.
Clang 21 Release, -O3, one job, rmw_cyclonedds_cpp.

    q=build/early/generic/stage-e/xyzirc
    bash experiments/buffer/run-lyrical.sh bash "$q/go.sh" "$q"
    bash experiments/buffer/run-lyrical.sh bash "$q/test.sh" "$q" concatenate_node_unit concatenation_info concatenation_diagnostics concatenate_node_characterization
    bash experiments/buffer/run-lyrical.sh bash "$q/component.sh" "$q"

Optimized results: 10 unit, 17 info, 11 diagnostics, 56 characterization
and 8 launch tests passed. No disabled GTests. Component container exited
cleanly. Compared the tested source copy to the isolated worktree.
This covers the CPU synchronizer only. The four-stack timing matrix used
the earlier switchable prototype. No production adoption or upstream PR.

Replaced the copying overload and helper with one transform_pointcloud
taking a mutable PointCloud2 reference. Motion correction now modifies
that same private cloud. Restore the sensor frame only after appending
the points and recording source metadata. Repeated the commands above
with the updated header and source in pre/. All 94 GTests and 8 component
tests passed, including AppliesMotionInOutputFrameWithoutChangingSensorInput.
The three_lidar.launch.py benchmark disables motion compensation and
synchronized output, so the extra copy savings remain unmeasured.

### Stage E receiver copy tail on the coarse grid

Reused the 3af78acec Lyrical matrix above, in-place first transform,
standalone CIE, CPU only, 1900 MiB Docker limit, one graph at a time.
Compare the ordinary fresh Cloud in road_handoff with a receiver-owned
Cloud resized to 3 MiB before spinning and reused after publish returns.
Both assign all fields and copy.data = bytes. Time from readable to
complete, split immediately before data assignment, and sample
getrusage(RUSAGE_THREAD) around that interval. Check stamp alignment,
byte lengths and inclusive p95 after five warmups. The handoff is a
benchmark consumer. The middleware and allocator policy were unchanged.

Local scratch in autoware-buffer-clean, fresh output names required:

    q=build/early/generic/stage-e/copy-probe
    (cd "$q" && g++ -O3 -pthread -include cstdlib probe.cpp -o probe && python3 host.py)
    bash "$q/replay.sh"
    python3 "$q/report.py"

For the host control feed the original 285 widths times 16 in frame
order to a worker copying from a resident 3 MB vector. Validate each
copy outside timing. Fresh and grow-on-demand vectors both incurred
over 400 minor faults on the same 20 frames as the original replay.
Pre-sizing and touching removed the bursts (0 faults after warmup).
Raising only the mmap threshold to 8 MiB in a separate fresh-vector
control increased total faults from 12,172 to 104,551.

Replay order E fresh, E warm, Zenoh warm, Zenoh fresh, then reverse.
Each pair below lists round 1 / round 2. E used the generic host view.

| Receiver | Copy p95 µs | Publish to private copy p95 ms |
| --- | ---: | ---: |
| E fresh | 868 / 952 | 4.318 / 4.794 |
| E warm | 189 / 165 | 4.747 / 4.180 |
| Zenoh fresh | 109 / 112 | 10.054 / 9.121 |
| Zenoh warm | 185 / 179 | 9.108 / 8.680 |

40 of 41 E fresh payload copies over 500 µs coincided with over 400
minor faults. Nine had involuntary context switches. Both E warm runs
had zero such slow copies. Destination growth explains the repeatable
tail. The fresh median difference and the underlying allocator state
in Zenoh remain open. No consistent end-to-end gain from reuse.

All eight launches passed live payload and MCAP checks (285 groups,
825 paths). E warm round 2 had 6,207 tracked objects versus 6,211.
Counts differed on zero-based frames 160, 161, 163 and 168. A different
valid cloud ordering at frame 157 preceded the divergence. Causality
is unresolved. Keep this run in copy timing, exclude from claims of
equivalent tracking. No production change.

### Stage E — reproduce the four tracker differences at frame 157

Use the preceding Stage E scratch workspace, same 285-group coarse replay,
and the experiment branch's road/compare-order.py. Compare fresh-e-coarse-i
against warm2-e-coarse-i with --data build/road. Of five differing cloud
CRCs only frame 157 changed the projected XYZ. Both orders occupied 2,280
cells. Two representatives moved, by at most 0.471 m.

Reuse the frame-150 orderstudy method above. Recover the three sensor
blocks from the received payload using per-stamp cropped sizes and the
unique matching permutation CRC. After validating the received cloud,
reorder only the benchmark projection input to the original fresh order
at every stamp. For swap, change just frame 157 from top/right/left to
top/left/right. Exercise fresh then reused destinations in opposite
orders. Record projected XYZ CRCs and compare sorted detection and track
XY positions per frame. Use new output names for repeats.

    q=build/early/generic/stage-e/copy-probe/order157
    bash "$q/run.sh"
    bash "$q/stable-run.sh"
    python3 "$q/audit.py"
    python3 "$q/compare.py"

Each reference run produced 6,211 summed tracks. Both swaps produced
6,207, matching the original deviation exactly. Only frame 157 changed
the projected checksum and detection positions. Two detections moved
approximately 0.002 and 0.333 m. Track positions or counts differed on
157, 158, 160, 161, 162, 163 and 168. Only 160, 161, 163 and 168 lost
one track each. With order fixed the two buffer modes agreed on every
projected checksum and all detection and track XY sets.

For stable-run select the nearest point to the cell center with float
bit-pattern tie breakers as above. Reverse the block order on all 285
frames for the second run. Projected CRCs, detection and track XY sets
matched throughout. Both totaled 5,924 tracks. This changes the workload
and requires a separate baseline. Prefer fixing block order for historical
comparisons. All six runs passed live and MCAP checks (285 clouds, 825
paths). Minimum host available memory was 14,529 MiB. Diagnostic callback
work invalidates timing comparisons. No runtime or benchmark default changed.

### Stage E — isolate the receiver's median copy difference

Reused the preceding Docker setup, Stage E host view and Zenoh CPU
receiver with the in-place first transform and coarse grid. Keep fresh
output clouds. Instrument the two edge.cpp files around copy.data = bytes
with byte ranges, thread faults, CPU migration and involuntary switches.
Run E, Zenoh, Zenoh, E sequentially. Cycle eight treatments by frame,
offset by four in round two. Exclude the first five groups per launch.
Each treatment receives the same frame indices across stacks, 35 per
round. Except for original, call reserve(size) before timing. Warm the
source by reading one byte per 64 bytes, the destination with resize
then clear. For eviction use x86 CLFLUSH at 64-byte intervals and MFENCE.
Verify the destination retained its address. Exclude conditioning time
from assignment duration. These are diagnostics, not graph speedups.

Local scratch under autoware-buffer-clean, fresh output names required:

    q=build/early/generic/stage-e/copy-probe
    d="$q/locality"
    bash "$q/build.sh" bash -ec 'python3 "$1/zenoh/build.py"
    python3 "$1/e/build.py"' bash "$d"
    bash "$d/replay.sh"
    python3 "$d/analyze.py"
    bash "$q/build.sh" gcc -shared -fPIC -O3 -fno-builtin "$d/writes.c" -ldl -o "$d/writes.so"
    BENCH_CASE=trace bash "$d/trace-road.sh" zenoh-coarse-i
    python3 "$d/trace.py"

Assignment median in microseconds, round 1 / round 2:

| Treatment | Stage E | Zenoh |
| --- | ---: | ---: |
| Original | 103 / 91 | 52 / 49 |
| Reserve | 94 / 92 | 51 / 51 |
| Warm source | 92 / 92 | 52 / 48 |
| Warm destination | 66 / 64 | 46 / 41 |
| Warm both | 46 / 50 | 44 / 38 |
| Evict source | 130 / 119 | 79 / 92 |
| Evict destination | 89 / 104 | 84 / 75 |
| Evict both | 128 / 127 | 113 / 112 |

Separate Zenoh diagnostic: preload writes.so only in road_handoff,
log large libc writes, group by thread, verify source and destination
pointers against copy.csv. All 285 user copies read bytes just written
by Fast CDR deserialization from a serialized buffer populated by
librmw_zenoh_cpp. After warmup, 198/280 user destinations matched that
serialized allocation's starting address, including 25/35 original
frames. In the original and reserve treatments combined, matching
addresses had a 63 µs median versus 93 µs otherwise (50 vs 20 samples).
Tracing itself adds overhead. This association and the separate eviction
controls support a substantial cache-locality effect. They do not
identify a specific cache level or explain the entire residual gap.

All five live and MCAP checks passed with 285 clouds, 825 paths and
6,211 summed tracks each. Minimum host available memory 14,651 MiB.
Warming both buffers cost Stage E another 107 / 118 µs median before
assignment. Keep the unconditioned timing and both readable and private
copy endpoints. No production or default benchmark change.

### 2026-12-14 — CIE transient-local history limits

Used the Stage E binaries, installed 2.4.1 kmod and hook, standalone
release-cie overlay and stripped Lyrical Docker environment. Run one
graph at a time on domain 179. Publish numbered CallbackGroupInfo with
a matching string before starting a separate rclpy subscriber. Keep
writers alive, pause 400 ms before spinning and verify the two fields.
Use the existing Docker and LYRICAL_ROOT settings from the matrix.

    q=build/early/generic/stage-e/history
    BUFFER_RUNTIME_ONLY=1 bash build/early/generic/option-b/isolated.sh --stripped bash "$q/run.sh" "$q" original '5000 all 300' '5000 all 5000' '5000 5000 5000' '5000 5000 5001'
    bash experiments/buffer/run-lyrical.sh --stripped python3 "$q/build.py"
    BUFFER_RUNTIME_ONLY=1 bash build/early/generic/option-b/isolated.sh --stripped bash "$q/run.sh" "$q" candidate 'all all 300' 'all all 5001' 'all 16 5000' '5000 all 5000'
    bash experiments/buffer/run-lyrical.sh --stripped python3 "$q/build-cpp.py"
    BUFFER_RUNTIME_ONLY=1 bash build/early/generic/option-b/isolated.sh --stripped bash "$q/cpp.sh" "$q"

Original KeepLast(5000) writer plus KeepAll reader returned only 44–299
or 4744–4999. Matching KeepLast depths returned 0–4999, then 1–5000
after one extra publication. In the scratch RMW use native depth 5000
for transient-local KeepAll endpoints and the same pending reader limit.
Restrict KeepAll writers to reliable transient-local with no expiry.
Under the send mutex cancel the loan and throw once sequence reaches
5000. Relink only endpoints.cpp and reader.cpp using Stage E Release flags.

Candidate recovered 300/300, rejected publication 5001 and retained
0–4999. A depth 16 reader returned 4984–4999. Original depth 5000
writer with the new reader also returned all 5000. Unmodified standalone
CIE create_client_publisher and publish_callback_group_info reproduced
the limit and replay. Two live C++ writers sending 2500 each recovered
all 5000. Two sending 3000 each returned only 1000–5999. Installed
agnocast_ioctl.c selects the newest subscriber-depth entries before
RMW admission, so that loss bypasses the RMW pending counter. Reliable
per-reader progress is unavailable to the writer. This is a feasibility
probe only. General KeepAll, publisher recovery, loaned publish errors,
expiry and resource budgets need separate work. No production changes.

### Separating native admission from CIE topic history

Parked the native ioctl experiment at 7ebdbe70a on
experiment/agnocast-native-history. Its native-history README and probe
describe the QEMU checks. The host driver and library stayed unchanged.
Resume from 3af78acec on experiment/rosidl-buffer-clean for the RMW trial.

Use the same stripped Lyrical Docker environment as the preceding probe.
Copy src/rmw_agnocast to build/early/generic/stage-e/history/production/
in the Stage E workspace. In the build container source the Stage E setup,
select clang-21 and clang++-21 and build serially with the existing overlay.

    q=build/early/generic/stage-e/history/production
    source build/early/generic/stage-e/setup.sh
    export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
    colcon --log-base "$q/log" build --paths "$q/rmw_agnocast" --executor sequential --build-base "$q/obj" --install-base "$q/install" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,defs

In the isolated runtime source Stage E setup again for the hook. The
contract runner selects the built RMW. Use a fresh writable /tmp.

    cp -r "$q/obj/rmw_agnocast/test" /tmp/contracts
    ctest --test-dir /tmp/contracts -R '^history$' --repeat until-fail:10 --output-on-failure
    ctest --test-dir /tmp/contracts --output-on-failure

The first test read a valid status with zero losses before replay arrived.
Waiting for a positive total fixed the test. Ten history repeats and all
21 scenarios passed. The new scenario limits history to two, rejects
volatile, best-effort and expiring writers, exercises typed, serialized
and loaned overflow and checks late replay across two writers.

Repeat the preceding CIE probe with the new install first on LD_LIBRARY_PATH.
Pause the late reader for one second and collect message_lost total_count.
The unmodified CIE publisher failed explicitly on write 5001. Two writers
of 3000 each now replayed IDs 0–4999 and reported 1000 losses. Setting
RMW_AGNOCAST_TRANSIENT_HISTORY_LIMIT=6000 in the test processes recovered
all 6000 in order. A KeepLast(16) reader still saw only 4984–4999 from
5000 writes. The existing KeepLast(5000) workaround also replayed all 5000
to the new transient-local KeepAll reader.

The reader uses UINT32_MAX as the native scan depth so admission sees every
retained entry. The RMW queue remains bounded. Large replay scans can be
expensive. This sample budget cannot guarantee pool capacity, recover
upstream evictions or provide volatile writer backpressure. A full writer
cannot reuse slots while its retained history is owed to late readers.

### Portable dynamic byte Buffer publisher loans, standalone 25fd3ab

Applied the Bazel integrator's standalone patch in an isolated clone.
Check the entire reservation against the process's writable Agnocast pool
before recording its address and capacity. Copy when the payload occupies
less than half of that capacity to avoid retaining an oversized vector.
This threshold is an engineering choice. Keep reservations charged across
publication and cancellation, including backend conversion and destruction
outside the writer bookkeeping mutex. Keep the 8 MiB budget per writer.

For the Lyrical Docker check use the Stage E build-tests.sh recipe with
d=build/early/generic/portable-loans.Toisjj3b and copy agnocast_buffer,
agnocastlib and rmw_agnocast from the candidate into that directory.
Run the guarded stripped build serially with Clang 21 Release. In the
isolated runtime source release-path and the candidate testinstall overlay,
select rmw_agnocast, put both candidate library directories first and use
the packaged 2.4.1 AGNOCAST_HOOK. Copy the agnocastlib CTestTestfile.cmake
to /tmp/ipc and the RMW test directory from testobj to /tmp/contracts.

    LD_PRELOAD="$AGNOCAST_HOOK" ctest --test-dir /tmp/ipc --output-on-failure
    ctest --test-dir /tmp/contracts --output-on-failure
    ctest --test-dir /tmp/contracts -R '^buffer_' --repeat until-fail:10 --output-on-failure

Passed IPC, 23/23 RMW scenarios and 50/50 additional Buffer runs.
A disposable probe recompiled endpoints.cpp with a single bad_alloc
before reserve inside the shared scope for 524288 bytes. Verify the
borrow counter is zero in the catch, the second image has no speculative
capacity and arrives intact, and images 3–8 use their original addresses
in a second process. Passed after waiting for the memory guard. No fault
code in the standalone diff. No timing claims or Universe rerun.

### Adopt local pool checks and dynamic publisher loans

Experiment 29bd37b23 brings the bounded history prerequisite to the
standalone baseline. The pool query now matches paulsohn/agnocast
18b64c45. Both paths record the writable mapping during initialization
and reject inherited pool addresses in a forked child. Repeated the
serial Release build and the IPC and full RMW commands above after
alignment. IPC and all 23 RMW cases passed. Compared the built sources
and both Git package trees directly. Experiment 73db8746c and standalone
6f6cd10 contain the same agnocastlib and rmw_agnocast.

The [publisher loan benchmark](../rmw-agnocast/standalone/publisher-loans/README.md)
includes preparation time and checks addresses in another process.
All 4,800 images passed. Fixed-size images benefited at median. The
alternating sizes lost about 7% in pooled total median and 8% in p95.
Keep ordinary publication and the local allocation fallback available.
These are two-process results, without a Universe pipeline replay.

## 2026-12-16 — Freeze the laptop comparison at standalone 19183e39f

The [four-stack qualification](../rmw-agnocast/standalone/workload-results/final-19183e3/README.md)
records the exact fixture, binary hashes, launch results and replay procedure.
All 25 RMW contracts passed. The comparison covers 160 payload launches,
72 short graph launches, 40 synchronizer launches and 24 recorded road
launches. Keep the two failed road launches visible alongside the 22 valid
ones. The road workload preserved most of the median advantage over
Cyclone DDS and Zenoh. Small payloads and large Image copies prevent a
general 1.2× native claim. Use this build as the comparison reference.

## 2026-12-16 — Exercise failed loans and shutdown under traffic

The [reservation tests](../rmw-agnocast/standalone/workload-results/reliability-19183e3/README.md)
and [recovery tests](../rmw-agnocast/standalone/workload-results/recovery-19183e3/README.md)
cover concurrent borrowing, cancellation, retained views, allocation refusal
and shutdown. Release and UBSan each recovered from 50 failed copies,
published 50 fallback loans and completed 150 shutdown cycles.
The [TSan investigation](../rmw-agnocast/standalone/workload-results/tsan-19183e3/README.md)
isolates a conflict with the driver's address range. The guard and shutdown
probe passed 2,000 waits. It omits shared-memory transport and cannot
establish race freedom for the complete stack.

## 2026-12-16 — Separate reusable pool pages from publisher history leaks

[Four-publisher tests](../rmw-agnocast/standalone/workload-results/multi-19183e3/README.md)
verified delivery after pressure and caught two fixture assumptions.
The [allocator and lifetime probes](../rmw-agnocast/standalone/workload-results/retention-19183e3/README.md)
showed stable live allocation counts during repeated exhaustion with fixed
publishers. Recreating a publisher 32 times with eight one-MiB messages per
lifetime left about 128 MiB allocated at depth four, including in a direct
transport test without readers. Keep large publishers alive where possible.
Publisher removal still needs a safe way to reclaim the final history
while preserving outstanding subscriber views.

## 2026-12-16 — Publisher teardown and retained reader views

The [experimental removal port and controls](../rmw-agnocast/standalone/workload-results/history-19183e3/README.md)
reclaimed unreferenced history and completed the service recreation probe.
A retained view across teardown exposed a separate availability defect.
Even after releasing each view, registration 1,025 failed with ENOBUFS on
the frozen baseline, the stock driver fallback and the patched guest.
The early-release control completed 1,030 registrations. Keep this branch
experimental pending deferred reclamation and registration retirement.

### Deferred returns and concurrent endpoint destruction

[Guest logs and probe](../rmw-agnocast/standalone/workload-results/history-19183e3/deferred/)
extend the publisher-history fixture. The slot sweep alone (ab.patch)
allowed 1,030 registrations but left 659,200 bytes live in the late-release
case. The prototype retains the publisher and its finalizer and retries
pending returns in the owner process. The sweep skips pending returns.
The guest held-view runs returned to baseline at both depths. The earlier
1,030-registration snapshot still had 3,200 bytes in 20 blocks immediately
after shutdown, so the extended probe checks again after 250 ms.

To reproduce the stop, use the history fixture with deferred/probe instead
of probe, the experimental driver in the guest, and run bash vm "$PWD/crash"
from deferred under the memory guard. The first case shares one node
across four threads cycling 256 endpoint pairs each. Both publisher and
subscription destruction reported a missing type hash in rcl. Six blocks
(1,216 bytes) remained after the grace period. The probe asserted and
exited 134 before fault injection. No attribution to the RMW yet.
The contracts and recovery logs are stock-driver controls only.
Isolate shared-node lifecycle operations before promotion.

### Isolate shared-node type-cache failures and rosout first use

The [controlled interleaving and logging probes](../rmw-agnocast/standalone/workload-results/history-19183e3/cache-diagnosis/README.md)
reproduce the missing hash without publishing on both Agnocast and Cyclone
DDS. Three registrations on one node read the same count before any writes.
Use separate nodes or serialize endpoint lifecycle operations for the next
transport test. Independently, first-use C and C++ Log dispatch inside the
shared allocation scope accounted for the six live blocks. Resolving both
before logging eliminated the residue. Neither observation justifies
changing the deferred history protocol. The separate Cyclone DDS shutdown
assertion remains unexplained.

### Resolve C and C++ codecs outside shared publisher loans

The [codec controls](../rmw-agnocast/standalone/workload-results/history-19183e3/cache-diagnosis/README.md#codec-resolution-before-a-publisher-loan)
showed zero live pool blocks after shutdown in nine guest cases, including
ordinary rosout, forced cache errors, and cold serialized C++ publication.
The 25 stock-driver contracts passed. The separate rcl type cache race
still reproduces. Keep any synchronization change in an independent rcl
overlay and protect type-description copying as well as count updates.

### Protect the rcl node type cache during concurrent endpoint creation

Three publishers could all read the seed count of one and overwrite each
other's updates. Rolling fork 813cd1e serializes each update per node and
holds the same lock through service response copies. Standalone imports
the Lyrical 10.4.6 package history at adba6fc and applies the fix at 63b5ad9.
The public getter still returns borrowed pointers.

The [overlay controls](../rmw-agnocast/standalone/workload-results/history-19183e3/cache-diagnosis/rcl-overlay/README.md)
reproduced the lost count on stock Cyclone and Agnocast runs. Both read
1/2/3 with the patched library. All nine standalone packages built and the
examples exchanged a message. The stock-driver standalone probe retained
17 blocks even in serial controls. Only the experimental guest passed the
zero-live-block shutdown check. Keep that issue separate from the cache fix.

### Qualify history returns with the synchronized rcl overlay

The [paired driver and reliability runs](../rmw-agnocast/standalone/workload-results/history-19183e3/qualification/README.md)
through f243ecfb5 isolated the remaining shutdown allocations. With identical
userspace, stock 2.4.1 retained 17–19 blocks in four probes. The experimental
driver returned all four to zero. Host and guest passed all 25 contracts and
the pressure and executor recovery loops. Guest lifetime, deferred return and
crash replacement probes passed. Keep this as an experimental checkpoint.
The 1,024-record failure no longer reproduced, but the persistent-topic
4,096-ID limit still requires closing the last endpoint before recreation.

### Separate endpoint identities from subscriber reference slots

The [long-lived topic controls](../rmw-agnocast/standalone/workload-results/history-19183e3/id-lifetime/README.md)
passed with a guest-only driver change. Both 4,100-publisher runs stayed
on the original topic. One retained message survived 8,192 successive
readers and 8,191 rejected stale releases. The 3,072 concurrent subscriber
cap and replacement after saturation worked. Destruction ran once.
The guest passed 25 contracts, four recovery scenarios, 16 history cases
and six crash replacements. Endpoint IDs remain bounded by S32_MAX.
Measure the additional release-path lookup before considering promotion.

### Driver timing and deferred cleanup review at 34fe66e52

The [18-boot comparison and safety probes](../rmw-agnocast/standalone/workload-results/history-19183e3/driver-review/README.md)
found no consistent paced delivery penalty from recycling. Four-reader
local release p95 rose by a paired median 30 ns over stock. Native typed
take reached 4,200 subscriptions. Hold promotion. An abruptly killed owner
can leave a publisher record behind after a late return. A guest-only
candidate restored capacity in nine controls. A main-executable finalizer
also failed to run after deferred destruction, while the shared-object
case passed before and after context shutdown.

### Retire outstanding history after the publisher process exits

Applied driver-review/exit.patch. A dead owner cannot drain its own history.
Mark its publisher records retired and eligible for the existing pressure
sweep. A live reader keeps the entry until release. The [guest replay](../rmw-agnocast/standalone/workload-results/history-19183e3/cleanup-review/)
uses the driver-review exit-module and unchanged 34fe66e52 userspace.
Run bash replay with absolute paths to driver-review/owners, id-lifetime/test
and qualification/{limit,crash,run,all} under the existing fixture.
All three owner cases admitted 1,024 publishers. Both sustained registration
tests, reader reuse and capacity, six crash replacements, 16 lifetime
cases, 25 contracts and four recovery scenarios passed.

### Retain executable and plugin finalizers through publisher teardown

The [cleanup review](../rmw-agnocast/standalone/workload-results/history-19183e3/cleanup-review/README.md)
caught a lost main-executable finalizer, queue allocation failure and
a direct dlclose hang hidden by the normal ROS dispatcher. Reserve the
queue entry and identify the owning module during publisher creation.
Keep the RMW resident after starting deferred cleanup. The main library
can still unload without deferred work. Type libraries unload separately.

Combined Release validation passed all six finalizer controls, eight direct
loader cases, five dispatcher cases and five ordinary exits with a remote
view. All 25 contracts and four recovery scenarios passed on the stock
host and patched guest. The guest passed three owner-capacity cases,
six crash replacements and 16 lifetime cases. No new timing comparison.
OS thread creation failure and return-ioctl errors remain open.

## Verified upstream fixes in local forks

Follow the [upstream working rule](../../AGENTS.md). Issue and PR drafts are private
to each fork under `.git/pr-drafts/`. These branches are independent of the
experiment build. No host kernel module was replaced.

- Agnocast `fix/recycle-subscriber-reference-slots` (3be5e526, base c6eef4de).
  Build with `make -j1` in agnocast_kmod on each revision. In a Jazzy workspace run
  `colcon build --packages-select agnocastlib --cmake-target test_integration_agnocast_publisher_counts_agnocastlib --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON`
  on the branch. Run the same binary with the matching heaphook and Cyclone DDS
  in fresh single-vCPU Linux 7.0.0-44 guests, changing only the module.
  Cumulative topic IDs exhausted the bitmap on the base (ENOSPC). Reusing
  reference slots passed all five tests including 16,000 replacements.
- Agnocast `fix/retire-publishers-on-owner-exit` (97928080) requires
  `fix/retire-released-publishers` (bc8636e7). Apply the local draft fixture
  `git apply ~/workspace/agnocast/.git/pr-drafts/owner-exit-reproducer.patch` to a disposable checkout
  of that base using the patch from the original fork. Build the same target.
  Put the binary at /test and the hook at /libagnocast_heaphook.so in each guest.
  Run `sh owner-exit-guest.sh` from the draft directory with a fresh /tmp.
  A reader held a sample across SIGKILL and released it after checking its
  contents. The base failed registration with ENOBUFS. Marking the dead owner
  removed admitted all 1,024 publishers. The four original tests also passed.
  Both ports used focused checks only. The three AWF scripts remain outstanding.
- Reused rcl `fix/synchronize-node-type-cache` (813cd1e) and rclcpp
  `fix/events-cbg-shutdown-ownership` (c52dff00). See the existing
  [cache controls](../rmw-agnocast/standalone/workload-results/history-19183e3/cache-diagnosis/rcl-overlay/README.md)
  and the archived shutdown probe via
  `git show 7b72ae310:experiments/rmw-agnocast/standalone/workload-results/executors-990eb5c/shutdown/README.md`.
  Prior controlled Rolling shutdown trials returned early 5/5 before and
  0/5 after. Timer removal passed on rerun. The transient-local EventsExecutor
  control failed on both libraries. No ROS tests were rerun for this documentation.

### Preserve deferred work across transient startup and return failures

The [fault fixture](../rmw-agnocast/standalone/workload-results/history-19183e3/return-errors/README.md)
caught a lost finalizer module in five injected cases on c396d7645. The held
value was intact and no destructor had run. Queue the reserved item before
starting the worker. Retry EAGAIN once, then retain the queue for the next
deferred writer. Retry EINTR on the experimental return ioctl. Both changes
are specific to this experiment relative to AWF main c6eef4de.

With the guest driver at 1db3731d0, all six fault controls, six finalizer
checks, eight direct loader cases, five process exits and 16 lifetime cases
passed. Both guest and stock 2.4.1 host passed 25 contracts and four recovery
scenarios in the Lyrical Release overlay. No timing run. Repeated startup
failure with no later deferred writer can still delay cleanup until process
exit. EINTR was synthetic. A failed result copy after kernel removal remains
unresolved and cannot safely be treated like an interrupted call.

### Make a failed publisher history result copy retryable

The [copy test](../rmw-agnocast/standalone/workload-results/history-19183e3/return-copy/README.md)
uses ordinary, private copy-on-write, read-only and split-page mappings.
The previous module removed a batch before delivering its addresses.
Retry lost that batch in 14/14 fault cases. Copy without servicing page
faults under the write lock and remove entries only on success. Prepare
writable pages outside the lock and reselect once if needed.

The new Linux 7.0.0-44 guest passed 22/22 mapping checks, six cleanup
controls, three owner cases, reader churn and capacity, six crash
replacements, 16 lifetime cases, 25 contracts and four recovery scenarios.
No host driver or production change. Verified and pushed the counterpart
to paulsohn/agnocast fix/reclaim-publisher-history at ee75036e. This fixes
the proposed ioctl on that branch. AWF main c6eef4de lacks the ioctl.

### Reserve one history worker before the first writer becomes usable

The [startup controls](../rmw-agnocast/standalone/workload-results/history-19183e3/worker-start/README.md)
showed that denying both lazy starts left an unserviced queue even after
resources recovered. Start a sleeping worker during first writer creation
and retain lazy RMW pinning. After 1,025 forced failures a retry succeeded.
Another 256 publishers needed no additional thread. All 50 immediate
unloads and both post-close exhaustion checks passed. Three one-second
idle checks showed 16 KiB resident in an 8 MiB stack and zero measured
thread CPU time. Budget one thread even on legacy modules.

Stock host and patched guest passed 25 contracts and four recovery checks
each. The guest also passed 16 lifetime cases, six crash replacements,
three owner cases, six finalizer cases, 13 loader cases and five normal
process exits. Keep the change experimental until the deployment driver
and supported cleanup guarantee are decided. No hot-path timing rerun.

### Choose driver behavior at initialization and qualify lifecycle stability

The stock and experimental drivers report 2.4.1. Query deferred history
support instead of inferring it from the version. Reserve the cleanup
worker only with the matching module. Warn once when falling back to
stock, retry interruptions and report unexpected query errors. See the
[deployment procedure](../rmw-agnocast/TUTORIAL.md) and
[paired Linux guest reproduction](../rmw-agnocast/standalone/workload-results/history-19183e3/deployment-soak/README.md).

With four publishers active on separate topics, holding every view past
publisher close exhausted stock slots at cycle 33. Holding every second
view failed at cycle 65. Both failures follow 1,024 late returns per topic.
Early release avoided the registration failure but stock retained 52,900
blocks (99,478,400 bytes) after 100 contexts. All three patched runs
reached 100 cycles with zero live blocks at every quiet checkpoint.
The extended mixed run reached 1,000 contexts and 128,000 endpoint pairs
without a live allocation at any checkpoint. RSS rose during warmup and
grew 24 KiB from cycle 800 to 1,000. Backed pages and live blocks are
reported separately in lifecycle.csv.

Both guests passed 20 crash replacements. Only patched reached zero live
blocks in all surviving processes at shutdown. Stock host and patched
guest passed 25 contracts and four recovery scenarios each. Refresh guest
contract binaries with fullruntime contractdeps after private layout changes.
A stale reader_failure_check caused four guest timeouts. Its rebuilt
counterpart passed the focused replay and full suite with unchanged timeouts.

Use stock for compatibility checks only. Require the matching driver for
the tested long-lived teardown guarantees. The laptop's module stayed
stock. Neither performance qualification nor production promotion was
part of this step.

### Qualify publisher history latency and CPU across stock and matched drivers

Compare production 63b5ad9 with f17407482 and native Agnocast using
the [stage 3 scripts and measurements](../rmw-agnocast/standalone/workload-results/history-19183e3/qualification-f174074/README.md).
The linked method records the exact serial Docker and KVM commands,
Release overlays and reproduction prerequisites. Leave host 2.4.1 in
place. Minimum observed available memory was 10,671 MiB.

All 17 guest boots passed. The matched stack reclaimed all measured
history after churn versus 67,286,016 live bytes on either stock arm.
The host completed 32 Path, six crop and 12 synchronization runs.
Twelve of 13 road launches passed the full 285-frame check. Preserve
the failed fine candidate attempt. Reconstructing both MCAP payloads
showed adjacent groups exchanged left inputs after a source stall.
A repeat passed unchanged. The stall cause remains open.

Road and synchronization met the native latency milestone on stock.
Unpinned Path at 50 Hz cost 10 µs more at median than production.
Fixing CPU placement narrowed that difference mostly by slowing the
baseline. Keep the Path gap, synchronization CPU variability and
full-stack Universe validation open. No production change.

### Separate history candidate timing effects from sensor matching

Use the [follow-up scripts and measurements](../rmw-agnocast/standalone/workload-results/history-19183e3/investigate-a70494b/README.md)
with unchanged production and candidate libraries on the stock host.
Sixteen sync launches did not reproduce the graph CPU spikes. Original
elapsed-time outliers were visible by component instantiation. Twenty
fresh Path launches and 32 endpoint crossovers did not isolate a single
slower endpoint. Keep the fresh-container 50 Hz paired gap open.

Overlapping two adjacent groups while preserving per-sensor order
reproduced the original mixed-frame signature in 20/20 naive controls
across both builds. Advanced matching passed 20/20 overlapping pairs
and a 285-group fine road replay. All 40 ordered pairs passed. Use
the timestamp settings only for this aligned-stamp fixture. The source
stall remains unexplained. Minimum available memory was 11,618 MiB.

### Trace same-revision 50 Hz Path acquisition

Use the [paired launch recipe and frame data](../rmw-agnocast/standalone/workload-results/history-19183e3/path-8856bad/README.md).
All 48 fresh-container launches passed. The 20 cumulative unpinned
plain pairs have a +3.83 µs median candidate p50 delta, with 12 positive.
New plain pairs reversed the earlier direction. The largest free traced
difference preceded the winning thread's poll return. Fixing placement
equalized that stage by slowing production. Worker handoff times were
similar across revisions. Do not attribute the gap to the deferred
history worker, which is inactive on this host, or infer pure scheduling
delay from userspace timestamps. No implementation change.

### Repeat publisher history qualification on a matched physical host

The earlier host replay used a packaged driver that disabled deferred
history. The separate guest result could not verify Universe on that
combination. Mark the old host results as compatibility evidence. The
[guarded procedure](../rmw-agnocast/standalone/workload-results/history-19183e3/integrated-6c36e37/method.md)
pins kernel identity, capability and userspace binaries for each arm.
Reject missing mappings, mixed drivers and fallback before reporting.
Both modules advertise 2.4.1. A native sync launch also selected an
unexpected package-local heap hook. Reject the trial and bind the
pinned hook over that path inside the reference container.

The [integrated replay](../rmw-agnocast/standalone/workload-results/history-19183e3/integrated-6c36e37/README.md)
verified production and candidate on the laptop. The candidate reclaimed
all live allocations after every one of 1,000 mixed lifetime cycles.
All eight RMW road launches passed live and recorded checks. Keep two
incomplete native reference trials in the reliability evidence. The
packaged module was restored and checked before launching native trials.

### Localize the coarse-grid tail

Use the [matched frame analysis and cache controls](../rmw-agnocast/standalone/workload-results/history-19183e3/coarse-d274454/README.md).
The slow trial accumulated delay both before publish and between cloud
and cluster observations. Production on the packaged driver also reached
38.72 ms p95 with cold input while its publish-to-track p95 stayed at
30.08 ms. Record input I/O and report both timing boundaries going forward.
The production controls do not settle the candidate's downstream tail.

The matched candidate completed four more trials with all 1,140 groups
delivered and recorded. The original 40.14 ms p95 did not recur.
Cold publication-to-track p95 was about 1.8 ms above production, with
longer cloud-to-cluster intervals and similar synchronized view latency.
The [control report](../rmw-agnocast/standalone/workload-results/history-19183e3/coarse-d274454/README.md)
records partial cache residency and the matched group sensitivity check.
Verified restoration of the packaged driver after timing.

### Promote deferred publisher history reclamation

Fast-forward experiment/rosidl-buffer-clean through 93140008d. Standalone
f0d9f05 includes the same kernel sources, including the earlier pool trace
fields used during qualification, and matching transport and RMW packages.
The patched rcl and rclcpp and released heap hook remain unchanged.
Use the integrated verification above for this source revision. The
promotion adds documentation only beyond those verified sources.
Stock 2.4.1 remains a compatibility configuration. The coarse-grid
downstream latency variation is an open measurement question.

### Freeze rmw-agnocast-v0.1.0-pilot.1

The matching standalone tag v0.1.0-pilot.1 selects 5735c688b84217f207f9d40ddb261b1f31ba4118.
Use that checkout for independent qualification. Git tree IDs match for
agnocast_kmod, agnocastlib, agnocast_buffer, rmw_agnocast, its gateway and
discovery messages, and the inner rclcpp package. The patched Lyrical rcl
overlay comes from standalone src/rcl (tree dadfa7ac5f14a72b7cd69ce2d517103342a58030).
The experiment carries an additional Cargo.lock. Both use the released
2.4.1 hook SHA-256 cedeec37b527823fa1340e5b5ad3250562d2382ad37cbb1b367077471a502634.

The deployment check used GCC 15.2.0, colcon Release (-O3 -DNDEBUG),
one build job, Ubuntu 26.04 Lyrical userspace, Ubuntu 24.04 DKMS package
2.4.1+rmw.1-1, protocol 2.4.1 and guest kernels 7.0.0-43/44-generic.
See standalone DEPLOYMENT_TESTS.md for checks and limits. Compared
qualified sources to the clean build inputs. No implementation change
beyond the previously tested standalone deployment branch. Historical
timings belong to their original revisions and drivers. This is an
evaluation candidate, with endurance qualification pending.

### Pilot.1 standalone endurance rehearsal

[Run instructions, controls and raw events](../rmw-agnocast/standalone/workload-results/pilot-1-endurance/README.md)
cover the 900-second KVM run using standalone harness c689e1c and the
matching patched guest stack. All 17,824 messages and 15 rounds passed.
An independent interruption drained 114 messages. Neither run qualifies
eight-hour memory stability. Endpoint churn added 8,436 KiB anonymous RSS.
Scoped callback groups eliminated expired weak references seen on both
RMWs but left greater growth on the pilot. Reproduce that residual without
rclpy before extending duration. No pilot source or tag changed.

### Separate Python callback references from C++ type-support retention

[Controls and diagnostic patch](../rmw-agnocast/standalone/workload-results/pilot-1-endurance/dispatcher/README.md)
reproduce growth when C clients repeatedly unload and resolve generated
C++ type support. C++ pairs grew by 16 KiB. With scoped Python callback
groups the baseline / cached dispatcher / baseline sequence grew by
3,240 / 48 / 3,244 KiB. The original Python callback group independently
retained expired references. This is a disposable overlay experiment.
Keep both controls and review dispatcher lifetime before adoption.

### Retain C++ dispatchers for C endpoints

[Reproduction, control matrix and raw evidence](../rmw-agnocast/standalone/workload-results/pilot-1-endurance/dispatcher/fixed/README.md)
cover the qualification branch fix. Keep one library per resolved path
across endpoint teardown. The new concurrent contract failed on pilot.1
and passed with the fix. All 26 RMW and two gateway tests passed.
Scoped Python churn grew by 36 KiB versus 3,240 KiB before. The original
rclpy group still retains expired references. The separate scoped rehearsal
passed all 15 rounds with 72 KiB anonymous growth. Keep the pilot tags
unchanged pending longer validation.

### Six-hour standalone endurance check, 2026-12-17

[Archived events, runtime identity and reproduction](../rmw-agnocast/standalone/workload-results/pilot-1-endurance/dispatcher/fixed/six-hours/README.md)
cover standalone 4b3a265 with the dispatcher fix and scoped callback groups.
The offline review passed 360 rounds and 428,960 deliveries. Churn anonymous
memory grew 64 KiB from first to final sample over 213,524 cycles. All three
workers had flat sampled RSS throughout the last three hours. This meets
the single-host pilot endurance objective for the scoped workload.

### Clean Ubuntu 26.04 pilot.2 installation, 2026-12-17

The remote tags v0.1.0-pilot.2 (standalone 4b3a265835a482e38ac35fdee0fd6aa49c8f7841)
and rmw-agnocast-v0.1.0-pilot.2 (experiment 6b8afaa741ee3754bfd2e246d40dd1606e6b4582)
share rmw_agnocast tree 6189136525275e890d98776e45440b6592d5d386. Their
pilot.1 predecessors remain intact. The installation used a local Git bundle
of the standalone tag. This checks a fresh checkout without testing anonymous
access to the fork.

Start with the [Ubuntu 26.04 amd64 cloud image](https://cloud-images.ubuntu.com/releases/26.04/release/)
published in December 2026, SHA-256 3deac6366b7ab3a2f0c60e96292362ec707ea245c8a5d3cbdff02f5afaa6f1c0.
KVM used two vCPUs, 3 GiB RAM, a 24 GiB virtual disk, no guest swap, an
ordinary sudo user and no host ROS mounts. Ubuntu 26.04.1 booted kernel
7.0.0-48-generic. Minimum monitored host MemAvailable was 6,672 MiB.
The guest used the regular Lyrical apt repository, not ros2-testing.
Bootstrap the guest before following the standalone tutorial.

```bash
sudo apt update
sudo apt install --no-install-recommends curl ca-certificates git
curl -fL -o /tmp/ros2-apt-source.deb https://github.com/ros-infrastructure/ros-apt-source/releases/download/1.3.0/ros2-apt-source_1.3.0.resolute_all.deb
sudo dpkg -i /tmp/ros2-apt-source.deb
sudo apt update
sudo apt install --no-install-recommends ros-lyrical-ros-base ros-lyrical-rmw-cyclonedds-cpp ros-lyrical-ros2bag ros-lyrical-rosbag2-storage-mcap clang-21 g++-15 curl python3-colcon-common-extensions python3-rosdep ros-lyrical-rmw-zenoh-cpp ros-lyrical-rosbag2-storage-default-plugins build-essential debhelper dh-dkms dkms "linux-headers-$(uname -r)"
sudo rosdep init
```

Use the [updated hook and activation procedure](../rmw-agnocast/TUTORIAL.md#install-the-heap-hook)
and the standalone checkout's agnocast_kmod directory. The PPA had no Resolute
distribution. Installed the checksum-verified Noble hook alone, with no
Jazzy installation. The installed library matched the six-hour test hash.
The locally built DKMS package had SHA-256
9bd11de30ac4a8a8d5d5b8563678fde002f77272fb9f0378bd2699948a432501.
The driver was installed after reboot and needed manual modprobe.
The running module reported 2.4.1+rmw.1, source D4B462B6C139F3CCA296C16.
Device access worked as the unprivileged user. This test installed the
driver before compiling the ROS overlay so the build ran after reboot.

Run steps 1 and 2 from the standalone checkout, restricting rosdep update
to Lyrical. The serial Clang 21 Release build completed all nine packages.
Four packages warned about unused CMake variables. The installed RMW hash
was cf36dfe17aaea244ad2dbf230b8a179c6f8dd05f29a73aa7f4ba366de797174b.
All five package prefixes resolved in the workspace. The strict diagnostic
returned error without preload, error with the driver unloaded and ready
after restoring both prerequisites.

Follow steps 5–7 with domain 87. The listener received sequential strings.
GetParameters returned false for use_sim_time. Recorded /topic locally
and /from_robot/topic on an underlay-only Cyclone peer. Both MCAP bags
contained messages 9 through 31. Reading with rosbag2_py and deserializing
as std_msgs/msg/String gave identical values in order. Raw CDR differed only
by trailing zero padding to four-byte alignment on the Cyclone side.

For reverse delivery use the import command from step 7, a native listener
and a Cyclone publisher in their respective environments.

```bash
ros2 run examples_rclcpp_minimal_subscriber subscriber_member_function --ros-args -r /topic:=/local/peer_topic
ros2 topic pub --times 8 -r 3 /from_peer/topic std_msgs/msg/String '{data: pilot_reverse}'
```

The first CLI attempt omitted the space after the YAML key. Quoting the
mapping above fixed the field error and the listener received pilot_reverse.
Step 9 worked on Cyclone with the same binaries before and after purging
both packages. The device, loaded module, hook and DKMS entry were absent
and modinfo could no longer find agnocast. The guest was powered off.
This was a functional test on one VM. Physical networking, automatic module
loading, Secure Boot enrollment and performance remain outside this check.

## 2026-12-17 — Prepare the component-container comparison

The question for the quiet replay is how much of the intra-process benefit
survives process isolation. First exercise the delivery paths under load
without ranking latency. See the [composition preflight](../rmw-agnocast/composition/README.md)
for prerequisites and topology. From the experiment root use these steps.

```bash
bash experiments/rmw-agnocast/composition/run.sh build
bash experiments/rmw-agnocast/composition/run.sh probe native
bash experiments/rmw-agnocast/composition/run.sh probe ros
bash experiments/rmw-agnocast/composition/smoke.sh
```

Built the native Lyrical port at 72a719315 with the agnocast_components
CMake change from AWF fb069248. The single, multi and bundled CIE containers
built. Ran single and CIE. The ROS arms use standalone v0.1.0-pilot.2
(4b3a265), its patched client libraries and the same probe plugin for
rmw_agnocast, Cyclone and Zenoh. Standalone CIE tree 2aa03e7b98ff031a0bc08620ce545411d4c62ad8.
Native uses the installed Lyrical ROS client libraries and Cyclone for
component management. All builds used Clang 21 Release -O3, serial jobs
and a 2700 MiB container limit with swap disabled.

The initial native cross-process reader faulted in Reader::receive when the
probe called virtual Buffer methods on the publisher's object. Reused the
[CPU-only vector access](#fix-cpu-pointcloud2-reads-on-the-lyrical-universe-agnocast-pipeline)
and serialized the receiver's validated private copy on every stack. Native
subscriptions use a dedicated callback group to keep ROS parameter services
out of the same group. The first full pass showed repeated payload addresses
even on a Cyclone single-threaded IPC-off control. Capture the actual
MessageInfo flag alongside manager process IDs, ROS IPC subscription counts,
Buffer type and both addresses. Never infer zero-copy from addresses alone.

Stock 2.4.1 driver 34573590EB9B33A337CB03B reported deferred_history=false
in the workload. This is a compatibility check. No driver replacement or
performance qualification. Keep raw data in build/composition/diagnostics.

The stricter replay passed all 52 graphs. Five 1 MiB samples at 10 Hz
per graph gave 260 publications, 360 expected deliveries and 10 MCAP
bags containing 50 verified records. All 160 ROS IPC deliveries reported
from_intra_process and preserved both pointers, including local deliveries
with an external recorder. The remaining ROS deliveries were 100 CPU and
40 Agnocast views. Native preserved both addresses for all 60 deliveries.
In all four explicit loan plus view cases, the first payload address changed
and frames 2–5 matched. The writer learns its reservation size after the
first publish. Keep this warmup visible. The library hashes were consistent
per path across all 12 invocations. Minimum host MemAvailable was 12,579 MiB.

Next prepare independent Universe crop and synchronization edges and the
guarded quiet replay. Preserve separate native, unchanged ROS, shared-view
and explicit-loan results. The typed recorder tests local recording only.

## 2026-12-17 — First pilot.2 ownership and shutdown audit

Against standalone 4b3a265, ran the [isolated audit probes](../rmw-agnocast/audit-pilot2/README.md)
using the existing composition ROS overlay and stock 2.4.1 driver.
The audit records reproduction commands, source locations, controls and
[results](../rmw-agnocast/audit-pilot2/observations.txt). Seven of 22 cases
failed across three mechanisms. Outstanding publisher loans at shutdown
crashed during publisher reset. Typed loan completion on another thread
terminated the process. A custom Buffer release callback triggering a guard
blocked inside take. All four reader admission recovery controls passed.
Hold the pilot recommendation for these findings. No implementation
changes or timing runs. Repeat on the integrated stack after fixes.

## 2026-12-17 — Publisher loan ownership and reentrant Buffer cleanup

Ran the [candidate procedure](../rmw-agnocast/audit-pilot2/README.md#candidate-validation)
after testing the rclcpp #3485 header, which retained both shutdown crashes.
Prepared separate Rolling fixes in rcl 7495d4a and rclcpp 2480733e. The new
tests reproduced the defects before the fixes. All 54 targeted Rolling
tests passed afterwards. Lyrical uses equivalent changes in the local overlays.

Kept shared allocator scopes on one thread per operation. Fixed-size loans
retain direct storage. Dynamic typed loans stage locally and copy on publish.
Replaced Buffer backends now leave the context lock before destruction.
The candidate passed all 22 original probes, the allocation scope and mapped
library check, all 27 RMW contract scenarios and 20 additional repeat runs.
The experiment and standalone rclcpp and rmw_agnocast package trees matched.
The candidate used the standalone rcl. The stock 2.4.1 driver ran in
compatibility mode. Keep integrated qualification and timing open.

## 2026-12-17 — Cost of staging dynamic publisher loans

Ran the [64-pose Path comparison](../rmw-agnocast/audit-pilot2/README.md#quick-comparison-of-dynamic-publisher-loans)
with candidate client libraries and standalone CIE on stock 2.4.1.
The 36 sequential launches verified 2,160 frames. Staging lost all three
address matches and increased the median publish call in all 12 paired
blocks. Pooled construction-to-callback median rose 6.67 µs at 10 Hz and
4.97 µs at 50 Hz. Ordinary publish was competitive with staging. Retain
the safety fix for review and investigate an alternative for dynamic
loans before promotion. No native comparison or matched-driver qualification.

## 2026-12-17 — Scoped allocation and precomputed inspection of dynamic publisher loans

Built two [isolated alternatives](../rmw-agnocast/audit-pilot2/scoped/README.md)
against the staged candidate. Both passed the full 27-scenario contract
suite on stock 2.4.1. In each run 60 worker-filled Paths shared the message,
pose array and last string across processes. Replacing one middle string
with private storage or filling entirely privately forced a copy for all
120 controls. Both runs verified another 1,920 same-thread messages each.
Full introspection cost much of the avoided copy. Precomputing the fields
to inspect improved median publish time over staging in all eight paired
blocks, with five end-to-end median wins. Keep this optional helper and
both RMW patches isolated. They require an application opt-in for dynamic
allocation and have not been qualified on the integrated driver.

## 2026-12-17 — Optional rclcpp loan fill callback

Built the [portable experiment](../rmw-agnocast/audit-pilot2/portable/README.md)
with a test-only header and an optional RMW symbol. All 27 middleware
scenarios passed. The application ran seven 60-frame controls twice,
including worker exception recovery, local allocator fallback on Cyclone
and Zenoh, and a loan-capable provider with the symbol absent. The 32
timed process pairs verified 1,920 frames. Median publish time improved
over staging in all eight paired blocks and start-to-callback in seven.
The direct helper comparison split four wins each. The frozen RMW still
had lower pooled p95 at both frequencies. Keep the Linux loader adapter
isolated pending a proper optional dispatch contract. Stock driver 2.4.1,
no integrated qualification or promotion.

## 2026-12-17 — Replace compatibility evidence with the matched pilot.2 replay

Exclude stock and compatibility-mode runs from pilot audits and candidate
selection. Reserve them for explicit native Agnocast comparisons. The
[matched replay](../rmw-agnocast/audit-pilot2/matched/README.md) used
the tagged 2.4.1+rmw.1 driver D4B462B6C139F3CCA296C16 and required
deferred history. The new guard checks runtime identity and holds the
device open. All seven frozen failures reproduced, the staged audit
passed 23/23 and the four RMW suites passed 108/108. All 2,340 Path frames
verified. Portable fill improved median publish calls in 7/8 paired blocks
but complete delivery in only 3/8. Withdraw the compatibility-based
end-to-end conclusion. No promotion.

## 2026-12-17 — Adopt ownership fixes and resume the reader lifetime audit

Finalized the two Rolling fork branches fix/return-publisher-loans-after-shutdown,
rcl 7495d4a and rclcpp 2480733e. Reverse application verified the upstream
changes in the Lyrical sources. RCL rejects an invalid publisher before
dispatch and maps middleware publish failures to RCL_RET_ERROR. This is
why the C++ fix returns only a loan rejected for shutdown before dispatch.
The custom allocator constructor issue is separate. Rebuild consumers
together because LoanedMessage remembers the allocation origin.

The [matched run](../rmw-agnocast/audit-pilot2/matched/README.md) supports
adopting the staged ownership fix and Buffer cleanup. Standalone commits
4a4a060, eaf06e1, ad2d50c and b77c02f carry the fixes. The experiment uses
the standalone rcl overlay and commits 5948861c0, cc9bd8b37 and 610ed7b6b.
The rclcpp and rmw_agnocast package trees match. No fill extension is active.
Keep the frozen pilot.2 tag for reproducing the original failures.

The [reader lifetime run](../rmw-agnocast/audit-pilot2/lifetime/README.md)
passed eight cases. Retention kept graph entries and background threads
alive until final release. Three cycles showed no accumulating descriptor
count. Investigate early retirement before concluding the concurrency audit.

### 2026-12-17 — Subscription notification retirement

On 2e3527dee with the matched pilot stack, run
`bash experiments/rmw-agnocast/audit-pilot2/lifetime/retirement.sh` after the
candidate build. The [retirement comparison](../rmw-agnocast/audit-pilot2/lifetime/README.md#callback-retirement-while-a-sample-is-held)
found 60/60 registrations outliving the closure while a sample kept the
C handle alive. Both explicit cleanup and the isolated Lyrical #3376
destructor hunk cleared every registration. Snapshotting the retained
UInt64 also released the graph match. The upstream hunk passed 60 overlap
trials, eight lifetime controls and 27 middleware tests. Keep the hunk
isolated pending review. The upstream fix already exists. Treat active
readers pinned by outstanding loans as a separate resource limitation.

Adopted the Lyrical destructor hunk in both trees (standalone 0ec4eac).
The original comparison is preserved at 50481b389. Rebuild the candidate
with audit-pilot2/candidate.sh and run the retirement script above for the
installed regression. For this incremental rerun, rebuilt only rclcpp in
the candidate prefix with the same serial Release configuration. The
matched module and mapped libraries passed the runtime checks. All 240
trials had zero stale registrations, including 60 with a notification in
progress. All eight lifetime controls and 27 middleware tests passed.
The retained-reader limitation is documented in both tutorials.

### 2026-12-17 — Transport publication errors

At 2cd14d08f with the matched 0ec4eac pilot stack, the
[publication audit](../rmw-agnocast/audit-pilot2/recovery/README.md)
reproduced process exit on six injected publish failures. The driver can
report failure before or after accepting ownership. Compare immediate
error reporting and a single retry only for a proven ENOMEM rejection
with the four commands in the linked replay. Both passed 27 fault cases
and direct finalizer accounting. The immediate-error build without
injection passed the IPC check and all 27 RMW tests. Prefer immediate
reporting pending review. Real memory pressure and recovery of a lost
reclamation list remain unqualified. Review first-use mapping failures
separately because the kernel reports the mapping only once per process.

### 2026-12-17 — Adopt explicit publication errors

Applied the immediate-error variant in both trees (standalone f9054cb).
The original comparison is at f32045ee3. The transport and RMW sources
match the verified clean build. The candidate script now builds the
checked-out transport in a separate colcon build directory to avoid
reusing the frozen composition snapshot. From experiments/rmw-agnocast/audit-pilot2
run `bash candidate.sh`, `bash recovery/build.sh` and `bash recovery/run.sh`.
The matched driver checks, 23 ownership and recovery controls, 27 RMW
tests and 54 report/retry cases passed.

The separate AWF branch fix/report-publish-rejection at 7c62fd77 builds
on de66a931. Related PR #1138 throws on submission errors but does not
separate rejection cleanup from uncertain delivery. On Jazzy with Cyclone
DDS and Clang 18, build the agnocastlib package with colcon Release,
--symlink-install and --cmake-target test_integration_agnocastlib.
Run each PublishFailure.* case separately with the unmodified library
and the new test sources. All three exited 1. Rebuild with the change
and run the full test_integration_agnocastlib binary. All 41 passed.
These are mocked ioctl tests. Issue and PR drafts are in the fork's
.git/pr-drafts/report-publish-rejection-{issue,pr}.md.

### 2026-12-17 — Remote pool mapping under descriptor pressure

On 3840c3044 run `bash experiments/rmw-agnocast/audit-pilot2/mapping/run.sh`
after candidate.sh. See the [mapping comparison](../rmw-agnocast/audit-pilot2/mapping/README.md).
The installed transport retained descriptors after mapping and exited
on EMFILE. Two isolated overlays closed the descriptor after mapping,
allowing both remote mappings with one spare descriptor. With none,
both returned failed batch references. Only range isolation let a
previously mapped writer continue in the transport, direct RMW and
worker cases. The isolation overlay passed the IPC check and 27 RMW
tests. Keep both variants for review. A failed pool requires a reader
process restart. Review subscriber reference-release failures next.

### 2026-12-17 — Close mapped pool descriptors

The original comparison is at 8c1f63131. Adopt descriptor cleanup first
in both pilot trees. Rebuild the checked-out agnocastlib via the candidate
script with BUILD_TESTING enabled for the transport. Run test_ipc with
the matched hook and driver, then mapping/run.sh in audit-pilot2.
The IPC test and all four controls passed, including two remote mappings
with only one spare descriptor. This step leaves mapping errors unchanged.

AWF #1116 covers failures. Branch fix/close-mapped-pool-descriptors at
dcaa8718 covers success. On upstream/main de66a931 apply just the test
and its CMake entry. With the Jazzy workspace dependencies installed,
use Cyclone DDS, Clang 18, Release and colcon build --symlink-install
--packages-select agnocastlib --cmake-target test_integration_agnocastlib.
Run the build-tree binary with --gtest_filter=PoolMapping.*. Descriptor
counts rose from 39 to 40 to 41. Rebuild with the fix. The count remained
constant, both views shared data after unlink, 50 repetitions passed
and all 39 tests passed. The target uses mocked ioctls. Local issue and
PR drafts are in the fork's .git/pr-drafts/close-mapped-pool-descriptors-*.md.
Standalone descriptor commit f1036d4.

### 2026-12-17 — Adopt failed-pool isolation

Following 13e2702e1, keep failed ranges under the process receive mutex.
Account for every granted entry before mapping and release unclaimed
references outside the lock. Preserve errno through cleanup. The selected
variant requires a reader process restart to recover the failed pool.
See [driver-assisted recovery](../rmw-agnocast/audit-pilot2/mapping/README.md#future-improvement--recover-a-mapping-without-restarting-the-reader)
and both tutorials for the limits and future protocol.

Run candidate.sh, mapping/run.sh and lifetime/retirement.sh from
experiments/rmw-agnocast/audit-pilot2. With the matched driver, all eight
installed mapping cases passed. Under EMFILE both readers of the failed
pool reported errors and the independent route delivered the right value.
The mixed batch released all references. The transport IPC test, 23 audit
controls, 27 RMW tests, 240 retirement trials and eight lifetime controls
passed. No latency claim. The AWF descriptor branch is independent.
Native callback and explicit take paths would need a shared failure
policy before porting isolation. The fork's local design draft is
.git/pr-drafts/pool-mapping-recovery-design.md.
Standalone isolation commit 9a7d339.

### 2026-12-17 — Audit reader release, wait ordering and RPC counts

Used 9ed65eee0 and the matched 2.4.1+rmw.1 driver
(D4B462B6C139F3CCA296C16). Use the existing composition environment and
free domain 89. Run these from the experiment root, one at a time.

```bash
audit=experiments/rmw-agnocast/audit-pilot2
bash "$audit/candidate.sh"
bash "$audit/release/base.sh"
bash "$audit/release/run.sh"
bash "$audit/release/ros.sh"
bash "$audit/mapping/run.sh"
bash "$audit/mapping/wait.sh"
bash "$audit/rpc/run.sh"
```

[Final release](../rmw-agnocast/audit-pilot2/release/README.md) reclaimed
250/250 samples during ordinary retirement. Only synthetic failures
triggered process exit. Logging repeatedly failed releases left 64/64
samples pinned until removal. Stopping the reader left one in this
sequential case. Keep that registry experiment separate. No genuine
transient driver error was established.

[Wait ordering](../rmw-agnocast/audit-pilot2/mapping/README.md#waiting-before-taking)
exposed a real discrepancy at EMFILE. The existing eight controls take
first and all passed. The opt-in direct reader rethrows from wait before
storing its exception. Preserving that first wait error while remembering
the failure fixes subsequent calls. Using worker semantics also returns
readiness for a healthy peer in the same wait. Prefer the latter for review.
The two changes are alternatives and neither includes the release prototype.

[Service checks](../rmw-agnocast/audit-pilot2/rpc/README.md) passed through
100 server lifetimes and 200 replies. No failed count ioctl was observed.
No pilot source changes or performance measurements.

Final wait replay completed 45/45 expected outcomes including 10 direct
controls that reproduced the missing error state. Both isolated variants
passed 27/27 middleware tests each. The release comparison without
injection also passed 27/27 and the separate ROS check completed 300
cycles across the installed and experimental builds.

### 2026-12-17 — Retain reader errors discovered during wait

Apply the unified change from the preceding comparison. Remove the direct
rethrow from acquire_routes. The wait set remains usable and the reader
stores its exception for take. The two new direct_wait tests first failed
with exit 4 against the previous implementation. They cover admission
and allocation failures, a second wait without a publication, three take
APIs and a replacement reader. The take-first controls remain in place.

Repeat the previous commands with the current candidate. The mapping
runner now reconstructs both former alternatives in isolated copies.
The matched driver passed 29 RMW tests, 23 audit controls, eight mapping
checks and [45 wait cases](../rmw-agnocast/audit-pilot2/mapping/wait-adopted.txt)
including ten expected reproductions in the original direct path.
The separate release policy comparison passed with 300 ROS cycles,
test_ipc and 29 RMW tests. Both modes now report the injected error on
take. The service test again delivered all 200 replies. The release
policy remains experimental. No timing run.

### 2026-12-17 — Separate poll limits from endpoint exhaustion

On the same matched candidate run limit/run.sh and creation/run.sh
under experiments/rmw-agnocast/audit-pilot2, sequentially. Repeat
creation/run.sh three times. Both change only child descriptor limits.

[Reusing a wait set](../rmw-agnocast/audit-pilot2/limit/README.md)
reproduced the Bazel observation in colcon. The fallback removed all
40 worker-backed wait errors across 20 cycles and passed 29 middleware
tests. The worker itself still failed on its next poll with the soft
limit held below the number of routes plus the stop descriptor. Direct
polling also failed as expected. Defer the partial fallback.

[Creation under EMFILE](../rmw-agnocast/audit-pilot2/creation/README.md)
left no persistent descriptor growth or stale matches in 300 retries.
The first immediate descriptor assertion was too strict during concurrent
graph reads. A bounded settling check and a final count after teardown
passed. Failed graph reads motivated a separate callback check.

### 2026-12-17 — Match notifications after descriptor pressure

Run matches/compare.sh followed by matches/extended.sh under
experiments/rmw-agnocast/audit-pilot2 on the same matched stack.
[Two-process evidence](../rmw-agnocast/audit-pilot2/matches/README.md)
shows a live subscriber counted after pressure while the publisher's
match callback remained silent until an unrelated endpoint appeared.
The watcher had consumed the notification before the record open failed.
Current and single-retry builds each missed five of five callbacks during
the 500 ms post-recovery window. Backoff delivered exactly one in five
of five trials after each of the 200 ms and 2.2 s outages. All 29 tests
passed with backoff. Keep both patches isolated pending review.

### 2026-12-17 — Adopt graph inventory retries

Apply the previously tested backoff variant in both pilot trees. When
opening the graph inventory fails with EMFILE or ENFILE, poll again
after 50 ms and double the interval up to one second. Successful reads
restore the indefinite wait. The comparison runner reconstructs both
older policies in a separate build directory.

With the matched 2.4.1+rmw.1 driver (D4B462B6C139F3CCA296C16) and domain
89 free, run candidate.sh, matches/compare.sh, matches/extended.sh and
creation/run.sh from experiments/rmw-agnocast/audit-pilot2 in that order.
The [installed replay](../rmw-agnocast/audit-pilot2/matches/adopted.txt)
passed 29 middleware tests and 23 audit controls. With EMFILE, all five
persistent matches at each outage length reached the observer before
another graph change. Both older policies missed all five short cases.
All 100 replacement subscriptions delivered, with 87 descriptor slots
free before and after. No ENFILE or timing test. A transient peer that
disappears during an outage may still go unseen.

### 2026-12-17 — Final owner on the subscription notification thread

With cafc8fa59, the matched driver D4B462B6C139F3CCA296C16 and the
candidate overlay, use domain 89 and run retire/run.sh candidate,
retire/build.sh and retire/run.sh self-retire under
experiments/rmw-agnocast/audit-pilot2. The [probe and results](../rmw-agnocast/audit-pilot2/retire/README.md)
separate executor callbacks from low-level notifications. The initial
EventsCBG startup check used the nonvirtual base is_spinning accessor,
which reads a different flag. Using callback completion as the barrier
allowed all three ordinary executors to complete 120 removals per build.

The notification thread releasing the final subscription owner attempted
to join itself. Both initial modes reproduced the uncaught system error
through rcl, rclcpp and a queued burst. Holding an external handle
prevented it. Explicit clear during node removal passed 40 trials plus
two shutdown controls per build. A held sample kept its reader matched
and background reception continued at bounded queue depth until release.
The isolated deferred deletion patch passed 120 last-owner trials and
29 RMW tests. Keep it parked because detached cleanup has no context
teardown barrier. No package edits or timing results.

### 2026-12-17 — Join self-retiring readers at context finalization

Use the same matched stack and the [joinable worker replay](../rmw-agnocast/audit-pilot2/retire/README.md#joining-workers-before-context-finalization)
under audit-pilot2/retire. Run join.sh, run.sh retire-join, slot.sh,
run.sh retire-slot and group.sh after building the two earlier controls.
Both variants passed 29 RMW tests, 120 last-owner trials and 320 grouped
releases. In 40 trials per variant, context finalization waited while the
first notification was blocked and another reader retired independently.
The detached version returned early in all 40. The lazy cleanup thread
missed the loss-only notification path, leaving a match behind. The
handoff variant passed 20 loss-only trials without another thread.
It holds one joinable handle until another retirement or finalization.
Keep this candidate isolated for review. Explicit RMW finalization on
the retiring worker was rejected and recovered on external retry.
High-level context ownership and unloading still need separate checks.
No package changes or timing measurements.

### 2026-12-17 — Verify final context ownership through client libraries

Repeat the [final-owner replay](../rmw-agnocast/audit-pilot2/retire/README.md#final-context-owner-in-the-notification)
on cafc8fa59 with the matched pilot stack and domain 89. The earlier
handoff lost 40/40 inline contexts across rcl and rclcpp. All 40 external
controls released them. The C handle had already been cleared on failure,
so retry could no longer reach the middleware. The isolated final.patch
lets the last retiring worker delete private state and hands its thread
to a process slot. All 80 trials released their caches with zero descriptor
growth. All 29 package tests, grouped retirement, loss, barrier and callback
controls passed. Separate loader probes confirmed process-lifetime library
retention on inline finalization and ordinary unloading otherwise.
Keep the patch isolated for review of this tradeoff and exit ordering.
No timing runs or package edits.

### 2026-12-17 — Adopt joinable reader cleanup and isolate final RPC delivery

Applied final.patch and the two retirement tests to both pilot packages.
Compared package trees with diff -qr. Rebuilt the experiment RMW with
colcon Release, BUILD_TESTING=ON and the existing candidate underlay in
the guarded composition container. Used the pilot driver 2.4.1+rmw.1,
D4B462B6C139F3CCA296C16 with deferred history. Ran ctest in
candidate/build/rmw_agnocast with -j1 -R retirement --repeat until-fail:15
then the full suite with -j1 --output-on-failure. All 31 passed after
moving callback state out of the destroyed subscription in the new test.
The standalone sources were identical and were not built separately.

Follow the [adoption and service replay](../rmw-agnocast/audit-pilot2/retire/README.md#adopted-reader-cleanup-and-service-delivery).
All 80 context releases, 320 grouped releases, 20 loss notifications
and both loader cases passed. Service and client notifications retired
their own endpoints across 100 exchanges with confirmed receipt. Removing
the service before a stopped client could acquire its reply timed out
10/10 times, also 10/10 with a 200 ms delay. Waiting for client admission
worked 10/10 even before application take. Documented the delivery limit
in both tutorials. No driver changes or latency qualification.

### 2026-12-17 — Disclosure audit of gateway, cleanup, code and manuals

Use the [audit checklist and replay](../rmw-agnocast/audit-pilot2/review/README.md)
at 14d030186 with standalone 12c9fb3. Run build, discovery, groups, domains,
routes, exits, size, retry and manual through review/run.sh. The automatic
gateway recovered with a delivery gap. Public graph counts cleared on
publisher loss. A native retired publisher counted until registration
pressure but all 1,024 slots were reusable. Both networks withdrew and
recreated dynamic routes. A 75,430-byte inventory stopped fixed forwarding
on the installed gateway. Narrow scoping and isolated inventory withdrawal
both preserved the fixed route. A second isolated patch expired all 500
stale retry keys in a deterministic reconciliation test. Hold broad mixed
discovery for review. No production edits or performance qualification.

### Adopt gateway discovery withdrawal and retry expiry

Run the [audit replay](../rmw-agnocast/audit-pilot2/review/README.md#reproduce)
with the matched pilot driver. Repeated build, discovery, groups, domains,
routes, size and retry, then peer.sh. The gateway now sends an empty snapshot
with the same island identity and generation while the inventory exceeds
64 KiB. This avoids ambiguous partial matches and keeps fixed routes running.
Expired route retries are removed during reconciliation. The one-second
delay remains. CTest now prepends the gateway source directory to preserve
the sourced Python packages needed by the serializer test.

All three package tests, twelve elections, 240 grouped deliveries and six
route cycles passed. Both networks and launch modes kept fixed forwarding
through overflow. A separate Cyclone DDS container saw the same deliberate
gap in dynamic delivery. No stale retry keys remained after 500 retirements.
Killing the automatic supervisor separately yielded 223/240 deliveries.
See [functional evidence](../rmw-agnocast/audit-pilot2/review/adopted.txt).
The standalone gateway sources match. Timing and physical multi-host
delivery remain unqualified.

### Gateway deployment validation and route representation

At 5af1dc172, configured_routes returned an empty list for discovery-only
deployments with either reliability misspelled. Network selection was checked
later. Validate all defaults before merging overrides. Use a frozen Route
for positional, configured and discovered routes. Build argument lists only
for child launches. Automatic startup passes the original parsed deployment
to the owner so a file edit cannot select a different group mid-election.

Repeat [the matched pilot replay](../rmw-agnocast/audit-pilot2/review/README.md#reproduce)
using run.sh with build, manual, groups, discovery, domains, routes, retry
and size, then peer.sh. [Results](../rmw-agnocast/audit-pilot2/review/configuration.txt)
include 3/3 CTest programs, 240 grouped deliveries, twelve elections,
40 isolated deliveries and six withdrawal cycles. Both networks and the
second Cyclone DDS container kept fixed forwarding during overflow.
Automatic supervisor loss still caused a gap (225/240 delivered).

Additional host checks invoked gateway.py with --config, --join and
--automatic-group for each network and fixed, mixed and discovery-only
deployments. Replacing network_rmw or either default reliability with an
invalid name gave exit 2 and the field name in 54/54 cases. A mocked
Popen at the join boundary confirmed the original JSON survived a file
edit. Both gateway trees match. This is a functional replay only.

### Standalone gateway contract tests

Add route matching and deterministic retry tests to gateway_discovery.
The retry test advances a fake clock and checks that the old topic key
can be released when its delay expires. In a temporary copy, removing
expiry and fixed-topic precedence made the expected assertions fail.

The gateway_frames test drives the Python and C++ destinations through
socket pairs. Both reported one published 67,108,864-byte serialized String
before rejecting a zero header. Both rejected 67,108,865 without a body.
Cyclone DDS and std_msgs are test dependencies. The check covers receiver
framing and the publish call, without asserting delivery to a remote reader.

In an isolated Lyrical shell with Cyclone DDS, run from the repository root.

```bash
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CMAKE_BUILD_PARALLEL_LEVEL=1
colcon build --paths src/rmw_agnocast_discovery_msgs src/rmw_agnocast_gateway --executor sequential --build-base frame-check/build --install-base frame-check/install --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
source frame-check/install/local_setup.bash
colcon test --paths src/rmw_agnocast_gateway --executor sequential --build-base frame-check/build --install-base frame-check/install --return-code-on-test-failure
colcon test-result --test-result-base frame-check/build --verbose
ctest --test-dir frame-check/build/rmw_agnocast_gateway -j1 --repeat until-fail:3 --output-on-failure
```

The clean container omitted /dev/agnocast and the heap hook mount.
All four programs passed with no skips and all twelve repeats passed.
The matched pilot overlay also passed 4/4. Both source trees match.
This step changes tests and test dependencies only.

### Clarify reader and context retirement

Replace begin(bool) with begin_worker and a private reserve_join. The
shared count still increments under the mutex. Only the calling worker
reads its thread-local marker, now set immediately after reserving a join.
The process-level slot must leave that marker pointing to the context.
Document where deletion transfers to the worker and why it must only use
saved locals after deleting the reader.

With the existing candidate overlay sourced in the guarded Lyrical shell,
repeat the rmw_agnocast Release build and CTest portion of candidate.sh.
Run the following additional checks, the first inside that shell and the
remaining commands from the experiment root.

```bash
ctest --test-dir candidate/build/rmw_agnocast -j1 -R '^retirement(_direct)?$' --repeat until-fail:15 --output-on-failure
bash experiments/rmw-agnocast/audit-pilot2/retire/run.sh candidate
bash experiments/rmw-agnocast/audit-pilot2/retire/context.sh candidate
bash experiments/rmw-agnocast/audit-pilot2/retire/group.sh candidate
bash experiments/rmw-agnocast/audit-pilot2/retire/loader.sh candidate
```

[Matched pilot results](../rmw-agnocast/audit-pilot2/retire/clarity.txt)
cover 31 package tests, 30 repeats, 40 external barriers, 80 context
trials with no descriptor growth, 320 grouped readers, 20 loss callbacks
and library cleanup. Repeated context initialization logged warnings about
logging setup. No RCL errors or live graph caches remained. Inline cleanup
still keeps the library resident until process exit. No timing claims.

### Gateway recovery instructions

Checked the manual and automatic restart instructions against the gateway
monitor and the earlier configuration replay. Added discovery eligibility,
recovery exhaustion and a receiver-side check to both tutorials. All 30
Bash blocks in each passed bash -n. Documentation only, no runtime rerun.

### Preserve the service reply teardown comparison

Archived the earlier [grace period and receipt controls](../rmw-agnocast/audit-pilot2/replies/README.md)
with the commands and selected original logs. The grace period failed for
a longer pause and after process exit. Keep application coordination for
one-shot replies. No change to the runtime. Verified patch applicability,
script syntax and log coverage during archival. No new runtime replay.

### 2026-12-18 — Quiet laptop qualification after the pilot audit

Ran the [integrated comparison](../rmw-agnocast/qualification-dec/README.md)
with the pilot driver and checked userspace mappings. The report records
revisions, replay commands, fixture corrections and delivery denominators.
Of 652 workload runs, 648 passed their checks. Four Cyclone road controls
failed, including all three coarse trials. Preserve those failures. The
pilot remained near native in three-LiDAR and tracker workloads, with
clear exceptions for Path, Image and some crop or copy measurements.
No implementation promotion, driver change or physical network claim.

### 2026-12-18 — Universe composition and separate processes

Extended the quiet replay with the [composition matrix](../rmw-agnocast/composed-dec/README.md).
The [method](../rmw-agnocast/composed-dec/METHOD.md) records prerequisites,
launch commands, corrected fixtures and callback checks. The pilot passed
100/100 including view controls, Zenoh 60/60, native 39/40 and Cyclone
50/60. All eleven failures occurred in road replay. Keep both process
layouts and the startup frames in future comparisons. No changes to the
pilot or driver.
