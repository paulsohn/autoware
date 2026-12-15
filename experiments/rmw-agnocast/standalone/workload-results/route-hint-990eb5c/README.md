# Can a transport wakeup overlap worker acquisition?

Keep the existing condition variable. The early indication improved the
small Path median in five of six matched 10 Hz rounds but only two of six
50 Hz rounds. It also introduces extra wakeups and a persistent eventfd
per participating wait set. The experiment does not establish a general
latency improvement. No native comparison or production change here.

## Same-library control

The first screen changed the wait primitive as well as the wakeup source.
For [the control](control.csv), use a single binary for three arms.

* A uses the existing condition variable.
* B polls the transport for an early indication plus a context eventfd.
* C uses the same poll array as B with transport descriptors disabled
  (fd = -1). Only the context eventfd can wake it.

Standalone CIE ran ABC, BCA, CAB, CBA, ACB, BAC at each rate. All columns
report medians of six launch results. Latency is publish to callback in µs.

| Hz | A p50 / p95 | B p50 / p95 | C p50 / p95 | A / B / C child CPU seconds |
| --- | ---: | ---: | ---: | ---: |
| 10 | 73.46 / 92.61 | 66.60 / 90.35 | 82.05 / 100.73 | 0.139 / 0.140 / 0.138 |
| 50 | 54.41 / 75.44 | 55.15 / 71.33 | 66.71 / 80.71 | 0.115 / 0.139 / 0.138 |

B beat C on p50 in 11/12 pairs. This shows a benefit within the poll
implementation. Against A, median paired changes in p50 / p95 were
−7.07 / +1.97 µs at 10 Hz and +2.01 / −1.28 µs at 50 Hz. B improved p95
in three and four pairs respectively. Medians of paired changes can
differ from subtracting the table columns. Six rounds on one laptop do
not establish a stable tail or CPU effect.

## What changed

The [direct wait](../direct-990eb5c/README.md) loses data if the executor
stalls and a publisher replaces or retires its samples. The
[dual poller](../handoff-990eb5c/README.md) lets two threads compete for a
sample. This experiment keeps the worker as the only thread that drains the
transport. A single-subscription wait set polls the same route descriptors
for an early indication and also waits on its context eventfd. It checks
the pending queue under the context lock before returning readiness. If
nothing is ready after a wake, it switches to the original condition
variable with the original deadline. This avoids spinning on an unread
descriptor. There is no configured CPU placement or busy wait.

Only the ordinary single-subscription wait path changes. Event callbacks
bypass that path, and multi-subscription waits keep their previous behavior.
The prototype inherits the direct path's persistent context eventfd
registration. A different subscription can wake it unnecessarily. This
is a potential cost on larger graphs.

## First screen

Median of four launch p50 / p95 values in µs from [these runs](screen.csv).
The two executors used the same typed subscription.

| Executor and load | Worker | Early indication |
| --- | ---: | ---: |
| Standalone CIE 10 Hz | 72.66 / 89.67 | 62.37 / 94.89 |
| Standalone CIE 50 Hz | 51.10 / 68.86 | 43.90 / 59.74 |
| SingleThreaded 10 Hz | 73.29 / 91.23 | 65.35 / 83.99 |
| SingleThreaded 50 Hz | 43.26 / 68.94 | 42.15 / 61.25 |
| Standalone CIE 50 Hz with stalls | 54.33 / 10190.29 | 46.31 / 10186.19 |

The intentional callback stalls dominate pressure p95. Arm A used the
original library and B the [prototype](hint.patch). Run in AB, BA, BA, AB
order. The shell sourced each overlay inside the per-launch subshell,
so its child CPU counters can include setup. Use the single-library
control block for CPU comparisons.

## Where the time moved

Separate [instrumented runs](stages.csv) used standalone CIE for two pairs
per rate. Medians below pool the 100 timed frames per cell. The worker
timestamp follows poll, admission starts after acquisition, and notification
starts after admission. Dispatch spans the end of rmw_wait to take entry.
Loan time ends when the RMW assigns the output pointer. Medians of stages
do not add up to total latency.

| Hz and arm | Publish to worker | Acquire | Admit | Notify to wait return | Dispatch | Loan | Loan to callback | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 A | 31.61 | 12.74 | 0.77 | 18.17 | 5.67 | 0.88 | 1.43 | 76.39 |
| 10 B | 29.59 | 12.79 | 0.77 | 10.11 | 14.39 | 1.63 | 3.57 | 74.20 |
| 50 A | 13.93 | 9.56 | 0.39 | 14.90 | 4.60 | 0.71 | 1.00 | 49.00 |
| 50 B | 20.32 | 10.60 | 0.47 | 8.92 | 4.33 | 0.67 | 0.97 | 49.80 |

In B the executor reached a second wait on 78/100 frames at 10 Hz and
86/100 at 50 Hz. In each of those cases poll reported a route without the
context signal and the queue was still empty at the readiness check.
The retry marker precedes the condition variable call. It does not prove
a kernel sleep. The notify interval shrank, but at 10 Hz dispatch took
longer and at 50 Hz the worker woke later. Tracing cannot establish why
those other intervals grew.

## Reproduction

Use the [executor fixture](../executors-990eb5c/README.md#reproduction-notes)
with rmw_agnocast tree 88df930c251c16c57d5727415d5f1712048f2644.
Apply hint.patch from the package directory with patch -p1. For the
three-way control apply control.patch on top. For diagnostics instead
apply trace.patch on top of hint.patch and save the temporary trace file
and reader/writer clocks before the harness deletes them. Join stamps
within each publish-to-callback window. Use TEST_HINT=1 for B and leave
both switches unset for A. C sets both TEST_HINT=1 and TEST_SIGNAL_ONLY=1.
The switches are checked for presence and exist only in test overlays.

Build each overlay with Clang 21, sequential Release colcon (-O3) and the
same installed transport. Run the Path fixture with ROS_DISABLE_LOANED_MESSAGES=0
and AGNOCAST_RMW_POLL_TOPIC unset. Verify the mapped RMW and CIE libraries,
all 60 sequence IDs, nested loan addresses and source rate within 5%.
Exclude ten warmups and compute p50 and p95 per launch. For pressure use
PATH_PRESSURE=1 at 50 Hz. The control runs source the overlay once for
the batch. CPU seconds include child startup and teardown.

## Delivery and regression checks

All 84 launches (40 screen, 8 instrumented and 36 control) delivered
60/60 frames. The prototype also passed the [burst and retirement
fixtures](../direct-990eb5c/README.md) with direct selection unset.
All 12 bursts delivered 16/16, including publisher depth 1. The live,
admitted, idle and immediate retirement cases each delivered 20/20.
Both process-exit cases delivered 5/5.

Reuse the original 25 RMW test executables and test/run.py, with the
last library-directory argument of each CTest entry changed to the
prototype's installed library directory. Set AGNOCAST_HOOK as in the
original suite. Check the loaded library with LD_DEBUG=libs on poll_check
using AGNOCAST_RMW_POLL_TOPIC=/contract_test and LD_PRELOAD set to the
hook. All 25 tests passed. The explicit direct-poll checks are regression
controls and do not exercise the new ordinary wait path.
