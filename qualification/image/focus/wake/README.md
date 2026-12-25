# Path receiver handoff, 25 December 2026

Question: when the worker receives first, how much of the delay to take
belongs to signalling, relocking and executor dispatch? Can we save time
without changing independent acquisition or ROS ownership?

Use the [Path fixture](../path/README.md) with ordinary Pilot 5 at b75c3b6,
the verified driver 87B998E64119975CFE16348, standalone CIE, a single
subscriber, 512 poses and frame IDs of 9 or 80 characters. No scoped fill
or forced direct polling. Compare identical builds of transport, heaphook,
rcl, rclcpp and CIE. Only wait.cpp differs between the uninstrumented sources.
Keep the laptop on AC with the display active. The monitor records driver,
available memory, swap and suspend state. Build in the one-CPU 4 GiB
Lyrical container with colcon Release. Timed runs and builds are sequential.

Run from build/image/focus with p5, packed, packed-init and follow prepared.
Use the installed dispatch_detail probe from ../../qualification/image/dispatch
relative to build/image. The scripts create fresh output directories.

```bash
q=../../../qualification/image/focus/wake
bash "$q/measure"
python3 "$q/analyze.py" wakestudy/wake25
bash "$q/build"
bash "$q/replay"
bash "$q/detail"
python3 "$q/segments.py" execstudy/detail25
bash "$q/repeat"
python3 "$q/verify.py"
```

## Measuring the wait

The 12 diagnostic launches in wake.csv recorded 600 post-warmup frames.
An executor and a worker can both poll the transport. When the worker
acquires first, the executor can wake on the transport, lose the receive
lock, and sleep again waiting on the worker's signal descriptor.
Of the 381 worker admissions, 274 involved two poll returns. In those
frames the following intervals had these medians in microseconds.

| Interval | 10 Hz | 50 Hz |
|---|---:|---:|
| Ready to end of notification | 3.60 | 3.21 |
| End of notification to final poll return | 4.93 | 4.93 |
| Final poll return to context lock attempt | 3.00 | 2.98 |
| Final context lock acquisition | 0.10 | 0.09 |
| Lock acquired to final wait marker | 0.69 | 0.62 |

Notification runs on another thread and can overlap executor work.
The second row includes scheduler and syscall effects. It cannot isolate
scheduler delay. The poll return can precede readiness when the executor
does admission itself. Intervals are signed and medians need not add.

## Candidate

On a signal wake, check the competing subscription under the context lock.
If already ready, retain the lock and take the usual filtering path. This
avoids reading the eventfd and walking stale route flags. The next blocking
wait drains any pending token before its locked predicate check. Keep
the normal path for unrelated notifications and direct readers. The
worker continues acquiring while the executor is busy. All 43 RMW contracts
passed in a matching guest, including multi-waiter and direct-reader tests.

The second trace in segments.csv adds executor probes. It covers 1200
measured frames across 24 launches. After a worker admission the candidate
took the shortcut 360 times out of 363. For those frames, final poll return
to the last RMW wait marker took 0.86 us at both rates. Worker admissions
on stock Pilot 5 took 3.74 and 3.73 us. The worker vs executor split changes
between launches, and instrumentation can change timing. The comparison
is descriptive, not a per-frame causal estimate.

The interval from the wait marker to entering the take helper spans
wait cleanup, rcl, executor wait-set processing, selection, subscription
dispatch and loan handling. On baseline worker admissions its medians were
4.95 and 4.36 us at 10 and 50 Hz. The largest individual segment here was
rcl_wait return to the end of executor wait_for_work (1.46 and 1.24 us).
The take itself took under 1 us in these groups. A slower 10 Hz group with
executor admission in the candidate spent 9.97 us from wait to take, with
increases spread over several stages. These measurements do not identify a
single client-layer operation responsible for the variation.

## End-to-end decision

Use all25.csv for the 32 uninstrumented pairs. Each launch contains
24 warmup and 50 measured frames. For each trial divide candidate
statistics by the matching Pilot 5 statistic and take the median across
pairs. These ratios use Pilot 5 as denominator. They cannot establish
parity with native. Reverse the order of each pair and of workloads
in the second four trials. CPU includes the entire child process lifetime.

| Label characters | Hz | Delivery median / p95 | Total median / p95 | CPU |
|---|---:|---:|---:|---:|
| 9 | 10 | 0.927 / 0.923 | 0.956 / 0.904 | 0.981 |
| 9 | 50 | 0.988 / 0.962 | 0.970 / 0.922 | 0.986 |
| 80 | 10 | 0.980 / 1.088 | 0.976 / 1.129 | 1.045 |
| 80 | 50 | 0.990 / 1.011 | 0.977 / 0.982 | 1.050 |

Overall, 22/32 delivery medians and 18/32 p95 values improved.
The median paired difference was -1.22 us for delivery and -2.71 us
for its p95. Paired median ratios ranged from 0.645 to 1.743.
In the reverse block every long-label 10 Hz pair lost at p95, including
preparation before publication. This cautions against attributing the
whole tail change to the receiver. Each p95 also depends on very few
of the 50 steady observations. Keep the additional long-label replay
separate from the original matrix. To reproduce, run bash "$q/confirm"
and python3 "$q/confirm.py" from focus.

Four confirmation pairs gave 1.037 / 0.989 for long-label 10 Hz
delivery. The prior four consecutive p95 losses did not repeat.
Across all twelve pairs for this case, delivery was 0.988 / 1.035,
total 0.982 / 1.107 and CPU 1.025. Preparation p95 itself was 1.176.
The confirmation does not establish a causal regression. It also
does not establish a stable end-to-end benefit that warrants changing
the default. Keep early.patch as an experiment. Do not weaken independent
acquisition or change the kernel on this evidence.

All 108 launches completed, with no observed swap traffic and a minimum
sampled 14158 MiB available. Raw runs remain under build/image/focus.
The diagnostic overlay generator initially failed before compilation
because an executed helper overwrote its source variable. The corrected
script uses a separate name. The comparison used the successful overlays.
