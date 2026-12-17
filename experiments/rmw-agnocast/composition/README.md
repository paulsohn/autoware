# PointCloud2 composition preflight

Use this before reserving a quiet machine. It answers whether the proposed
comparisons exercise different delivery paths. All results here are diagnostic.
The two-CPU container, per-frame validation, disk logs and compatibility
driver make these timestamps unsuitable for comparing latency.

## Prepare the laptop

Run from the Autoware colcon experiment checkout. Use the local Docker Engine,
an active Agnocast device and the Noble heap hook in the location mounted by
[run.sh](run.sh). The host needs no ROS installation. The launcher uses the
local Lyrical image and exported Lyrical filesystem from the
[benchmark environment](../standalone/BENCHMARK.md#prerequisites-and-scope).
It reads the old workspace's universe-root file and two ROS package schemas.
On a different machine set LYRICAL_ROOT to the exported filesystem and SCHEMAS
to the directory containing package_common.xsd and package_format3.xsd.
Keep the standalone Git checkout at ../rmw_agnocast with tag v0.1.0-pilot.2.

Build once and check all cases in sequence.

```bash
bash experiments/rmw-agnocast/composition/smoke.sh --build
```

Repeat without rebuilding or select one case.

```bash
bash experiments/rmw-agnocast/composition/smoke.sh
bash experiments/rmw-agnocast/composition/run.sh check native --cases ipc
bash experiments/rmw-agnocast/composition/run.sh check cyclone --cases off ipc
bash experiments/rmw-agnocast/composition/run.sh check zenoh --executor single --cases mixed
bash experiments/rmw-agnocast/composition/run.sh check agnocast --view --loan --cases separate off
```

The build uses colcon, Clang 21, Release, one compiler job and isolated
install prefixes. Native comes from the 2.4.1 Lyrical port at 72a719315.
[components.patch](components.patch) applies the agnocast_components portion
of AWF commit fb069248 to replace the removed ament_target_dependencies macro.
The three ROS arms share the pilot's rcl and rclcpp, the same component
binary and the experiment's standalone CIE. Native uses its own CIE and
Cyclone for the component manager. Native cloud traffic uses Agnocast with
bridging and agent startup disabled. Zenoh runs its router inside the test
container. Avoid concurrent Agnocast jobs on domain 87.

## Interpret the checks

Each source sends five 1 MiB clouds at 10 Hz after matching all readers.
LoadNode creates the components in real containers. The publisher uses a
unique pointer for ROS and a publisher loan for native. The ordinary ROS
reader accepts a const shared pointer. The explicit view arm opts into
the agnocast Buffer backend. The additional loan arm requires a real
middleware loan. Lyrical rclcpp disables publisher loans when intra-process
communication is enabled, so that arm only runs with ROS IPC off.

| Case | Arrangement |
| --- | --- |
| separate | One manager per endpoint, ROS IPC off |
| off | One manager, ROS IPC off, ROS arms only |
| ipc | One manager, ROS IPC on for ROS arms, native shared memory for Agnocast |
| fanout | One manager with two local readers |
| mixed | One manager with a local reader and a second process recording the same topic |

On native Agnocast the fixture only sends CPU Buffers. The reader gets the
const vector reference while holding the message loan. It avoids calling
virtual methods on a publisher-owned Buffer across process boundaries.
The recorder moves the verified byte copy into a process-local PointCloud2
before serializing on every stack.

The mixed arm uses a typed rosbag2_cpp writer on every stack. It measures a
specific application pattern. It does not establish the cost of the generic
ros2 bag record CLI or a network gateway. Each bag is closed, opened as MCAP
and checked against the expected sequence and every payload byte.

Under build/composition/diagnostics each invocation has its own config, CSV
traces, process logs and mapped library hashes. Inspect runtime.json for the
pilot driver capability. The publisher's ipc column counts local ROS IPC
subscriptions or holds -1 for native. A reader reports its IPC option
and the actual ROS MessageInfo.from_intra_process flag in from_ipc.
Native readers write -1 for that flag.
Compare addresses only for the same frame. Check delivery flags alongside both addresses.
The allocator can reuse a released payload address inside a single process
even with IPC disabled. Native uses fixed mappings across processes. Matching
addresses across arbitrary ROS processes alone cannot prove shared storage.
The reader records the backend before accessing bytes, then deliberately
copies and verifies them. Source ready_ns precedes publish, reader ready_ns
marks readable storage and copy_ns marks the completed private copy.

Before timing, freeze the complete stack using the
[integrated replay rules](../standalone/BENCHMARK.md#production-qualification).
Use warmup, repeated balanced orders, CPU and delivery accounting, and
a quiet host. Keep the synthetic transfer separate from the Universe crop
and three-LiDAR workloads. Those algorithms create new outputs so apply
identity checks per edge, never across a transform.
