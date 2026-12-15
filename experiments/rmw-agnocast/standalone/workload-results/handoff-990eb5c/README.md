# Blocking worker notifications on 990eb5c

## Where time goes

An ordinary subscription has a worker that wakes on a transport descriptor,
acquires a sample and queues it. It then wakes matching wait sets. This lets
the worker keep collecting samples during a long callback, which mattered in
the [publisher lifetime tests](../direct-990eb5c/README.md).

In [eight instrumented Path launches](timing.csv), the four ordinary worker
runs spent 0.49–0.88 µs at the median from entry to admission until just
before notification. From there through the end of rmw_wait they spent
9.53–20.94 µs. That interval includes waking the thread, scheduling,
reacquiring locks and checking readiness. It is not a measurement of
condition variable overhead alone. Stamps are in memory and joined by
publish and callback timestamps. Each stage reports its own median over
50 frames. Medians do not add. Keep these traces separate from timing runs.

## Candidates

Each patch applies separately to the rmw_agnocast package at tree
88df930c251c16c57d5727415d5f1712048f2644. All keep the worker running
and block without spinning.

* [Dual](dual.patch) lets a single-subscription wait set also poll the
  transport. The executor acquired 95 of 200 timed samples in the trace.
  Both threads compete for acquisition and attached wait sets also receive
  context eventfd writes. This changes which thread can run admission.
* [Early](early.patch) wakes interested waiters before the worker acquires
  the sample. Normal admission still signals readiness. A waiter that
  arrives too soon can go back to sleep and need another wakeup.
* [Futex](futex.patch) keeps the existing matching and admission order.
  A pending bit per wait set coalesces signals. Clear it under the context
  lock before scanning. If a signal arrives between unlocking and sleeping,
  the kernel observes the bit and skips sleeping. Timed waits use an
  absolute monotonic deadline. This Linux prototype assumes one sleeper
  per wait set. It adds syscall and timeout handling to maintain.

## Method

Use the [four-stack environment](../four-stack-990eb5c/README.md) and
[loan fixtures](../direct-990eb5c/README.md) on the laptop. Build each
package separately with sequential colcon, Clang 21 Release (-O3), the
same transport and patched rclcpp. Prepend the selected library directory
for both ends and leave AGNOCAST_RMW_POLL_TOPIC unset. Check the loaded
RMW, source rate within 5%, and all 60 frames. Compute p50 and p95 in
microseconds over frames 10–59. Child CPU seconds cover the launch.
Each comparison has its own baseline. No fresh native, Cyclone or Zenoh
comparisons were run here.

[Path](path.csv) uses 64 poses across processes with standalone CIE.
Alternate worker/candidate order across four pairs (AB BA BA AB) per
rate. Report the median of candidate minus worker within each pair.
Negative values favor the candidate. Small samples make these exploratory
estimates, especially for p95.

| Candidate | 10 Hz Δp50 / Δp95 | 50 Hz Δp50 / Δp95 | Lower p50 pairs (10 / 50 Hz) |
| --- | ---: | ---: | ---: |
| Dual | −11.60 / +7.19 | +8.67 / +5.82 | 3/4, 1/4 |
| Early | −2.31 / −12.93 | +5.04 / +5.55 | 3/4, 1/4 |
| Futex | −1.79 / −7.88 | +1.22 / −0.70 | 3/4, 2/4 |

[Crop](crop.csv) repeats early notification with host loans and shared
views, standalone CIE on the filters and a checked tap on the branched
graph. Verify the mapped library of each child. Two pairs in opposite
orders per case gave the following paired changes.

| Graph | 10 Hz Δp50 / Δp95 | 50 Hz Δp50 / Δp95 |
| --- | ---: | ---: |
| Straight | −51.92 / +4.79 | +5.79 / −5.72 |
| Branched | −0.78 / −23.58 | +5.58 / +40.11 |

The straight 10 Hz median fell in both pairs. Neither the tail nor the
branched medians show a consistent benefit across rates.

## Blocking wait probe

Use the [same-process Int32 probe](../selective-990eb5c/regression/wait_probe)
at widths 1 and 128. Time publish to rmw_wait return, verify the active
subscription and taken value, discard 100 warmups and keep 800 samples.
Each invocation also exercises wait-set churn. See [probe launches](probe.csv).
Run BA AB AB BA and reverse the order in the second futex block.

The one-reader futex p50 change fell from −1.56 µs in the first block
to −0.27 µs in the reverse block. Across eight pairs the median change
was −0.51 µs (7 wins) at width 1 and −1.02 µs (6 wins) at width 128.
The p95 changes were −0.89 and −0.39 µs respectively. This modest signal
did not translate to a consistent Path improvement. Median paired Path
child CPU changed by +1 ms at 10 Hz and +4 ms at 50 Hz for futex.

## Delivery and decision

For each candidate run the [burst](../direct-990eb5c/burst.py) and
[retirement](../direct-990eb5c/retire.py) checks with worker defaults,
the selected library in PATH_BENCH_EXPECT_RMW and the hook preloaded.
All three delivered all 16 values in each of 12 paused-reader bursts
and passed 90/90 retirement checks each. Run poll_check with
AGNOCAST_RMW_POLL_TOPIC=/contract_test ten times and its events mode
five times per candidate. All passed. The overlap check watches a
different ordinary shared reader. The explicit poll topic exercises
mixed operation and event callback registration. These focused checks
do not qualify a replacement for all wait contracts.

Keep selective condition variable notification. The largest measured
savings depend on workload and rate, and the futex gain is small for
the added synchronization code. Before another implementation change,
separate runnable-to-running delay from work in the executor using
scheduler traces matched to the same per-sample timestamps.
