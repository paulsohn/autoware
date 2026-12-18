# Universe composition comparison, 18 December 2026

**Use process isolation when the application needs it.** The pilot preserved
near-native tracking latency across processes. For a small crop graph that
fits in one process, ROS IPC on Zenoh or Cyclone was often faster. A blanket
1.2× guarantee would miss the 10 Hz crop results.

[Full tables with separate and composed columns](RESULTS.md) ·
[Method and replay](METHOD.md) · [Run statistics](trials.csv) ·
[Summary](summary.csv) · [Checks](checks.csv) · [Failures](failures.csv)

This extends the [overnight suite](../qualification-dec/README.md) with ten
Universe workloads, eleven stack/layout combinations and two additional
pilot shared-view controls. Two rounds yielded 249 passes in 260 launches.
All 182 short runs and 26 sustained runs passed. The sustained runs verified
15,600 recorded frames. The last timed run ended at 10:18 JST. Host samples
showed at least 14,729 MiB available and no evidence of suspend.

Stack | Separate | Composed, IPC off | Composed, IPC on
---|---:|---:|---:
Native Agnocast | 19/20 | 20/20 | —
rmw_agnocast | 20/20 | 20/20 | 20/20
rmw_agnocast with views | 20/20 | 20/20 | —
Cyclone DDS | 16/20 | 16/20 | 18/20
Zenoh | 20/20 | 20/20 | 20/20

## What changed with the graph

- At 10 Hz the straight crop median was 525 µs for separate pilot processes
  and 485 µs with views, against 336 µs native. Composing the pilot with
  IPC reduced it to 402 µs. Zenoh IPC reached 336 µs. At 50 Hz the pilot
  with views reached 381 µs against 321 µs native.
- Zenoh IPC also led the short nominal three-LiDAR case at 2.116 ms for
  complete groups. The pilot took 2.716 ms with IPC and 3.022 ms separate.
- With sustained tracking and logging, separate pilot processes measured
  4.329 / 5.212 ms median / p95 against 4.214 / 5.066 ms native. Zenoh
  IPC reached 5.179 / 5.767 ms and Cyclone IPC 5.951 / 6.643 ms. Only
  the crops and synchronizer shared a host. The pilot used 7.86 CPU seconds
  separate and 6.90 with IPC, compared with 9.66 native separate.
- On fine-grid road replay the separate pilot median matched native within
  0.3 ms, with p95 80.11 versus 77.56 ms. Coarse-grid Zenoh separate
  beat the ordinary separate pilot at both percentiles. Pilot views reversed
  that ordering at 25.37 / 32.93 versus 26.21 / 33.33 ms. Two runs per
  cell give little confidence in small differences.

## Road failures

Five Cyclone fine-grid runs lacked the first handoff output. One also missed
the seventeenth. Four coarse-grid Cyclone runs failed the point payload
check. One Cyclone and one native coarse-grid run failed live or MCAP
coverage downstream despite receiving all 285 handoffs. These observations
do not establish the cause or prove middleware corruption. Both Cyclone IPC
road cells and native separate coarse have only one valid timing each.
No failed road attempt was replaced.
