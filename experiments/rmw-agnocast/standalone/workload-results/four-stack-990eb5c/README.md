# Four-stack laptop replay · 2026-12-15

Keep 990eb5c as the evaluation candidate. The road graph supports
the case for shared memory. A uniform 1.2× native latency claim does
not survive the smaller graphs. There is no prior-version arm here,
so the gaps do not measure a regression caused by selective wakeups.

RMW means rmw_agnocast. Native means Agnocast. Each pair shows p50/p95.
Take the median of each statistic across valid launches, with equal
weight per launch. Two rounds give limited evidence on tails. Keep the
per-launch CSVs for variability and failure analysis.

## Buffer ownership by workload

The replay used different reader policies across graphs. **The road results include application cooperation.** They cannot predict the saving from changing only `RMW_IMPLEMENTATION` in an existing project.

| Workload | What the rmw_agnocast fixture exercised |
| --- | --- |
| Path | Loaned message with 64 poses and an address check. No dynamic byte Buffer comparison. |
| Straight and branched crop (original cpp) | Typed input with the fixture's CPU request and ordinary publication. No explicit shared views. The fixture still uses adapted crop code. |
| Three-LiDAR | `SYNC_STANDALONE_OWNERSHIP=crop-view` and `SYNC_TYPED_CROP_CONTROL=1` enabled view access through the crops and synchronizer. |
| Road | `BENCH_WIRE=option-b` and `ROAD_EDGE=paired` used view-aware crops, synchronizer and edge reader with ordinary publication. The reader timed access and then a private copy of the same frame. Both measurements include upstream views. |
| Explicit ownership | Separate straight crop runs with CPU, views and views plus loans. The [branched follow-up](../branch-990eb5c/README.md) repeated these controls on the longer path. |

These switches belong to the benchmark fixtures. The shared views use the Agnocast Buffer backend. Selecting the wire format alone does not enable them. Follow the [replay checklist](../../BENCHMARK.md#buffer-ownership-in-comprehensive-replays) before comparing an unchanged application with an adapted one.

## Recorded road graph

| Grid | Stack | Valid | View ms | Copy ms | Tracker ms | CPU s | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| coarse | RMW | 2/2 | 2.85/5.20 | 2.97/5.74 | 24.68/36.24 | 10.06 | 1100 |
| coarse | Native | 2/2 | 2.62/5.38 | 2.75/5.71 | 27.08/51.54 | 13.08 | 1062 |
| coarse | Cyclone DDS | 0/2 | — | — | — | — | — |
| coarse | Zenoh | 2/2 | 8.00/12.40 | 8.05/12.52 | 27.69/40.75 | 13.65 | 1220 |
| fine | RMW | 3/3 | 2.65/4.89 | 2.76/5.63 | 56.70/80.63 | 19.27 | 1052 |
| fine | Native | 2/3 | 2.39/5.03 | 2.50/5.40 | 59.54/123.01 | 22.76 | 1513 |
| fine | Cyclone DDS | 0/2 | — | — | — | — | — |
| fine | Zenoh | 2/2 | 8.03/14.48 | 8.07/14.60 | 65.31/110.55 | 25.37 | 1243 |

The RMW view and completed copy medians were within 11% of native
on both grids. The RMW used fewer CPU seconds than native or Zenoh.
Memory peaks varied. The fine-grid RMW tracker p95 ranged from 80.56
to 119.75 ms. Zenoh beat it in the first fine run and lost in the
second. The extra fine pair passed recording on both stacks. See
[all attempts](road.csv), including the rejected native and Cyclone DDS
runs. No Cyclone DDS road latency estimate met the delivery criteria.

## Path and crop latency in microseconds

| Case | Hz | RMW | Native | Cyclone DDS | Zenoh | RMW/native |
| --- | --- | --- | --- | --- | --- | --- |
| path | 10 | 74.8/119.5 | 43.8/64.2 | 182.5/289.2 | 217.1/328.4 | 1.71/1.86 |
| path | 50 | 54.2/72.1 | 28.7/49.8 | 135.0/217.6 | 130.6/187.5 | 1.89/1.45 |
| straight | 10 | 593.1/827.2 | 405.8/683.0 | 1267.3/1702.4 | 1017.2/1506.2 | 1.46/1.21 |
| straight | 50 | 438.4/672.8 | 278.4/563.9 | 1152.8/1489.6 | 1211.2/1747.0 | 1.57/1.19 |
| branched-tap | 10 | 578.9/970.9 | 369.1/661.1 | 1434.8/2059.5 | 1086.2/1616.7 | 1.57/1.47 |
| branched-tap | 50 | 411.0/545.5 | 342.3/559.7 | 1279.6/1827.1 | 847.1/1210.5 | 1.20/0.97 |
| branched | 10 | 895.6/1436.5 | 645.7/1047.2 | 1877.3/2749.9 | 1462.7/1965.2 | 1.39/1.37 |
| branched | 50 | 657.7/841.8 | 582.2/1036.5 | 1712.0/2495.2 | 1136.5/1720.5 | 1.13/0.81 |

The 10 Hz Path median costs about 31 µs more than native. The 10 Hz
single crop adds about 187 µs. The absolute gap matters alongside the
ratio. The branched 50 Hz sink meets the target on both percentiles.
The RMW is faster than both network stacks across these table entries.

## Three-LiDAR full-group latency in milliseconds

| Case | RMW | Native | Cyclone DDS | Zenoh |
| --- | --- | --- | --- | --- |
| nominal | 2.79/12.66 | 2.89/12.51 | 2.88/12.47 | 3.03/14.72 |
| double | 2.85/13.43 | 2.42/11.13 | 2.92/12.32 | 2.31/10.37 |
| jitter | 17.03/20.65 | 17.30/18.52 | 18.09/22.30 | 17.88/19.76 |
| saturation | 2.49/7.66 | 3.18/9.40 | 4.46/14.08 | 2.61/7.82 |

Zenoh leads at double rate. Under the competing timers all eight valid
launches delivered 32/32 at the sink and on each branch. With a deliberately
slow sink the RMW and both network controls paired 123/130 outputs in
both trials. Native paired 57/130. All recovered by the last 12 groups.
The RMW retained older work, with full-group median age around 1.26 s
versus 0.25 s for native. More delivery can mean less freshness.

## Explicit ownership on the RMW

The separate straight crop control below uses identical binaries across
three modes. CPU requests ordinary CPU buffers. View checks shared
read access at both readers. Loan adds direct publisher loans at both
writers. Times are in microseconds.

| Hz | CPU | View | Loan |
| --- | --- | --- | --- |
| 10 | 567.4/927.6 | 587.4/917.1 | 507.4/680.6 |
| 50 | 429.9/605.9 | 428.0/580.7 | 367.8/506.3 |

Compared with CPU, loans reduced the crop median by 11% at 10 Hz and
14% at 50 Hz. Views alone did not consistently help. The end-to-end crop
median still exceeds the native baseline. The next
useful measurement is to split publish, wake, take and callback dispatch
with matched loans. Do not assume that the entire difference is intrinsic
to the RMW interface.

## Reproduction and limits

This is a same-laptop colcon comparison on an AMD Ryzen 9 8940HX. The
[73-component product test](../selective-990eb5c/regression/README.md)
is separate. No cross-host, gateway or GPU timing is included here.

Use the Lyrical Docker setup and release builds from
[the selective wakeup qualification](../selective-990eb5c/README.md)
and the [matched Universe recipe](../codec-regression-629a9d6/README.md).
The local fixture checkout was a39a358789. Reuse the Clang 21 Release
plugin from 990eb5c and its transport, matching the standalone source
and experiment 8ae93b09a. The [binary hashes](artifacts.sha256) identify
the local inputs. Use the stripped ROS prefix for the standalone RMW,
the original native-enabled install for Agnocast, and the network builds
for Cyclone DDS and Zenoh. Each launch ran alone in a private IPC and
network namespace, with loopback and a private Zenoh router when needed.
Docker limited each graph to 1900 MiB with no swap. The local harness and
raw measurements are under build/early/generic/full-990eb5c in
autoware-buffer-clean. They require the provisioned overlays and road
dataset. This directory records results, not a portable distribution of
the fixtures.

### Road replay

Run series.sh from the fixture checkout. For the follow-up, run
queue.sh native-fine-3 cpp-fine-3 and append its output to series.log.
Each launch replays 285 three-LiDAR groups plus concurrent odometry and
stop filtering. Use 0.5 m and 0.25 m clustering cells. Retain startup
frames. The second round reverses stack order within each grid. The third
fine-grid pair follows a recorder miss. Keep it separate from the two
planned rounds. The first setup attempt passed the payload checks but
the mapping probe failed. Replace it with cpp-coarse-1r. Check the mapped
plugin and both optimized Universe component inodes inside the container.

[Road timings](road.csv) start at first publication, except prep
(input preparation) and total (preparation through tracker). View is
the first readable edge sample. Copy ends after materializing a private
CPU copy. Native Agnocast loans its input and hands off to Cyclone DDS
downstream. The standalone RMW uses ordinary publication and remains
active downstream. These are complete configurations with different
ownership and executor paths. CPU is cgroup CPU seconds from the start
signal to source exit. Peak is container memory. Require matching live
cloud widths and CRCs, complete tracking and MCAP cloud and trajectory
readback. A blank recorded count means the check stopped before bag
validation. Keep failed rows for diagnosis and exclude them from rankings.

All four Cyclone DDS launches failed. Three missed group zero at the edge.
One more group appeared at the edge but lacked a live frame. For 21
other groups, recomputing the crop and trying sensor subsets matched
the two side inputs by width and CRC. The top sensor was absent. The
[subset audit](subsets.txt) lists zero-based group, width, CRC, view
latency in ms and matching input order. Delays of 81.37–83.65 ms suggest
the 80 ms synchronization timeout. Sensor arrival times were not traced.
Native fine round 2 delivered all live frames but MCAP missed group 66.
The recorder is downstream of the native handoff.

### Smaller graphs

Use paths.sh for 64-pose Path messages and batch.sh for the crop and
synchronization fixtures. Run the reverse order in round two. Path uses
bundled CIE for native, standalone CIE for the RMW and single-threaded
network readers. Verify shared object, pose array and nested string
addresses on both shared-memory stacks. Crop uses bundled CIE for native
and standalone CIE for the three ROS filters. Send 32,768 points per
frame. In the branched case record a tap after the first crop and a
second subscriber after the next crop. Both readers validate payloads.

[Small graph results](small.csv) verify all 60 frames and time the final
50 in microseconds. CPU is user plus system time for the Python runner's
children, including startup and teardown. Memory is the largest child
RSS. Tap rows duplicate the same graph resources. Avoid shell replacement
of the setup process by adding a trailing shell command after Python.
Check that child usage is zero before launch. Setup subprocesses had
already charged 2.60 CPU seconds to the first RMW 10 Hz straight run.
Replace round 1 straight and branched 10 Hz and straight 50 Hz for all
stacks with round 3. Round 1 branched 50 Hz already used the correction.

[Synchronization results](sync.csv) time full three-sensor groups from
the source timestamp to the sink. Partial groups intentionally wait on
missing or delayed inputs. They count toward verification and stay out
of the full-group percentiles. Small samples of 6–16 full groups per
ordinary launch make p95 particularly sensitive to startup. Graph CPU
includes the launch process. Branch ages include partial groups. Zero
branch counts outside saturation mean branch ages were not collected.
Overflow sleeps 125 ms on the first 68 cloud callbacks. Missing pairs
are allowed only before the final 12 groups. Compare delivery before
latency because surviving samples differ between stacks.

### Middleware checks

Use functional.sh in the stripped overlay. Repeat lease five times and
poll_default twenty times after the IPC test and 25 RMW scenarios. Check
long topics, idle shutdown, ten graph-cache trials and 100 endpoint
cycles with four observers across two contexts and domains. All passed.
[Churn](churn.csv) separates first use in four processes from 200
subsequent create, send, verify and destroy cycles. [Mixed](mixed.csv)
checks a Python Image round trip through a C++ relay to typed and raw
readers. Verify 110 per size and time the final 100. [Loans](loans.csv)
rotates four cases over four rounds of 60 messages each. Fixed payloads
use 512 KiB. Variable sizes repeat 512, 512, 256, 512, 64 and 64 KiB.
Check sender and reader addresses on every frame. Delivery starts after
preparation. Total includes preparation. Shared addresses matched the
expected transfer or fallback on all 960 frames.

### Pressure and ownership controls

Require [two competing timers](pressure.csv) on the near crop with a reader depth of
eight, restricted to CPUs 2–4. Each timer must overlap the other and
consume about 900 ms of thread CPU. The old Buffer crop omitted the
competitor instrumentation, so discard RMW saturation rounds 1 and 2.
Use the filter callback block from region-stall.patch before selecting
the Buffer subscription. Pass the selected depth to both subscription
paths. Rebuild the local fixture in pressure/src with build.sh using
colcon, Clang 21, Release and one job, capped at 3600 MiB. Use pressure.sh
to repeat the RMW trials as rounds 3 and 4. Verify 32 synchronized groups
and both region branches per launch. The correction changes launch order,
so differences of a few tenths of a millisecond deserve a paired rerun
before tuning.

For detail.sh, rebuild both components with the same generic Buffer
reader. Omit the endpoint's unused native route-count diagnostics, which
reference removed discovery functions. On the ordinary ROS build the old
wrapper loan switch did not instantiate a loan publisher. The preliminary
run failed its loan count assertion and was discarded along with its
controls. Use the [fixture changes](ownership.patch) on the prepared
filter and endpoint for direct rclcpp loans. Use the same binaries for
CPU, view and loan. For view and loan set acceptable_buffer_backends to
any, require the agnocast backend and borrow its bytes through try_share
at the filter and sink. For loan, also fill the source and filter
publisher loans directly. Require identical output frames in this
test and verify 60 successful loan publications from each publisher.
This checks the publisher API and receiver backend. It does not prove
that every dynamic allocation was transferred without copying. Source
preparation precedes the stamp and the sink records callback entry
before validating bytes. Compare with the image address checks above.
