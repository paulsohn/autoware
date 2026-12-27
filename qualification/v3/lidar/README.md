# Three LiDAR inputs, composition and road replay

**Keep the explicit Buffer subscriptions.** Pilot 5 beat Zenoh SHM on
steady three-LiDAR delivery with separate processes and with just the
processing nodes combined. In both layouts it still trailed the native
client on median latency. Composing every endpoint changed the ranking.
The original road replay favored Zenoh SHM at p95 when startup counted,
and Pilot 5 after warm-up.

These are laptop measurements at `06d80e6` with the hybrid storage visitors.
All stacks used the same extended 3.0.0 kernel module
`EC5AE9753A89A370697274E` and frozen Lyrical rcl and rclcpp libraries.
The coupled control used the AWF 3.0.0 client. The split control used
the extracted client. Neither control tested the stock DKMS driver.
The measured builds used colcon, Clang 21 and Release optimization.
The [binary hashes](results/binaries.csv) identify the main artifacts.
The two throwaway variations under `reserve` and `registry` ran separately.

## How to read the timings

All tables report milliseconds. Each cell summarizes per-launch percentiles
using the median across rotations. Percentiles use inclusive interpolation.
Keep launch order, failures, first arrivals and maxima in view when
interpreting small differences. The fixed warm-up boundary is ten groups.
The [summary](results/summary.csv) and [per-launch data](results/timing.csv)
include startup, all groups and steady results separately. Each run has
120 groups. No warm-up exclusions apply to correctness, recording or CPU.

The synthetic source precomputes 32,768 16-byte points per sensor. It
publishes left and right at 10 Hz and top at 5 Hz. The real Universe crop
components keep 16,384 points per input and the synchronizer transforms
and concatenates the results. Time starts immediately before publishing
the group. Preparation is reported separately. The top-publisher timestamp
also lets us measure from the last input's release. Even groups have all
three sensors. Odd groups intentionally time out at 40 ms. Keep them
separate. Each launch contributes 55 steady complete groups.

### Complete groups, first readable bytes

Cells show steady median / p95 across six rotations. The crop components
share a single-thread executor. Synchronization uses standalone CIE for ROS
and bundled CIE for Agnocast. The synthetic sink uses a single ROS
executor thread or the native CIE, respectively. The component fixture loads the actual
node factories in a static container with fixed executor assignments.
TF and the Zenoh router stay external.

| Stack | Separate | Crop + sync | All endpoints |
| --- | ---: | ---: | ---: |
| Coupled native | 1.34 / 2.04 | 1.36 / 1.84 | 1.13 / 2.28 |
| Split native | 1.32 / 2.01 | 1.36 / 1.80 | 1.13 / 2.30 |
| Pilot 5 views | 1.78 / 2.27 | 1.83 / 2.22 | 1.70 / 2.42 |
| Cyclone DDS | 3.08 / 3.30 | 2.68 / 2.84 | 2.50 / 2.68 |
| Zenoh | 2.87 / 3.16 | 2.58 / 2.81 | 1.81 / 2.01 |
| Zenoh with SHM enabled | 2.35 / 3.03 | 2.23 / 2.58 | 1.79 / 1.98 |
| Pilot 5 with ROS IPC | — | 1.94 / 2.43 | 2.00 / 2.45 |
| Cyclone DDS with ROS IPC | — | 2.60 / 2.85 | 1.58 / 1.78 |
| Zenoh with ROS IPC | — | 2.54 / 2.77 | 1.52 / 1.73 |
| Zenoh SHM configuration with ROS IPC | — | 2.21 / 3.26 | 1.54 / 1.72 |

Pilot 5 beat Zenoh SHM on steady p95 in 6/6 separate and 6/6 processing-only
rotations with middleware delivery. With every node together, Zenoh used
a local session even with ROS IPC off. With ROS IPC on, all four ROS
configurations recorded zero cloud publications through rcl. The difference
in this last column cannot be attributed to interprocess SHM throughput.
Native composition keeps the Agnocast transport and has no ROS IPC variant.

Three further fully local IPC rotations gave 1.54 / 1.75 for Zenoh,
1.48 / 1.77 for Zenoh with heaphook preloaded and 1.91 / 2.36 for Pilot 5.
Preload alone was insufficient to reproduce the difference. The processes
still have different middleware state and auxiliary work. Three separate
single-thread synchronizer controls gave 1.75 / 2.19 for Pilot 5 and
2.42 / 2.73 for Zenoh SHM. Changing that executor did not reverse the ranking.

### Why the earlier nominal result looked different

All six original nominal Pilot 5 logs counted 60 CPU inputs and zero
views at both crop and sync. The original verifier measured CPU-ready
arrival for only eleven complete groups after skipping groups 0 and 1.
[Reapplying that window](results/short.csv) to the new fixture recovers
the old ordering. This is a window sensitivity check on a longer run,
not a second launch of the old fixture.

| Complete groups 2, 4, …, 22 | Median / p95 |
| --- | ---: |
| Previous Pilot 5 CPU | 3.19 / 4.00 |
| Current Pilot 5 CPU | 3.22 / 4.03 |
| Current Pilot 5 views, first read | 2.71 / 3.40 |
| Current Pilot 5 views, verification copy ready | 3.16 / 3.92 |
| Current split native, first read | 2.24 / 3.16 |
| Current Zenoh SHM | 2.45 / 2.98 |

Zenoh SHM still wins this short comparison against Pilot 5 even with
views. The early frames and the requested ownership both matter.
Keep the short result available alongside the steady result.

### Which storage reached the callback?

The primary Pilot 5 run checks 300 crop views, 300 synchronizer views and
120 sink views per separate launch. The sink first checks that bytes are
readable. It then makes an independent verification copy and checks point
contents, sensor membership, offsets, metadata and timeouts. The CPU control
checks the CPU backend at the sink. In ROS IPC cases a CPU message can still
share an in-process owner. A CPU count does not prove a deep copy.

| Separate Pilot 5 inputs | Median / p95 readable | Median / p95 CPU-ready |
| --- | ---: | ---: |
| CPU throughout | 2.30 / 2.80 | 2.30 / 2.80 |
| Sync view only | 2.25 / 2.84 | 2.25 / 2.84 |
| Crop and sync views | 2.21 / 2.78 | 2.21 / 2.78 |
| Crop, sync and sink views | 1.78 / 2.27 | 2.19 / 2.70 |
| All views, late output loan | 1.77 / 2.38 | 2.22 / 2.83 |

Measured from the last publisher's release, first read took 1.44 / 1.69
for Pilot 5, 0.95 / 1.20 for split native and 2.18 / 2.87 for Zenoh SHM.
This interval includes publication of the last message. The elapsed
time before its release depends on publication of the first two.

The split native CPU-ready result was 1.70 / 2.39. Its readable median
still leads Pilot 5 by 0.46 ms. The Pilot 5 ratios to split native at
first read were 1.35× median and 1.13× p95. The 1.20× milestone remains
unmet for the median. The verifier pays the later copy on every shared run.
ROS IPC bypasses the RMW at the internal crop edge and uses views at the
two external edges. Full IPC bypasses all three. The
[publication counts](results/routes.csv) and [storage counts](results/resources.csv)
are independent checks. Native crop uses the client loan API outside the
ROS view counters.

**Loan ownership.** The original output adapter borrowed after filling a
different vector. None of 720 publisher payload addresses survived to the
sink. The publisher requires the reserved address and capacity, and at
least half the capacity in use. A separate build borrowed before filling
and reused the reservation. In four alternating pairs, 240/240 shorter
outputs retained their address and 0/240 larger ones did. The previous
size fits a partial after a full cloud. The next full cloud must grow.
The same-build full result changed from 1.75 / 2.25 to 1.81 / 2.35,
and partial from 41.44 / 41.90 to 41.48 / 42.01. Keep ordinary publication.
A shared receiver view alone says nothing about publisher-side transfer.

**Diagnostics.** [Two traced runs per arm](results/stages.csv) used
separate launches with timestamp logging and 20 ms process sampling.
The table pools complete groups by period. In the steady Pilot 5 trace,
last crop take was at 1.39 ms versus 1.12 for Zenoh SHM. Last synchronizer
take to callback took 0.010 versus 0.008 ms. Last callback to output
publication took 0.197 versus 0.170 ms. Output publication start to first
read took 0.192 versus 0.749 ms. With a CPU sink the Pilot 5 interval
was 0.631 ms. These intervals overlap and cannot be added to predict
end-to-end percentiles. Native client internal rcl stages are blank.
Median sampled Pilot 5 crop / sync minor faults fell from 218 / 271 early
to 9 / 0 steady. The 90 ms observation window includes other work.
First-touch and mapping costs are plausible contributors, without causal
proof. The [raw stage records](results/trace.csv) preserve the observations.
The collector still held two views when its workers exited. Independent
[post-destruction probes](results/owners.csv) found all 72 owners released
in both the ordinary and late-loan runs.

## Road replay

The recorded clouds arrive in complete triples. These times include
preparation, the crop and sync stages, an explicit handoff copy and
relay, up to callback entry in the original Python projection. Both
native stacks use Cyclone DDS downstream of the handoff. The pilot
requests Buffer views at crop, synchronization and handoff, with checks
in the consumers. Python conversion, a recorder and PCL point creation
are real materialization boundaries.

| Stack | Fine p95 all → steady | Coarse p95 all → steady | Fine tracker steady p95 |
| --- | ---: | ---: | ---: |
| Coupled native | 10.57 → 8.36 | 12.96 → 11.09 | 55.02 |
| Split native | 10.72 → 8.66 | 12.89 → 10.91 | 55.08 |
| Pilot 5 | 9.90 → 6.72 | 12.86 → 8.51 | 53.25 |
| Cyclone DDS | 17.58 → 17.40 | 22.65 → 22.32 | 63.88 |
| Zenoh | 10.12 → 9.06 | 12.52 → 11.45 | 55.82 |
| Zenoh SHM | 8.81 → 7.48 | 10.94 → 9.38 | 53.67 |

All [six slowest clouds](results/road_tails.csv) in each of twelve
original Pilot 5 launches were in the first ten frames. Zenoh SHM had
a slower first fine-grid cloud (62.20 vs 25.33), yet fewer slow frames
after it. The first ten fine-grid frames had median 10.20 for Pilot 5
and 9.04 for Zenoh SHM. This is enough to move p95 on 120 samples.
Pilot 5 had lower steady cloud p95 in four of six fine-grid pairs
and all six coarse-grid pairs. Fine tracker p95 including startup
was 55.57 vs 54.64. Keep the startup cost visible to deployments
that need useful output immediately.

The steady fine-grid path to the handoff was faster on Pilot 5
(2.44 vs 3.88 median from prepared input). The interval from the end of
its private copy to Python callback was slower (2.66 vs 1.29). The
[whole launch CPU](results/cost.csv) was 11.54 vs 12.52 CPU seconds.
Peak child RSS is the largest single child, not the sum of processes.
The frozen replay's sampled graph memory was 622 vs 929 MiB. Shared
pages can appear in more than one process.

### Two controls on the road result

* Combining crop and sync in one process gave steady fine-grid p95
  6.48 vs 7.20 with IPC off and 6.43 vs 7.02 with IPC on. Coarse
  p95 was 8.29 vs 8.72 and 8.66 vs 8.37 respectively. The source,
  relay, recorder and perception nodes stayed external. Three rounds
  per layout give less precision than the original six.
* The typed adapter pins the C++ subscription while Python reads a
  NumPy view. A new XYZ array must still be published. Both projection
  and clustering checked 120 shared inputs per Pilot 5 run. The paired
  CPU control checked 120 CPU inputs each. Fine steady cloud p50 / p95
  was 3.09 / 4.46 with views and 3.16 / 4.65 with CPU. The tracker p95
  was 51.90 vs 51.66. The larger difference from the original Python
  callback includes the adapter and executor change. A callback-entry
  improvement does not establish a tracking improvement.

### Coverage and failures

The primary three-LiDAR matrix completed 180/180 launches. Another 26
timed controls covered the executor, preload and output reservation.
There were 30 smoke runs and 18 instrumented launches. One additional
single-thread Zenoh SHM attempt had too much loopback traffic to count.
For interprocess comparisons the test requires loopback bytes below
30% of ordinary Zenoh in the corresponding run. The separate Zenoh SHM
median was 1.41 MB vs 316 MB. This detects gross fallback but cannot
prove the transport of every message.

Road results include 72/72 original, 58/60 composed and 42/42 typed
launches after retries. Two fine-grid Cyclone DDS combinations each
lost one of three rounds, one with IPC on and one off. The
[rejected attempts](results/retries.csv) include 34 Cyclone DDS road
runs, three split and three coupled. The native failures had all 120
handoff outputs but lost a live or recorded sample downstream. Many
Cyclone DDS failures were already missing input at crop, most often
in the first group. No Pilot 5 launch in these timing matrices failed
its checks. All latency tables are conditional on validated delivery.
Never silently replace missing rounds with the separate startup control.

**Cyclone DDS control.** In the [separate fine-grid check](results/startup.csv),
two of eight default launches passed. The six failures had 356–358 of
360 inputs at crop and 13–98 UDP receive-buffer errors each. Extending
the pre-release delay from 0.5 to 2.5 seconds did not prevent losses.
Repeating the same schedule with an 8 MiB Cyclone DDS socket receive
buffer passed all eight launches with zero errors. This supports local
receive pressure as a contributor. The namespace counters cover all
sockets and the two configurations ran sequentially. They cannot assign
an individual loss to a particular socket or explain every earlier
failure. Preserve the default baseline and use the explicit setting
as a reliability control. These extra runs are outside the timing matrix.

## Shutdown qualification

**Resolve the pilot rclcpp registry lifetime before the soak.**
The native component preflight crashed after verification in static
teardown. The backtrace led from the managed TF provider to NodeBase
destruction and an erase in the node mutex registry. A normal component
manager constructs its own node before loading plugins. All timing runs
use this order with the original binaries. The isolated shutdown probe
deliberately omits that first management node.

The registry was introduced by the local cache synchronization change
`8f04c57`. If a static provider initializes first, its node can outlive
the function-local registry. The node's deleter still erases its entry.
A weak witness in [the minimal probe](late.cpp) expired while the node
was alive in all six frozen tests, three on Cyclone DDS and three on
Pilot 5. All six failed after returning from main. In the component
reproduction, all twelve graphs verified their clouds. Seven failed
on exit. See the [36 outcomes](results/shutdown.csv).

The [candidate](registry.patch) gives the registry and fallback lock
process lifetime. It passed all eighteen repeats. Entries are still
erased per node. The singleton and any retained bucket capacity survive
until process exit. A more involved alternative is to make the registry
itself shared and pin it explicitly for every late user, including the
node deleter. Relying on a management node to control destructor order
is fragile. Keep the patch separate until adopted and rerun lifecycle
and shutdown tests against the rebuilt pilot. The cause is specific
to the local patch. It does not establish a defect in upstream rclcpp.

## Repeat on the fixture host

Start in this experiment checkout. Use fresh scratch directories.
The scripts rely on the frozen `bench-06d80e6/graph` Lyrical Docker
fixture, its installed overlays and road data, the matching
`build/road-candidate` fixture source, and Autoware workspace
`autoware-rmw-transport` at `b763134de`. They do not provision those
inputs on a new host. Keep the driver idle, AC connected, swap disabled
and the display on. The runner checks this laptop's sysfs paths, rejects
suspends around measured launches, and checks for at least 8 GiB available
memory and 10 GiB free disk. Allow additional disk space for failed bags.
Docker builds are sequential with at most two compiler jobs. The watch
script takes the pilot campaign lock and samples host memory.

```bash
export pilot=$HOME/workspace/rmw-agnocast-v3
export q=$PWD/qualification/v3/lidar
mkdir -p build
mkdir build/lidar-repeat
cd build/lidar-repeat
bash "$q/stage" road
bash "$q/watch" bash "$q/series" build
bash "$q/watch" bash "$q/series" smoke
bash "$q/watch" bash "$q/series" trace
bash "$q/watch" bash "$q/series" single
bash "$q/watch" bash "$q/series" measure
bash "$q/watch" bash "$q/series" road
bash "$q/stage" composed
bash "$q/watch" bash "$q/series" composed
```

The composition command returns nonzero on exhausted retries. Inspect the
logs and retain unsuccessful slots. The final report allows missing
Cyclone DDS road timings explicitly. The other controls are independent.
If a Zenoh SHM traffic check fails, preserve the rejected attempt
and its marker under a separate `-failed-` directory before repeating
that slot. Do not classify same-session delivery as interprocess SHM.

```bash
bash "$q/watch" bash "$q/series" cluster
bash "$q/stage" typed
bash "$q/watch" bash "$q/series" typed
bash "$q/watch" python3 -B "$q/hook.py"
bash "$q/watch" bash "$q/extra" prepare
bash "$q/watch" bash "$q/extra" reserve
bash "$q/watch" bash "$q/extra" compare
bash "$q/watch" bash "$q/extra" owners
bash "$q/watch" bash "$q/extra" registry
bash "$q/watch" bash "$q/extra" exit >exit.log 2>&1
bash "$q/stage" startup
cd startup
bash "$q/watch" python3 -B "$q/startup.py"
cd ..
bash "$q/stage" udp
cd udp
bash "$q/watch" python3 -B "$q/startup.py"
cd ..
python3 -B "$q/report.py"
python3 -B "$q/window.py"
python3 -B "$q/check.py"
```

Inspect `report/retries.csv`, `report/startup.csv` and
`report/shutdown.csv` before interpreting the timings. A successful
export means the checks ran and evidence was collected. It is not
a blanket pass for the stacks being compared.
