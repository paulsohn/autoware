# Pilot 5 Image experiments

Local experiment starting at 0f220b9efb6895000fdaedbaee00f8074c92a6a4.
The qualified Pilot 5 installation and native client share the Pilot 4 driver,
transport and heaphook. There is no change to these layers, rcl, rclcpp,
the executor, or the application benchmark binaries.

## What changes

A measures intervals in the original Buffer codec with thread-local timestamps.
Each row in intervals.csv measures from that marker to the next marker in
intervals.py. The final payload step transfers an already prepared loan.
The install step includes backend construction or materializing private bytes.
The instrumentation and cold caches can affect these times. Do not sum the
medians or compare an instrumented result directly to the performance gate.

B (cached-layout.patch applied to the base) resolves field offsets at endpoint
creation. Publication still constructs a temporary message and uses generated
CDR on metadata. The subscriber still decodes that CDR. This isolates how much
the introspection walk costs in practice.

C (the worktree source) uses the layout for a second purpose. For eligible C++
messages the publisher stores primitive fields and ordinary strings alongside
payload vectors. Receivers populate an initialized local message and use the
existing Buffer ownership rules. The plan contains offsets, never pointers into
a sample. No code dispatches on a ROS message name. Variable-length nested
sequences, C publishers and serialized publishers keep CDR. Serialized readers
reconstruct ordinary CDR. An unresolved codec at publisher creation keeps the
existing lazy lookup and error behavior.

C changes the internal frame representation for Buffer topics. Its /buffer_v2
route isolates these endpoints from /buffer_v1. Use the same build throughout
an island including the gateway. Mixing builds can leave ROS graph matches
without data flow. This is a prototype, not an approved wire format. Before
adoption, review route compatibility, constrain unsupported field representations
(including long double padding), encapsulate the choice of metadata representation
in the codec, and exercise multiple Buffer slots and further generated layouts.
The default remains a private CPU result. Sharing requires explicit consent
from the reader and retains the loan owner.

## Replay on the qualification host

Use the sibling rmw-agnocast-pilot5 worktree with its prepared build/pilot5/ws,
stage9 and paired-road/trace/bench fixtures. The local Lyrical container, Docker
access, active Pilot module, AC, display on and disabled swap are prerequisites.
Start in this worktree with build/image absent. The build uses one Clang 21 job,
Release -O3, a 4 GiB container and the existing colcon workspace. Only the RMW
shared library is overlaid onto copies of the frozen installation.

```bash
bash qualification/image/setup
bash qualification/image/build A
bash qualification/image/attribute
bash qualification/image/build B
bash qualification/image/test B
bash qualification/image/build C
bash qualification/image/test C
cd build/image
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/run.py paired
python3 ../../qualification/image/report.py paired/results.csv
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/trace.py trace
bash ../../qualification/image/check-metadata
```

The runner reverses each pair of rounds and rotates the starting arm between
pairs. Each size has six rounds, seven arms and 60 frames per launch. The
native reference is shared by both ownership comparisons in the same round.
All 60 frames count for ordering, frequency and address checks. Native shares
all payloads. The view shares frames 1 through 59 after the first allocation.
The private reader shares none. For timings discard frames 0 through 9.
Delivery starts immediately before publication and ends at callback entry.
Total starts before preparation. CPU seconds cover the launched child tree.
Summary rows report medians of per-launch statistics and medians of paired
ratios. Each p95 uses 50 samples with inclusive interpolation. Six rounds
are a screen for a candidate, not a tail bound. Use paired/STOP or trace/STOP
to stop after the current launch.

The extra diagnostic pass uses the arrival tracer, checks matching entry IDs
and records one median per launch. The interval from the publish ioctl entry
to receive ioctl entry includes notification and scheduling. Only split time
after receive when a unique wait-return marker exists. Native has no RMW wait.

## 2026-12-24 results

All 84 launches validated, with 5,040 frames checked and 4,200 measured.
Minimum observed available host memory was 12,411 MiB. See libraries.sha256,
rounds.csv and summary.csv. This is a single laptop and a single hop.

| Reader | 4 MiB 10 Hz delivery median / p95 (µs) | 64 KiB 50 Hz delivery median / p95 (µs) |
| --- | ---: | ---: |
| Native client | 41.8 / 57.9 | 37.7 / 43.7 |
| Pilot 5 private | 283.2 / 500.1 | 61.9 / 79.5 |
| B private | 288.3 / 462.1 | 57.5 / 78.0 |
| C private | 269.9 / 476.5 | 51.6 / 71.8 |
| Pilot 5 shared view | 80.9 / 110.0 | 57.3 / 69.2 |
| B shared view | 90.8 / 122.0 | 53.7 / 68.9 |
| C shared view | 65.8 / 100.7 | 41.4 / 62.6 |

B does not justify an independent change. C improves shared-view median
delivery in six of six rounds at each size. Relative to Pilot 5, the median
paired delivery ratios (median / p95) were 0.888 / 0.918 at 4 MiB and
0.727 / 0.901 at 64 KiB. C private at 4 MiB was 1.006 / 1.048. A recorded
183 µs at the private payload install step alone, versus 1.27 µs for a view.

Against native, C shared-view delivery was 1.635 / 1.729 and 1.074 / 1.477,
respectively. Including preparation gives 1.076 / 1.209 and 1.059 / 1.517.
The large-image total p95 was essentially unchanged against Pilot 5 on a
paired basis (1.000, 3 of 6 wins). Do not claim the 1.20 goal or promote
either implementation. Keep C as a direction for further work.

All 18 diagnostic launches passed (trace.csv). At 4 MiB the medians across
three per-launch medians before the publish ioctl were 17.36 µs for Pilot 5,
7.30 for C and 1.48 for native. Receive ioctl times were 9.66, 10.15 and
10.93 µs. After receive they were 34.46, 31.34 and 2.59 µs. C spent about
10.08 µs to wait return and 17.64 µs between wait return and callback.
These are separate medians. Split the last interval into take, view creation
and dispatch before changing scheduling. The 64 KiB traced delivery medians
did not reproduce the uninstrumented advantage for C (61.42 vs 57.99 µs
for Pilot 5), so treat those short trace comparisons with caution.

The first C prototype failed buffer_roundtrip because missing codec support
no longer produced the expected error. The timed version limits the projection
to publishers whose codec was resolved. After timing, a rebuilt IPC probe
alternated inline and allocated strings and varied nested timestamps and
scalar fields. All six Buffer contracts passed on each of Pilot 5, B and C
(roundtrip, C typesupport, IPC loans enabled and disabled, IPC, pressure).
No full suite or endurance claim.
