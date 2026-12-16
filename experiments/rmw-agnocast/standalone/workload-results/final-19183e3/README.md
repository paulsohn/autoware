# Frozen laptop qualification · 2026-12-16

**Keep 19183e39f as the pilot reference.** In the recorded road graph it
preserved most of native Agnocast's latency advantage over the network
implementations. A blanket 1.2× native claim fails for small messages,
straight crop median, and Image delivery. Results apply to these fixtures
on this host. They do not certify timing or safety for deployment.

## Road graph

The [planned 20 launches](road.csv) use two reverse-order rounds on
coarse (0.5 m) and fine (0.25 m) clustering grids, with a CPU control
for rmw_agnocast. Each launch sent 285 three-LiDAR groups, ran clustering,
tracking, concurrent odometry and stop filtering, and recorded MCAP.
All eight RMW launches passed. Native fine round 2 tracked every frame
but its bag missed groups 130 and 275. Cyclone DDS fine round 2 missed
group zero at the edge. Neither failed launch contributes timings to
the table. The fine native and Cyclone DDS cells have only one valid
original launch each.

A separate [third fine round](all-road.csv) passed on all four stacks.
The RMW readable edge was 2.45 / 4.22 ms and native was 2.19 / 3.55 ms.
All 22 valid replays had the [same cloud widths and object counts](counts.csv)
at aligned timestamps within each grid. This is a count check alongside
the live payload and bag checks. It does not prove identical tracking geometry.

Times below are median / p95. The first readable measurement includes
upstream processing. Copy includes a separate private copy. Tracker starts
at send. CPU is seconds per graph and peak is cgroup memory in MiB.
The RMW CPU rows disable explicit views. The [input audit](road-audit.csv)
verified 855 views or 855 CPU copies at the synchronizer per launch.
One RMW coarse run reached the 1,900 MiB memory cap. It passed but had
no measured headroom. Do not assume a general memory advantage.

| Grid | Stack | Valid | View ms | Copy ms | Tracker ms | CPU s | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| coarse | RMW | 2/2 | 2.93/4.92 | 3.04/5.72 | 26.01/32.43 | 10.14 | 1452 |
| coarse | Native | 2/2 | 2.62/4.46 | 2.73/4.58 | 27.85/33.24 | 11.81 | 1114 |
| coarse | Cyclone DDS | 2/2 | 11.83/15.77 | 11.96/15.95 | 33.22/41.79 | 14.59 | 1068 |
| coarse | Zenoh | 2/2 | 8.06/10.51 | 8.12/10.57 | 28.52/36.40 | 13.28 | 1073 |
| coarse | RMW CPU | 2/2 | 4.18/9.15 | 4.33/9.38 | 27.66/36.46 | 10.73 | 1023 |
| fine | RMW | 2/2 | 2.51/4.37 | 2.63/4.86 | 54.15/76.11 | 17.78 | 1040 |
| fine | Native | 1/2 | 2.20/3.85 | 2.29/4.05 | 56.58/79.76 | 19.57 | 1045 |
| fine | Cyclone DDS | 1/2 | 11.20/14.96 | 11.29/15.08 | 64.90/88.68 | 23.1 | 1012 |
| fine | Zenoh | 2/2 | 7.04/9.05 | 7.09/9.12 | 57.76/81.03 | 20.99 | 1281 |
| fine | RMW CPU | 2/2 | 3.57/7.59 | 3.76/7.70 | 55.59/79.45 | 18.26 | 1034 |

On the coarse grid the RMW retained 94.5% of native median savings
over Zenoh and 96.7% over Cyclone DDS at the readable edge. Its
private-copy p95 reached 1.25× native. Coarse CPU-only median latency
rose from 2.93 to 4.18 ms. The impact at tracker output was smaller.
[Road comparisons](road-comparison.csv) give absolute and relative
differences. Retained percentages are sensitive to small denominators.

## Path and crop

Times are in µs. These are the original four-stack fixtures, with
64 poses for Path and 32,768 points per input cloud. The ordinary RMW
crop configuration uses typed CPU input. The [ownership controls](detail.md)
separately repeat both crop topologies using CPU, shared views, or
shared views plus publisher loans. At 10 Hz the branched sink went
from 883 to 676 µs median in those controls. The straight 10 Hz sink
still took 490 µs with loans versus the native reference of 381 µs.
Each [launch](small.csv) verified all 60 frames. Tap and sink share
a launch. [Paired metrics](small-comparison.csv) use the same unit as
the statistic in each row.

| Case | Hz | RMW | Native | Cyclone DDS | Zenoh | RMW/native |
| --- | --- | --- | --- | --- | --- | --- |
| path | 10 | 58.1/75.9 | 41.2/48.4 | 169.2/236.5 | 209.7/286.5 | 1.41/1.57 |
| path | 50 | 32.6/52.4 | 33.2/42.9 | 95.0/121.8 | 143.9/165.6 | 0.98/1.22 |
| straight | 10 | 544.2/669.5 | 380.6/577.0 | 1214.4/1450.2 | 1024.2/1215.2 | 1.43/1.16 |
| straight | 50 | 427.1/577.3 | 309.4/503.6 | 1045.8/1339.3 | 900.4/1105.9 | 1.38/1.15 |
| branched-tap | 10 | 512.3/630.6 | 357.8/569.6 | 1415.6/1611.6 | 1234.7/1513.3 | 1.43/1.11 |
| branched-tap | 50 | 404.4/543.7 | 349.4/575.9 | 1150.2/1340.9 | 974.8/1105.7 | 1.16/0.94 |
| branched | 10 | 769.9/911.4 | 612.7/953.6 | 1875.8/2085.9 | 1612.9/1911.4 | 1.26/0.96 |
| branched | 50 | 650.6/800.6 | 600.7/1007.8 | 1549.4/1803.6 | 1253.0/1406.5 | 1.08/0.79 |

## Three-LiDAR synchronization

Full groups only, in ms. All four stacks delivered 24/24 nominal,
24/24 double-rate, 30/30 jitter and 32/32 saturation pairs in each
round. Both saturation branches produced all 32 outputs. With a
deliberately slow sink, RMW, Zenoh and Cyclone DDS each paired 123/130
and native paired 57/130 in both rounds. Avoid ranking latency for
these different survivor sets. See [all 40 launches](sync.csv).

| Case | RMW | Native | Cyclone DDS | Zenoh |
| --- | --- | --- | --- | --- |
| nominal | 2.61/9.96 | 2.88/11.03 | 3.03/13.63 | 2.68/11.07 |
| double | 2.82/10.12 | 2.80/11.11 | 3.03/12.98 | 2.55/11.16 |
| jitter | 17.45/18.18 | 17.06/18.86 | 18.07/22.55 | 17.76/21.78 |
| saturation | 2.19/7.58 | 2.11/8.03 | 2.95/8.83 | 2.64/8.57 |

## Payload sweep and multi-hop delivery

[The sweep](detail.md) used CIE throughout. It includes four native
and four RMW launches for each scalar configuration, Twist, Imu and
64-pose Path. The other cells have two launches. All 160 final launches
verified 60 ordered payloads. See [initial failures](failures.txt) and
[corrections](method.md). Per-launch distributions and CPU are in
[payload.csv](payload.csv). Size means bytes for Image and scalar,
pose count for Path, and zero as a placeholder for Imu.

At 10 Hz Int64 delivery added 12.6 µs median and 25.9 µs p95 against
native. Three hops added 43.0 and 65.1 µs. At 50 Hz the additional
three-hop cost was 28.9 and 43.7 µs. Use actual chain budgets. At
10 Hz the three-hop RMW kept 75.8% of native's median saving over
Cyclone DDS and 88.1% over Zenoh. These results do not establish a
constant per-hop tax. The 50 Hz 64-pose Path median ratio varied
from 0.98 in the earlier fixture to 1.22 in the new one.

A 4 MiB Image view took 92.8 µs median versus 40.8 µs native.
The 16 MiB case exceeded the 8 MiB publisher reservation budget and
copied on every publication. With views the delivery medians were
1.07 ms RMW and 0.042 ms native, versus 13.8 ms Cyclone DDS and
18.9 ms Zenoh. Including preparation changed the RMW and native
medians to 2.12 and 1.34 ms. These are distinct workload boundaries.
This is the clearest remaining large-payload optimization opportunity.
See [ordinary delivery](payload-comparison.csv) and [view comparisons](image-view-comparison.csv).

## Validation and limits

[Checks](tests.txt) include all 25 RMW contracts, 20 additional
poll_default and five lease passes, IPC, descriptor exhaustion, 100
overlapping waits, registration, churn, blocked notification and
retirement. The [portable Image check](images.csv) verified 960 frames
per build, including all expected transfer and fallback decisions.
There were 72 short graph launches (16 Path, 32 original crop and
24 ownership controls), 40 synchronization launches and 24 recorded
road launches. The [health summary](health.txt) shows host CPU idle
samples and available memory. These runs were sequential on one laptop.
No new gateway, physical network, GPU, Bazel product, sanitizer or
long-duration qualification is included. See [method and replay](method.md).
