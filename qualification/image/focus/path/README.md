# Path delivery on Pilot 5, 2026-12-25

Investigate the 10 Hz gap after removing per-pose string allocations.
Use b75c3b6 with the active 2.4.1+rmw.2 module 87B998E64119975CFE16348
and the follow fixture from [the label control](../reuse/README.md).
The baseline comes from focus/p5. The Image edits in the working tree do
not enter these builds. Native uses the refactored client with its bundled
executor. The ROS runs use standalone CIE. Both use the same driver and hook.

## Method

Use fresh output directories. Work in build/image/focus. Run no other
qualification or build concurrently. Use the fixture's single-worker
Release build, AC power, active display, no swap and host monitor. The
check scripts verify ordered frames, rate, mapped library hashes and
payload storage. The subscriber verifies content after callback entry and
checks the previous message again. Compare 50 frames after 24 warmup
frames. Each delivery starts just before publish. Total starts before
borrowing and filling the message. Report medians of per-launch statistics
in microseconds, with ratios paired by trial before aggregation. CPU is
child CPU for the whole launch. The p95 of 50 frames has few tail samples.

Diagnostic runs use a temporary copy of p5 named trace. Apply trace.py
from this directory of scripts, then run bash builder trace from focus.
Use a pathstudy subdirectory with links to ../bench, ../road, ../p5,
../native, ../trace and ../follow/probes. Link direct to ../p5 and
tracedirect to ../trace. Copy stage9.py, monitor.py, watch.py and rootfs
from follow. Copy container and launch here into pathstudy. For diag.py
and then direct.py copy the selected runner to run.py, run bash launch,
then python3 -Bu run.py diag25 or direct25 respectively. Run breakdown.py
diag25 and routes.py from pathstudy. The interval scripts require each
measured marker exactly once in order within its publication window.
The ready marker precedes notification and take precedes queue transfer.
IPC starts just before the transport publish call. These intervals include
host scheduling and marker overhead. Individual medians do not add.

## Delivery attribution

All ten traced launches passed. For 512 poses, copy through entry to send
took 7.84 and 11.06 us with empty labels, 19.40 and 20.64 us at 80
characters. Assignment alone took about 3 vs 16 us. Transport publish
entry to callback still took 56–61 us across these four launches.

In routes.csv the 512-pose empty-label worker group took 27.79 us
from admission to take versus 12.34 us in the same-thread group. With
80-character labels the corresponding values were 25.38 and 15.50 us.
Selection depends on which receiver wins and these differences are
observational. Direct polling of /payload_0 confirmed same-thread
admission on all 100 measured frames. In the 18 uninstrumented launches
it yielded median ratios to ordinary Pilot 5 of 0.974 and 0.948,
winning two of three pairs per label. It still missed 1.20 relative to
native. Keep independent reader acquisition for ordinary workloads.

## Reuse control

Run bash "$q/prepare" from focus with q=../../../qualification/image/focus/path.
This builds the isolated recycle overlay with a header-only transport
extension and a writer slot. The transport shared library remained identical.
Only previously published samples returned by the driver's release callback
can enter the slot. Each reuse creates a new control block. Fresh application
loans, serialized input and cancellation retain their existing allocation
paths. The raw pointer interface is experimental and requires exclusive
ownership of a released message from the same writer.

Run bash "$q/vary" then bash "$q/check-vary" vary25 for a correctness
control. Run replay.py as run.py in pathstudy with a link recycle to
../recycle, then bash "../$q/time" recycle25. From focus run bash
"$q/guard-run" for the guarded variant. Each candidate must pass the
guest IPC test and 43 RMW contracts first. Varying-size tests use 50 Hz,
hold the first three messages through the end and also verify the previous
sample on every callback. The byte estimate counts vector capacity plus
external label storage on this libstdc++ build, excluding allocator
overhead. It measures one message's retained capacity, not process RSS.

## Retained capacity and performance

Both candidates passed IPC and all 43 contracts. The first same-writer
slot retained space for 4096 poses in subsequent one-pose frames, even after
38 such deliveries. The final pose vector plus external string storage
was 393297 bytes per observed message versus 96 bytes for Pilot 5. The
guard compares every sequence and narrow or wide string length before
reuse and destroys the released object on mismatch. Its reported capacity
matched the baseline for all 74 frames. This does not cap the idle spare
or establish safety for every generated type or concurrent writer.

Delivery ratios relative to the matched Pilot 5 runs, median / p95

| Slot policy | Empty labels | 80 characters |
|---|---:|---:|
| Reuse unconditionally | 1.030 / 1.097 | 0.812 / 0.940 |
| Require matching lengths | 1.092 / 1.120 | 0.884 / 0.820 |

Reject both as defaults. Reuse improved long-label medians six times out
of six, but held excessive capacity after shrink. Guarded reuse lost five
of six pairs at both statistics with empty labels. These are separate
campaigns with their own controls. The comparison does not prove the
length check alone caused the slowdown.

## Scoped fill diagnostic

From focus run bash "$q/start-scope" after guard25, then bash "$q/joint",
bash "$q/receive", bash "$q/repeat" and bash "$q/dispatch" sequentially.
Use python3 "$q/receive.py", python3 "$q/split.py" and python3 "$q/audit.py"
from focus for the receive intervals and launch checks. The diagnostic
library selects the dedicated test publisher by its exported marker and
topic. The fixture fills a fresh shared message under a scoped allocator
on a single thread using only new strings and a new vector. Never use this
switch for general dynamic loans. A caller can move in private storage,
retain aliases or allocate on another thread. The dynamic loan API does
not establish provenance for those allocations.

Three untimed launches checked the outer object, pose vector and each
label in the publisher pool for 222 frames. The timing campaign checks
content, held frames and shared addresses, omitting the pool walk.
For the 80-character case, direct fill reduced paired delivery median
and p95 to 0.747 and 0.838 of Pilot 5, winning all six pairs. Total
including preparation was 0.862 and 0.898. Against native, delivery was
1.464 and 1.700, total 1.209 and 1.475. With empty labels delivery was
1.400 and 1.497 of native. The diagnostic removes the staging copy and
also changes allocation placement and initialisation costs. It measures
the combined effect under this producer contract.

The first build-to-run transition encountered a held qualification lock.
The runner now waits for the build monitor to release it. Report export
in a manual retry missed its destination variable. The saved complete
36-launch run was reprocessed via report.py with the intended path.

## Does direct polling close the rest?

The first three rotations passed both delivery targets for the short label
at 10 Hz and long label at 50 Hz. Repeat in the other three orders and
combine all six pairs for each condition. Use combined25.csv for the
decision. The native denominator is local to each trial. Delivery values
are medians of launch statistics for scoped fill plus direct polling.

| Label length | Hz | Delivery µs median / p95 | Delivery vs native | Total vs native |
|---|---:|---:|---:|---:|
| 9 | 10 | 50.90 / 69.20 | 1.247 / 1.258 | 1.357 / 1.377 |
| 9 | 50 | 47.72 / 52.56 | 1.294 / 1.359 | 1.419 / 1.541 |
| 80 | 10 | 52.70 / 78.63 | 1.409 / 1.534 | 1.430 / 1.603 |
| 80 | 50 | 39.30 / 51.45 | 1.117 / 1.159 | 1.010 / 1.116 |

Only one condition stayed within 1.20 on both delivery statistics.
Changing allocation placement and suppressing the worker together impose
a different application contract. These results are diagnostic and are
unsuitable as ordinary Pilot 5 numbers.

## Receive boundaries

All three clients loaded the same instrumented copy of the transport.
For 512 poses and 80-character labels the median receive_and_map duration
was 6.99–8.07 us across clients at 10 Hz and 6.58–6.81 us at 50 Hz.
At 10 Hz the interval after the function granted the sample through callback
entry took 0.55 us for native, 19.00 us for scoped fill and 8.66 us for
scoped fill plus direct polling. At 50 Hz these were 0.48, 11.82 and
9.38 us. See receive.csv for medians of three per-launch medians.
The preceding publication-to-receive interval includes transport notification,
CPU wakeup and scheduling. It is not a measurement of the ioctl alone.

In a second diagnostic build, match each successful receipt to its
admission thread and each successful take to the executor thread. All
600 steady frames had ordered markers. In split.csv each group pools
frames across three launches. The ready marker precedes notification,
the wait marker immediately precedes the RMW return, and enter is in
the common take helper before the queue lock.

| Hz | Ordinary reader admitted by | Frames | Ready to wait return µs | Wait return to take entry µs | Grant to callback µs |
|---|---|---:|---:|---:|---:|
| 10 | executor | 100 | 3.48 | 3.42 | 9.29 |
| 10 | worker | 50 | 14.48 | 3.59 | 21.96 |
| 50 | executor | 93 | 3.47 | 3.42 | 9.27 |
| 50 | worker | 57 | 13.70 | 3.81 | 21.04 |

The largest route-dependent interval is before wait returns. It includes
notification, scheduling, lock contention and wait-set handling. Which
thread wins is not randomized. Direct polling avoids the worker but
changes other intervals. Its 10 Hz wait-return to take-entry median was
7.61 us here. Extra instrumentation also shifted the absolute timings.
Use the uninstrumented pairs to judge gains.

## Decision

Keep Pilot 5 unchanged. Do not introduce application-visible dynamic
pool loans or remove independent acquisition on this evidence. A future
experiment should preserve the worker's ability to collect while the
executor is busy and measure notifications and lock reacquisition
separately before changing scheduling. Check slow consumers, concurrent
waiters, callback registration and shutdown alongside timing. This
evidence does not establish a general RMW latency floor.

The final audit checked 243 launches and 17982 frames including diagnostic
controls. Three additional varying-size runs were functional only. No
swap I/O was observed in the monitored campaigns. Minimum sampled host
MemAvailable was 16975 MiB. All experiments used the installed Pilot 5
driver or its matching disposable guest copy. No driver switch was needed.
