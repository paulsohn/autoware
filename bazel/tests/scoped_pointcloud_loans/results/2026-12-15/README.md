# Receiver handoff in the three-process crop benchmark

Use the Phase 9.23 native control at `abf8bea29` and standalone RMW
`990eb5c` in the Autoware workspace at `bac9d8192`. The fixture sends
32,768 synthetic points at 10 Hz through a separate producer, crop and sink.
The sink verifies every retained point and the sequence. Elapsed time starts
after the producer fills the cloud and ends on entry to the sink callback.

## Reproduce the comparison

1. Rebuild and freeze the [native control](../2026-12-14/matched-native/README.md#reproduce-the-two-workloads),
   including its heap hook and runfiles. For the standalone arm, apply only
   the pointcloud preprocessor changes from [both-edges.diff](../2026-12-14/matched-native/both-edges.diff)
   to a disposable copy of that module. The pinned RMW already selects the
   codec. Build `//bazel/tests/scoped_pointcloud_loans:standalone_crop_case`
   with the runtime, expensive and linux-x86_64 configs and
   `--override_module=autoware_pointcloud_preprocessor=<copy>`. For a copy
   under /tmp, mount its directory with `--sandbox_add_mount_pair=<dir>`.
2. Run each fixture's run_case.py with the arguments from its BUILD file on
   the native driver, domain 91. Use the native arm's agnocast mode. Standalone
   uses `BENCH_CROP_VIEW=1` and `ROS_DISABLE_LOANED_MESSAGES=0`. The producer
   publishes a portable loan and the crop publishes its output normally.
   Leave `AGNOCAST_RMW_POLL_TOPIC` unset for ordinary workers. In direct mode
   set it to /input only in the filter process and /output only in the sink.
   This selects the existing RMW descriptor polling path.
3. Start fresh processes for each group. Alternate A/B and B/A across six
   pairs per comparison, starting with the first arm in each table row.
   Collect 60 frames per group. Discard frames 0–9 for timing, pool the
   remaining 300 per arm, and compute the median and nearest-rank p95.
   For consistency also calculate both ratios within each pair. The host was
   on AC power with the powersave governor. The timed runs started after the
   competing build finished.

[Uninstrumented per-frame results](crop-latency.csv). Times are in µs.

| Paired comparison (A, B) | A median / p95 | B median / p95 | B/A median / p95 |
| --- | ---: | ---: | ---: |
| Native, ordinary workers | 409.8 / 728.9 | 502.5 / 639.8 | 1.226 / 0.878 |
| Ordinary workers, direct polling | 491.8 / 649.6 | 461.3 / 626.7 | 0.938 / 0.965 |
| Native, direct polling | 383.7 / 689.2 | 445.9 / 574.2 | 1.162 / 0.833 |

Ordinary workers met both 1.20× limits in two of six pairs. Direct polling
beat the ordinary-worker median in five of six pairs and saved 30.6 µs at
pooled median. In its separate native comparison it met both limits in
every pair (median ratios 1.070–1.180). The native median shifted between
series, so compare only within the same six pairs. All 2,160 uninstrumented
frames and 360 diagnostic frames verified with zero drops.

## Where the time went

For the diagnostic series, add [receiver-timing.diff](receiver-timing.diff)
to a disposable standalone RMW module and [timing.diff](../2026-12-14/matched-native/timing.diff)
to the shared-view crop. Build the same target with both module overrides.
Run six groups with ordinary workers, setting CROP_TRACE_PREFIX and
CROP_TIMING_CSV to unique output paths for each group. Join by publication
sequence 1–60 and verified frame 0–59. The crop records the original header
stamp, callback entry and output publish call. Recover sink entry by adding
the end-to-end latency to the original stamp. The RMW records the source and
admission timestamps from the queued sample, the first wait returning it
ready, and entry and completion of the successful take. Check that all
timestamps are ordered and that each frame's intervals sum to its measured
latency including the crop callback. Buffered probe output is flushed on
the last frame. Use the uninstrumented comparisons for the gate.

[Per-frame intervals](receiver-segments.csv). Median times in µs across
300 steady-state frames per edge:

| Interval | Producer → crop | Crop → sink |
| --- | ---: | ---: |
| Publish call¹ to wire timestamp | 12.7 | 22.3 |
| Wire timestamp to reader admission | 34.9 | 36.5 |
| Reader admission to wait reporting ready | 14.4 | 18.2 |
| Wait reporting ready to take entry | 9.0 | 7.3 |
| Inside take | 8.1 | 6.7 |
| Take completion to callback entry | 1.9 | 1.6 |

¹ The first edge starts at the producer's header stamp immediately before
publish. The second starts immediately before the crop publishes its output.
The wire timestamp precedes the native transport publish call. Its interval
to admission includes transport publication, worker scheduling and sample
acquisition. The wait probe observes readiness while the context mutex is
held, near the end of rmw_wait. It cannot distinguish scheduler delay from
lock contention.

From admission through callback entry, the per-frame median was 37.1 µs on
input and 38.0 µs on output. Both edges spend more time waiting for the
executor to report a queued sample than inside take. This supports
investigating how the RMW selects descriptor-based waits for eligible
subscriptions. The direct-polling comparison changes both edges together.
It does not isolate a particular lock or qualify direct polling for all
subscription types, executors or topologies.
