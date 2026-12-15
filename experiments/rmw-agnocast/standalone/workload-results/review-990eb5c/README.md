# Review of single-subscription acquisition, December 16 JST

**Recommend the revised patch for the next pilot release.** The descriptor
regression is fixed. The gain is clearest on blocking waits. Budget for
extra wakeups and keep tracking application p95 separately.

## Scope

The [revised patch](candidate.patch) applies from the rmw_agnocast package
root at 90d88b176. Applying it to a fresh copy reproduced the tested src
directory byte for byte. [Library hashes](lib.sha256) identify production
(base), the [first qualification](../qualify-990eb5c/README.md) build
(candidate), and the corrected build (fixed). Here fixed means a code fix.
All runs used the normal host power policy. The [frequency experiment](../frequency-990eb5c/README.md)
used the earlier candidate.

## Descriptor exhaustion

[limits.cpp](limits.cpp) creates an idle subscription, guard and wait set,
then temporarily lowers the process soft descriptor limit to zero. A second
thread triggers the guard after 25 ms. The original candidate returned an
error before the guard fired. Production could already wait on the worker's
condition variable. The revised version drops the extra poll descriptors
when eventfd allocation fails and uses the same condition variable. The
separate explicit direct-only mode still needs a descriptor because it has
no worker. The [test log](checks.txt) includes the repeat with the limit restored.

## Concurrency review

The worker remains able to receive throughout a blocking wait. The executor
may help with a single ordinary subscription. It tries both acquisition and
callback-registration locks before receiving. A failed attempt disables
the route for this wait and leaves the worker responsible for delivery.
Once a callback is installed, ordinary admission stays on the worker.
Deadline tracking, KEEP_ALL accounting, multiple subscription slots,
zero-time polls and already-ready work skip this optimization.

The waiter registers under the signals mutex and leaves before the output
arrays are modified. Queue readiness is checked under the context mutex
before sleep and after polling. A thread admitting its own sample skips
its own eventfd write. Other interested waiters still need a wakeup.
The extra descriptor remains open until wait-set destruction. Contending
for the same route can cause additional wakeups even when only one thread
receives. No sanitizer run or formal proof is implied.

The corrected build passed 25 package tests, 20 further poll_default
runs, five further lease runs, the IPC test, 100 overlapping wait rounds,
long-topic, idle reader, graph, mixed traffic and churn checks. The held
wait recovered 16/16 retired publishers. Guard progress under blocked
notification, ten callback-registration trials, 12 burst cases and 90
retirement trials passed. [Image results](images.csv) matched every
expected transfer and fallback across 960 frames per library. The first
loan of each fixed-size run and some size changes require a copy.

## Executor coverage

[Path](paths.csv) covers single-threaded, multi-threaded, EventsExecutor,
EventsCBGExecutor, standalone CIE and experimental EventsCBG-backed CIE.
Each arm ran at 10 Hz, 50 Hz and 50 Hz with periodic callback stalls.
All 2,160 frames passed sequence and loan checks. Statistics exclude the
first ten frames of each 60-frame launch. The pressure p95 includes the
scheduled stalls. Each cell has only one launch per library.

Standalone CIE initially showed higher p95 at both rates. EventsExecutor
also had a worse initial 50 Hz result. Four [additional paired runs](repeats.csv)
per case alternated library order. All 1,440 frames passed. Values below
are medians of four launch statistics in µs, excluding the initial screen.

| Path | Base p50 / p95 | Revised p50 / p95 | Lower p50 / p95 in four pairs |
|---|---:|---:|---:|
| Standalone CIE 10 Hz | 69.9 / 97.1 | 66.0 / 93.2 | 4 / 2 |
| Standalone CIE 50 Hz | 54.5 / 70.2 | 36.7 / 59.5 | 4 / 4 |
| EventsExecutor 50 Hz | 57.4 / 71.3 | 57.4 / 68.5 | 2 / 2 |

These runs support a gain on blocking waits. The 10 Hz CIE tail had
changes in both directions. Registered callbacks bypass competing
acquisition, so the EventsExecutor spread also illustrates launch
variability. There was no new native Path run to establish a native ratio.

## Autoware Universe

The [branched crop](crop.csv) checks verified all 60 frames at both tap
and sink in eight launches. Each loan-mode writer reported 60 loans.
At 50 Hz sink p50 and p95 fell in all three configurations. In the
10 Hz loan run the intermediate tap got slower and the final median
improved by only 9 µs. The final p95 rose by 39 µs. These are single
pairs, so retain the [six-block comparison](../qualify-990eb5c/README.md)
as the stronger estimate for the original candidate.

| Sink p50 / p95 in µs | Base | Revised |
|---|---:|---:|
| 50 Hz CPU | 712 / 870 | 578 / 799 |
| 50 Hz view | 682 / 836 | 639 / 762 |
| 50 Hz view and loan | 615 / 849 | 574 / 792 |
| 10 Hz view and loan | 753 / 1017 | 744 / 1056 |

[Three LiDARs](sync.csv) delivered 24/24 nominal, 24/24 double-rate,
30/30 jitter and 32/32 saturation pairs. In saturation each branch
delivered 32 outputs under two competing timers in both builds.
All observed synchronization inputs were views. The slow sink in
deliberate overflow received 123 clouds and 130 metadata records.
This matches the earlier production count. Delivery under overload
remains lossy.

[Road replays](road.csv) report milliseconds. View and copy completion
are separate measurements from the same send timestamp. Tracker starts
at send, and total includes preparation. Round 1 exercised both grids
with the corrected library only. Rounds 2 and 3 compare unpinned coarse
runs in opposite orders with normal host power management. The native
reference from the earlier qualification supplies timestamp-aligned cloud
widths and cluster and tracker counts. Matching counts cannot establish
byte equality or equivalent object geometry.

All 1,710 frames passed live and MCAP checks. No timestamp had a count
mismatch. Minimum recorded available host memory was 14,793 MiB across
the review. The launchers ran sequentially.

| Revised minus base | Base first | Revised first |
|---|---:|---:|
| View p50 / p95 ms | −0.011 / +0.382 | −0.006 / −0.096 |
| Private copy p50 / p95 ms | −0.043 / +0.141 | −0.017 / −0.616 |
| Total p50 / p95 ms | −0.396 / −0.323 | −0.851 / +1.024 |
| Graph CPU seconds | −0.036 | −0.243 |

The previous 5–6 ms p95 increase and CPU regression did not recur here.
The reversed order still showed a 3.2% p95 increase. Two pairs on one
laptop cannot exclude an intermittent tail cost. The earlier frequency
control showed extra switches and no consistent improvement to the full
graph. Keep the worker fallback and carry the unpinned coarse comparison
forward as a regression test. This review did not rerun the four-stack
suite or establish a new 1.2× comparison with native Agnocast.

[Replay instructions](reproduction.md)
