# Which road readers compete with the worker?

**Keep the worker default.** Additional context switches reproduced, but
the earlier CPU and latency penalties varied substantially across blocks.
The narrower wait-set rule disabled the intended optimization.

## Experiment

Use the [qualified candidate](../qualify-990eb5c/README.md) and stock
Agnocast 2.4.1 driver. The question is whether racing worker and executor
on a blocking wait explains the coarse-grid tail and CPU increase.

[probe.py](probe.py) modifies a scratch package. Count transport drain
attempts, samples before admission, and executor attempts abandoned on
contention or lost eligibility. Write one line after joining each worker.
An attempt may produce zero or several messages. The executor ID is the
last successful one. [Subscription data](subscriptions.csv) omit readers
with no drain attempts. An empty executor count can mean the reader never
qualified or the worker consistently drained first.

[profile.py](profile.py) takes Linux task snapshots just before the replay
and just after source exit. [Thread data](threads.csv) cover threads visible
at both boundaries. CPU and run-queue delay use schedstat and switch counts
use status. A worker topic requires a matching shutdown record. Aggregate
CPU comes from the original cgroup measurement, including short-lived tasks.
The snapshot totals need not match it.

The diagnostic order was all, off, edge, cluster, cluster, edge, off, all.
All four modes use the same instrumented binary. Off suppresses opportunistic
polling for every reader. Edge and cluster restrict it to /output and /input
respectively for isolation. Neither name is part of the proposed policy.
[Runs](runs.csv) report CPU seconds and per-launch latency in ms over all
285 frames. View and tracker times start at edge send, excluding input
preparation. Cloud to cluster spans the Python adapter, projection,
publication, clustering and delivery back to the adapter. This interval
cannot isolate the cost of the middleware.

## Where the work occurred

Only the handoff, cluster, tracker and stop filter recorded executor
attempts with the unrestricted diagnostic. The road crop and synchronizer
workers handled their inputs in both runs. This graph behaves differently
from the two separate crop filters in the branched microbenchmark.

| Executor samples | All 1 | All 2 | Per-run input |
|---|---:|---:|---:|
| Handoff | 162 | 142 | 285 |
| Cluster | 38 | 174 | 285 |
| Tracker | 104 | 184 | 285 |
| Stop filter | 612 | 456 | 825 |

[Cluster thread measurements](cluster.csv) show 592 and 427 voluntary
switches on the main thread with all readers eligible, versus 328 and 326
with workers alone. The worker itself used 6–11 ms CPU per replay across
the eight probes. The main thread used 2.55 and 2.58 s with all eligible,
2.57 and 2.54 s with workers alone, and 2.21 and 2.23 s when only the cluster
reader competed. The cluster-only main thread still switched voluntarily
507 and 542 times. Total graph CPU for all versus off changed by +0.132 and
+0.078 s. Main-thread runnable delay stayed below 5 ms over each replay.
The extra switches are real. Their direct cost cannot be inferred from
the earlier gap between runs. CPU frequency, cache locality and placement
remain uncontrolled, and the counters can perturb which thread wins.

## Wait-set selection

[solo.py](solo.py) restricts the candidate to a blocking single-reader
wait with zero service and client slots. It leaves the worker active.
The road probe (solo1) recorded zero executor attempts. The [crop trace](winners.csv)
also recorded zero same-thread receives at both rates across both filters,
sink and tap. This rule removed the mechanism even on the target workload.
Treat the limited runs as a negative control.
The [eight crop launches](crop.csv) verified 60 frames each. Sink median
changes for limited versus base were +39 and −82 µs at 10 Hz and +11
and +34 µs at 50 Hz. The inactive path produced no consistent gain.

## Original binaries

[Hashes](libraries.sha256) match base and full to the previous base and
candidate. These binaries have no diagnostic counters. The driver took
thread snapshots outside the CPU timing window. The order was base, full,
limited, limited, full, base. BENCH_MODE=off in this block is inert because
only the instrumented libraries read that variable.

[Within-pair changes](paired.csv) are full minus base. Positive means
slower or more costly. Total includes input preparation. Keep both
previous quiet comparisons and both new pairs. The excluded original
round during external work remains excluded.

| Pair | View p95 ms | Send to tracker p95 ms | Total p95 ms | CPU seconds |
|---|---:|---:|---:|---:|
| Previous 2 | +1.23 | +8.48 | +5.40 | +0.413 |
| Previous 3 | +0.67 | +5.82 | +6.38 | +1.200 |
| New 1 | +0.28 | +0.17 | −0.56 | −0.185 |
| New 2 | +0.01 | +0.29 | +0.97 | −0.012 |

The clustering main thread switched voluntarily 568 and 542 times in full
versus 326 and 320 in base. CPU time stayed within 58 ms of the respective
base in both trials. [Stage intervals](road_stages.csv) show that in the
second pair, preparation p95 was 9.31 ms in full and 1.84 ms in base.
The cloud-to-cluster interval was 20.82 and 20.83 ms at p95. Quantiles
cannot be added to attribute the end-to-end difference.

The large penalty varied across blocks. Additional switches were consistent.
View and send-to-tracker p95 moved in the unfavorable direction in all four
comparisons, with differences as small as 11 µs on view. Four pairs on a
shared laptop do not establish a fixed overhead or isolate its cause.
Keep production unchanged. A useful next control would hold placement and
clock conditions stable and compare per-frame cluster computation time
against the delay from publication to callback entry.

## Correctness

All 15 road launches completed 285 cloud, cluster and tracker outputs,
825 gyro and stop outputs and MCAP verification. [Frame comparisons](counts.csv)
use off1 as the reference. The checker permits equal-stamp sensor permutations
and verifies CRCs against allowed payloads. Cloud widths and cluster counts
matched throughout. The instrumented off2 run reported 6,207 tracked objects
versus 6,211. Zero-based frames 160, 161, 163 and 168 each had one fewer
object despite matching cloud CRCs and cluster counts on those frames.
The cause is unresolved. This happened with executor competition disabled.
All six comparisons with uninstrumented libraries matched tracker counts.

## Replay

Start from the prepared Lyrical colcon checkout with the qualification
overlay and its road.csv. Copy these Python and shell scripts into a fresh
build/early/generic/road-wake-990eb5c. Run from the checkout root.

```bash
bash build/early/generic/road-wake-990eb5c/replay.sh
```

The wrapper combines the individually executed stages. It received a syntax
check. Use sequential Clang 21 Release builds and the same Docker limits
as qualification. The fixture runs one launch at a time. Budget about
9 GiB of scratch space for recordings. The private reader counters, mode
variable and wait predicate are confined to the copied package. No driver
changes or changes to the production branches are required.
