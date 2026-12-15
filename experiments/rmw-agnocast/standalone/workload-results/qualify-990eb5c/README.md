# Qualification of worker and executor acquisition on Agnocast 2.4.1

**Keep the current worker implementation as the default.** The candidate
passed functional checks and improved the adapted crop workload. Coarse-grid
road p95 and CPU regressed in both fresh comparisons. Park this patch for
further work on reducing duplicate wakeups.

## Candidate

The [review patch](candidate.patch) applies inside the transport worktree's
src/rmw_agnocast package at 90d88b176. Applying it to a scratch copy reproduced
the tested src directory. The stock driver and transport library stay unchanged.

A blocking wait with one subscription can poll that reader's native routes.
The worker remains active even when the executor stalls. Either receiver can
admit the sample. The executor tries both the acquisition and registration
locks without waiting. When it loses, it disables those routes for the rest
of the wait and relies on queue notifications. A wait set reuses one eventfd
and registers its interest only during the wait. Other wait sets still get
notified when this executor admits data.

Multiple subscription slots, nonblocking polls, pending work, deadlines,
KEEP_ALL loss accounting and readers that have registered a message callback
stay on the usual worker path. Guards and other entity types can accompany
a single subscription. The existing explicit direct-only mode remains separate.

The [earlier prototype](../race-990eb5c/README.md) checked callback eligibility
before admission. A thread could install a callback during filtering and
cause the waiting executor to invoke it. [Registration probe](registration.cpp)
paused the winning executor inside filtering and raced registration against it.
The old code reproduced the problem in 10/10 trials. Holding the recursive
registration lock through opportunistic admission prevented it in 10/10,
including checks for buffered and subsequent notifications. A busy lock
leaves acquisition with the worker. See [trial output](registration.txt).

## Branched crop

All six orders of native Agnocast, current RMW (base) and candidate ran at
each rate. Rates alternated within blocks. Native used bundled CIE and the
RMW crops used standalone CIE. These adapted applications explicitly use
shared views and loans. Each RMW writer reported 60 loans. Both tap and sink
verified IDs 0–59 in all 36 launches. Drop the first ten for timing. Values
are medians of six per-launch p50 and inclusive p95 statistics in µs.
Paired changes use candidate minus base within each block.

| Hz | Sink native | Base | Candidate | Candidate/native | Paired change | Wins p50 / p95 |
|---|---:|---:|---:|---:|---:|---:|
| 10 | 585 / 984 | 764 / 1029 | 707 / 978 | 1.208 / 0.994 | −74 / −143 | 6 / 4 |
| 50 | 520 / 920 | 604 / 866 | 586 / 839 | 1.126 / 0.912 | −43 / −30 | 5 / 4 |

The intermediate tap still took 433 vs 344 µs at 10 Hz and 356 vs 296 µs at
50 Hz (candidate vs native median). Aggregate child CPU time rose by a paired
median 13 and 7 ms per launch respectively, around one second of CPU per
launch. Paired largest-child peak RSS changed by −0.86 and +0.41 MiB.
[Launch records](runs.csv) and [paired differences](pairs.csv) retain all
observations. Six blocks give limited precision for tails.

## Universe checks

[Three-LiDAR replay](sync.csv) ran one launch per configuration. Each stack
delivered all 24 nominal, 24 double-rate, 30 jitter and 32 saturation pairs.
Both saturation branches delivered 32 outputs with two competing timers.
In deliberate overflow, candidate and base paired 123/130, with seven clouds
missing and complete metadata. Native paired 57/130. Latencies on these
different surviving sets do not rank overload performance. Full-group
latencies and branch times in sync.csv are in ms.

### Excluded road timings (round 1)

The last three-LiDAR launch finished at 21:52:13 JST on December 15.
The [road block](road.csv) ran from 21:52:13 to 21:56:20. A separate workload
was reported after the three-LiDAR update. Its exact start is unknown.
Keep all six launches as correctness evidence only. The first candidate
coarse run reached the 1,900 MiB container limit and had a tracker p95
of 47.6 ms versus 31.7 ms for base. Neither the cause nor reproducibility
is established. The regression build started at 21:56:21.

Both grids and all three stacks passed the road checker. Each launch had
285 frames, 825 gyro and stop outputs, and complete MCAP readback. Cloud
widths and cluster and tracker counts matched native per timestamp. The
checker allows valid permutations of equal-time sensor payloads when
checking CRCs. The RMW uses view-aware readers with ordinary publication.
Native hands off to Cyclone DDS downstream. The view and private-copy
columns in ms start at the edge send timestamp. Total includes preparation.
See the [fixture definitions](../four-stack-990eb5c/README.md).

### Repeated road qualification on December 15

After clang-tidy finished, [follow.sh](follow.sh) ran two attribution probes
and twelve serial road launches from 22:29 to 22:38 JST. Each grid ran base,
native and candidate in one order and its reverse. The [launch log](quiet.txt)
records the order. The library hashes matched. Host MemAvailable sampled
every five seconds stayed at or above 14,368 MiB. The laptop was shared.
All 3,420 frames passed the road checks, including MCAP readback. No
per-frame width or object-count discrepancies appeared.

Use only rounds 2 and 3 of [road.csv](road.csv). Entries below average the
two launch statistics for each arm. Times are p50 / p95 in ms. CPU is
container CPU seconds per replay from the start signal to source exit.

| Grid | Stack | Shared view | Private copy complete | Send to tracker | Preparation through tracker | CPU |
|---|---|---:|---:|---:|---:|---:|
| Coarse | Current | 3.24 / 5.72 | 3.49 / 6.16 | 23.31 / 33.17 | 25.41 / 35.73 | 10.11 |
| Coarse | Candidate | 3.46 / 6.67 | 3.65 / 7.33 | 25.31 / 40.32 | 25.88 / 41.63 | 10.92 |
| Coarse | Native | 2.88 / 4.89 | 3.04 / 5.07 | 25.33 / 39.09 | 26.65 / 40.11 | 11.99 |
| Fine | Current | 3.05 / 5.54 | 3.23 / 6.16 | 54.14 / 75.18 | 54.82 / 75.85 | 18.07 |
| Fine | Candidate | 2.87 / 5.38 | 3.06 / 6.00 | 53.31 / 75.43 | 54.64 / 79.09 | 17.91 |
| Fine | Native | 2.62 / 4.87 | 2.77 / 5.14 | 55.38 / 77.41 | 56.10 / 80.77 | 19.67 |

[Paired changes](road_pairs.csv) show coarse total p95 increases of 5.40
and 6.38 ms and CPU increases of 0.41 and 1.20 s. This persisted when
the candidate peaked below 1,000 MiB in both runs. Base reached 1,900 MiB
in round 2. Compute [stage intervals](road_stages.csv) on individual frames.
Among the 15 slowest frames per launch, cloud output to cluster output
averaged 25.6 and 25.3 ms for the candidate versus 17.5 and 22.3 for base.
These intervals combine processing, scheduling and transport. They cannot
establish the cause. Fine total p95 rose 1.19 and 5.30 ms. In round 3,
preparation p95 rose from 1.61 to 10.99 ms while send-to-tracker p95 fell
from 75.20 to 74.54 ms. Separate percentiles are not additive.

[Diagnostic traces](winners.csv) match the successful receive thread to
the RCL take thread. Across both filters and the sink, the executor acquired
121/150 measured deliveries at 10 Hz and 98/150 at 50 Hz. These separate
crop probes confirm activation only for that fixture. Two road comparisons
support a decision on this laptop, with limited precision for other hosts.

## Correctness and replay

The installed library from the test-enabled colcon rebuild matched the
[measured library](libraries.sha256) byte for byte. The fresh tests use the
candidate's internal reader layout. All 25 package cases passed. The
[overlap probe](overlap.cpp) ran 100 rounds with two single-slot waits and
a multi-slot wait observing one reader. Each round also woke an unrelated
guard and took exactly one sample. The [held wait](hold.txt) received all
16 samples after writer retirement and handled a guard during a blocked
notification. [Delivery checks](check.txt) passed 12 bursts and 90 retirement
cases. These controlled schedules cannot guarantee delivery under arbitrary
descheduling or abrupt exit.

Use the prepared [race overlay](../race-990eb5c/README.md) and
[four-stack fixtures](../four-stack-990eb5c/README.md) in autoware-buffer-clean.
They supply the Lyrical Docker environment, release overlays, driver and
heaphook, native baseline, CIE builds and recorded inputs. Copy this
directory's scripts, CMake fragment and C++ probes into a fresh
build/early/generic/qualify-990eb5c. From the checkout root in a quiet window run

```bash
bash build/early/generic/qualify-990eb5c/replay.sh
bash build/early/generic/qualify-990eb5c/follow.sh
cd build/early/generic/qualify-990eb5c
python3 road_pairs.py
python3 road_stages.py
```

The wrapper assembles the individually executed stages and received a syntax
check. Clang 21 Release builds used one job with a 3,600 MiB container cap.
Check for 36 crop, 15 sync and six initial road results. Check every
registration trial and all package tests before interpreting results.
No fresh Zenoh or standalone Cyclone DDS control was run.

[Functional output](regression.txt) also covers 20 additional default poll
runs and five lease runs, long names, an idle reader, ten graph checks,
100 endpoint cycles with concurrent queries, four churn passes and mixed
typed and raw delivery. Disregard runtime measurements from these checks.
