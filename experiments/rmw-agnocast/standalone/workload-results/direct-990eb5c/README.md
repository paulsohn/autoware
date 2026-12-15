# Direct waits and publisher lifetime on 990eb5c

Keep worker acquisition as the default. Direct waits improve the median
on the tested stable graphs but change what a paused subscription can
receive. No production code or automatic route selection changed.

## Matched timing

Reused the [four-stack fixtures](../four-stack-990eb5c/README.md) on
the same laptop in isolated Lyrical Docker processes. Change only the
reader selection between the two RMW arms. The ordinary worker acquires
and queues samples independently of the application. In direct mode the
waiting thread polls the IPC descriptors and acquires data when it runs.
Both modes block. Neither uses a busy loop.

Median / p95 in microseconds, with each launch weighted equally.
Verify all 60 samples and time frames 10 through 59. The 64-pose Path
uses four launches per rate and mode. Each crop graph uses two, in
reverse order on the second pass. Native uses bundled CIE, the RMW uses
standalone CIE for Path and the crop filters. Keep the straight and
branched subscriber executables unchanged across RMW modes.

| Workload and Hz | Native | Worker | Direct |
| --- | --- | --- | --- |
| branched 10 | 600.4/1061.2 | 766.5/1163.5 | 686.8/921.6 |
| branched 50 | 527.1/838.1 | 660.2/842.2 | 563.9/892.1 |
| branched-tap 10 | 366.5/654.2 | 482.4/676.4 | 421.2/586.0 |
| branched-tap 50 | 302.4/505.9 | 400.5/491.9 | 342.1/527.2 |
| path 10 | 40.2/58.2 | 75.0/97.4 | 61.6/94.0 |
| path 50 | 28.9/42.0 | 54.1/77.6 | 41.3/59.9 |
| straight 10 | 354.0/552.1 | 494.9/629.1 | 426.0/677.2 |
| straight 50 | 283.9/579.1 | 364.4/471.2 | 322.1/495.2 |

The direct Path median saves about 13 µs at either rate, leaving 21 µs
at 10 Hz and 12 µs at 50 Hz relative to native. The 10 Hz straight crop
is near the engineering target at p50 and slightly above it at p95.
Direct waits reduce both branched medians. The 50 Hz branched p95 is
higher than with workers. See [launch measurements](runs.csv), including
CPU and maximum child RSS. The tap shares its graph's resource numbers.

The earlier comprehensive table used ordinary RMW Path waits and CPU
buffers for crop. Here both RMW crop modes require the agnocast backend
at each reader and successful rclcpp loan publication on every edge.
The earlier two-edge control did not measure the combined direct path.
Read the [network controls](../four-stack-990eb5c/README.md) separately.
The new matrix focuses on acquisition, without fresh network controls.

## Delivery checks

Run [burst.py](burst.py) with SELECT_DIRECT unset and set to direct.
In the same process, keep the publisher alive and send 16 Int32 values
5 ms apart. The depth-32 reader waits only after the burst. All four
trials gave the following counts.

| Publisher depth | Worker | Direct |
| --- | ---: | ---: |
| 1 | 16 | 1 |
| 4 | 16 | 4 |
| 32 | 16 | 16 |

Run [retire.py](retire.py) reader with AGNOCAST_RMW_POLL_TOPIC unset
and then set to /retire. It starts a separate writer and coordinates
publisher replacement using pipes. Both endpoints have depth 32. Each
take checks the exact generation and probes for duplicate readiness.

| Take condition | Worker | Direct |
| --- | ---: | ---: |
| Take before publisher destruction | 20/20 | 20/20 |
| Wait for readiness, destroy publisher, then take | 20/20 | 20/20 |
| Give worker 50 ms, destroy publisher, then wait | 20/20 | 0/20 |
| Destroy on command immediately after publish, then wait | 20/20 | 0/20 |
| Give worker 50 ms, destroy publisher and exit process before wait | 5/5 | 0/5 |
| Wait for readiness, destroy publisher and exit process before take | 5/5 | 5/5 |

Even the immediate case includes two pipe operations. The results do
not guarantee delivery on arbitrary shutdown with the worker. The exit
case is orderly and includes publisher destruction. No crash was injected.

The native eventfd signals availability. IpcSubscription::receive
acquires the reference through AGNOCAST_RECEIVE_MSG_CMD. In the 2.4.1
driver, release_msgs_to_meet_depth and agnocast_ioctl_remove_publisher
can reclaim unreferenced entries. A reader cannot recover them on a
later wake. This is a delivery limitation, with no observed stale
payload or invalid access. Even a matched writer depth cannot protect
against publisher retirement.

Set AGNOCAST_RMW_POLL_TOPIC=/shared_reader for the existing poll_check
binary to select the actual overlapping reader. Twenty runs passed
with two interested wait sets and one unrelated guard waiter. Five
events runs passed the handoff to EventsCBGExecutor and back. See
[observations](checks.txt).

Automatic selection from QoS, reader count or executor type cannot
establish future publisher lifetime. Keep direct selection experimental
for graphs with explicit drain coordination and sufficient writer
history. A transparent general solution needs an independent receiver
or a transport guarantee that protects pending data before take. A
new full deployment regression is deferred until a candidate preserves
those semantics.

## Reproduction

From the provisioned autoware-buffer-clean fixture checkout use the
previous Docker settings and the local build/early/generic/direct-990eb5c
directory. Source full-990eb5c/host.sh under build/early/generic.
Run paths.sh, crops.sh, check.sh, revisions.sh and confirm.sh serially, using fresh
output paths. Only check.sh runs inside the stripped runtime. The other
scripts invoke it. For the safety probes set arm=b, source
build/early/generic/select-wait/env.sh and export LD_PRELOAD to the
packaged hook inside the container. The scripts verify PATH_BENCH_EXPECT_RMW.

For Path use /path_latency as AGNOCAST_RMW_POLL_TOPIC. In each crop
process set it to the actual subscribed topic, /input for filter one,
/stage1 for filter two and the tap, and /output for the final sink.
Leave it unset for the worker and the source. The two RMW crops use
the same test-only binaries from full-990eb5c/pressure with
[explicit loans](../four-stack-990eb5c/ownership.patch). Check 60
successful loans per publisher and all tap and sink sequence numbers.
The local timing harness references previously built overlays.

## Did a revision restore the gap?

Compare the earlier Stage E overlay (experiment 3af78acec, standalone
9bc83d1) against 990eb5c on the same 64-pose fixture. Both select
/path_latency directly with standalone CIE. Verify the expected plugin
mapping on every launch. Alternate old-first and current-first in a
balanced order. Keep each overlay's transport. These are separate runs
from the native comparison above.

| Rate | Pairs | Stage E p50/p95 µs | Current p50/p95 µs | Median paired change µs |
| --- | ---: | ---: | ---: | ---: |
| 10 Hz | 4 | 63.96/110.92 | 55.85/102.64 | −10.90/−7.75 |
| 50 Hz | 12 | 29.84/51.50 | 36.07/61.21 | +4.54/+2.38 |

At 50 Hz the first four pairs showed a +7.95 µs median paired p50
difference. The eight follow-up pairs showed +4.00 µs. The current
median was higher in eight of twelve pairs. The paired change is the
median of within-pair differences. It need not match subtraction of
the two aggregate columns. See [individual trials](paired.csv).
This small signal warrants tracking but the opposite 10 Hz result and
large launch variation do not identify a culprit. The successful direct
admission branch bypasses the ordinary worker notification changed by
990eb5c. No single commit was isolated.

Across all 80 timing launches (24 Path, 24 crop, 32 revision checks)
the lowest reported host MemAvailable was 10,124 MiB. No build was
required. Only fixtures and runtime selections changed. The measurements
do not establish a safe automatic optimization. Investigate reducing
the ordinary worker-to-waiter handoff before adding a new delivery mode.
