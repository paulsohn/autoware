# Buffer endpoint codec validation

Compare standalone 8dd5131 with early selection of generated CDR callbacks.
Build agnocast_buffer, agnocastlib and rmw_agnocast with colcon, Clang 21,
Release and BUILD_TESTING enabled on Lyrical. With the 2.4.1 driver and
packaged hook, IPC, 25 RMW cases and the Python long-topic probe passed.
Repeat buffer_roundtrip and buffer_c_typesupport ten times each with CTest
--repeat until-fail:10. All 20 passed, including codec lookup counts, retry
after a missing codec, and Python to C++ to typed and raw Python image delivery.

Use the Stage E paired three-LiDAR road replay with standalone CIE, the
original synchronizer, generic Buffer view, short wait and 285 groups.
Run road/check.py against each output and read the MCAP. Rows are in run
order. The c build selects codecs at construction and s is stock. Each
build used its own transport build from identical source in rounds 1 and 2.
In round 3 both loaded the stock libagnocast.so. Check loaded paths in the
driver and child processes. The local scratch directory was
build/early/generic/codec-adoption-8dd5131 in autoware-buffer-clean.

All values after the tracker count are medians in ms over all available
frames including startup. Join edge-sent.csv, edge-received.csv and
result.json by timestamp. Preparation includes file reads. Measure view,
copy and tracker from immediately before the first publish. Total starts
before preparation. The incomplete run includes only 284 tracker times.

| Run | Tracked | Prep | View | Copy | Tracker | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| c-coarse-1 | 285 | 2.90 | 5.00 | 5.23 | 25.90 | 28.80 |
| s-coarse-1 | 285 | 0.38 | 5.01 | 5.19 | 26.50 | 26.98 |
| s-fine-1 | 285 | 0.48 | 4.83 | 5.02 | 59.59 | 60.07 |
| c-fine-1 | 284 | 0.66 | 6.05 | 6.44 | 73.51 | 74.14 |
| s-coarse-2 | 285 | 1.65 | 4.90 | 5.13 | 24.77 | 27.24 |
| c-coarse-2 | 285 | 1.37 | 5.00 | 5.16 | 25.91 | 29.04 |
| c-fine-2 | 285 | 4.54 | 4.94 | 5.13 | 59.68 | 65.98 |
| s-fine-2 | 285 | 6.01 | 4.86 | 5.04 | 61.71 | 68.42 |
| s-coarse-3 | 285 | 5.51 | 4.91 | 5.07 | 26.72 | 32.95 |
| c-coarse-3 | 285 | 5.87 | 4.86 | 5.01 | 25.28 | 31.32 |
| c-fine-3 | 285 | 5.96 | 4.59 | 4.78 | 58.13 | 64.73 |
| s-fine-3 | 285 | 7.24 | 4.42 | 4.59 | 56.66 | 63.68 |

All 3,420 synchronized clouds arrived and passed MCAP checks. The first
candidate fine run failed downstream coverage at zero-based frame 261.
Two preceding cluster callbacks arrived over 240 ms after input preparation
started. The cluster input keeps one sample at roughly 100 ms intervals.
Backlog is plausible but the exact loss point is unknown. Both subsequent
candidate fine runs passed unchanged. In round 3 fine, total tracker p95
was 104.8 ms versus 85.2 ms stock. In round 2 it was 103.4 versus 103.5 ms.
These runs establish no consistent tracker speedup or tail guarantee.
Retain the optimization for the measured reduction in repeated dispatch
on the focused crop workload. Keep overloaded fine-grid delivery open.

## Qualification criteria for the follow-up

Treat passing API, IPC and language interoperability checks as implementation
validation. Production qualification also requires representative load tests.
Keep the candidate local while a missing result or a repeatable slowdown is
unexplained. A faster focused workload cannot offset a delivery failure.

Use one RMW binary and transport build. Toggle only early codec resolution,
with the same executors, queue depths, input and instrumentation. Run two
pairs per grid with both orders. Check every input stamp, live payload,
recorded payload, cluster result and tracker result. Count incomplete runs
and retain their traces. A clean retry alone does not explain a prior miss.
If either arm drops a result, locate the first missing stage and test whether
the same mechanism occurs independently of the switch.

Compare paired medians and p95 for shared view, copy completion, tracker
from publication and tracker from preparation. Report CPU and distinguish
time spent preparing input, waiting for the cluster callback and executing
it. Investigate repeated deterioration across orders or a new tail failure.
Use the historical 1.2× native reference as an engineering milestone.
Mixed results with few runs cannot establish equivalence. Hold publication
when material risk remains unresolved.

## Single-binary investigation, 2026-12-14

Start with candidate 642ff5643 (standalone 629a9d6). In a disposable copy
gate only the Buffer endpoint constructor's early resolution block on
`BENCH_CACHE=on`. Set the variable explicitly in both modes. Off retains
per-operation dispatch. Both arms include the candidate's serialization
helper, so this isolates early resolution rather than every source change.
Recompile endpoints.cpp and relink with the same Clang 21 Release flags
and objects. Bind the resulting library at the candidate install path in
both arms. Use the same stock libagnocast.so, shared-view crop, standalone
CIE, original synchronizer and 80 ms naive matching timeout throughout.

Record the input stamp and wall clock just before publishing each projected
cloud, at cluster callback entry and immediately before and after publishing
its output. Also measure thread CPU from callback entry through publication.
Write the cluster row after the last timestamp. The input interval includes
publication, transport and executor dispatch. It is not pure queue time.

The scratch directory in autoware-buffer-clean is
`build/early/generic/codec-ab-629a9d6`. Run its batch.sh with the first
six tags below followed by off-coarse-2 and on-coarse-2. Repeat the last
pair with suffix 3 in fresh directories after the failure described below.
Keep 285 groups including startup. Join the additional projected.csv and
cluster.csv by stamp to the original records. Values are median/p95 in ms
using linear interpolation. CPU is graph CPU seconds. Eight complete runs
passed check.py, including live payload, tracking and MCAP readback.
The table excludes both members of the interrupted pair.

| Run | View | Copy | Tracker from publish | Tracker from prep | CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| off-fine-1 | 2.57/5.44 | 2.71/5.92 | 53.71/77.18 | 56.63/79.98 | 19.26 |
| on-fine-1 | 4.41/5.97 | 4.58/6.48 | 56.25/78.47 | 58.98/81.13 | 19.78 |
| on-coarse-1 | 5.15/7.27 | 5.31/7.94 | 27.90/36.01 | 30.79/39.52 | 12.24 |
| off-coarse-1 | 5.46/7.06 | 5.65/7.43 | 28.87/36.46 | 31.06/39.91 | 12.41 |
| on-fine-2 | 4.32/5.96 | 4.53/6.59 | 55.20/79.34 | 57.99/81.98 | 19.83 |
| off-fine-2 | 4.28/6.16 | 4.47/6.59 | 55.12/78.62 | 58.01/81.47 | 19.64 |
| off-coarse-3 | 5.04/8.49 | 5.29/8.67 | 25.22/38.05 | 30.68/44.98 | 12.95 |
| on-coarse-3 | 5.22/8.24 | 5.44/8.58 | 25.17/38.46 | 32.46/44.27 | 12.61 |

| Run | Preparation | Cluster input to callback | Callback to output publish | Callback thread CPU through publish |
| --- | ---: | ---: | ---: | ---: |
| off-fine-1 | 2.82/3.75 | 0.15/0.23 | 39.25/58.63 | 39.30/58.72 |
| on-fine-1 | 2.73/3.79 | 0.14/0.24 | 39.55/59.35 | 39.62/59.45 |
| on-coarse-1 | 3.05/3.90 | 0.14/0.22 | 8.94/12.15 | 9.04/12.27 |
| off-coarse-1 | 2.77/3.81 | 0.15/0.21 | 9.42/12.69 | 9.53/12.84 |
| on-fine-2 | 2.81/3.58 | 0.14/0.24 | 39.07/58.58 | 39.17/58.67 |
| off-fine-2 | 2.85/3.77 | 0.15/0.24 | 38.97/58.56 | 39.05/58.64 |
| off-coarse-3 | 4.73/11.11 | 0.17/0.34 | 7.33/12.28 | 7.49/12.42 |
| on-coarse-3 | 6.57/11.45 | 0.16/0.32 | 7.31/11.45 | 7.45/11.58 |

The first fine pair's 1.84 ms view difference shrank to 0.03 ms in reverse
order. Fine tracker p95 from publication increased by 1.29 and 0.72 ms.
The earlier 19.6 ms total p95 increase did not recur. In coarse pair 3,
the extra 1.78 ms in total median accompanied 1.84 ms more preparation.
Publication-to-tracker median fell by 0.05 ms. No consistent large cost
emerged, but the fine tail and small sample leave neutrality unproven.

### Interrupted pair and sensor skew

Off-coarse-2 passed 285 groups (view 5.22/7.44 ms, copy 5.37/7.69 ms,
total 28.93/39.36 ms, 12.23 CPU seconds). On-coarse-2 stopped at the
duplicate-stamp assertion. Group 255 was sent once. Preparation took
60.35 ms, the three publishes took 2.69 ms and the first handoff came
111 ms after publication began. The two outputs were about 30 ms apart.

Reapply the crop bounds from check.py to each sensor in clouds.bin.
Search for each entire cropped byte string in the uncompressed MCAP and
check that the ranges abut within the payload. The first 24,312 points
were right and left from group 255 (CRC32 3745548982). The next 149,266
were right and left from 256 and top from 255. Both outputs used stamp
1797251189752147923. This is a mixed synchronization result, not two
deliveries of identical bytes. There was no per-sensor arrival trace to
establish exactly why the top sensor was late.

In the scratch skew replay, wait immediately before the third publication
in zero-based group 30 of 50. A 110 ms delay exceeded the timeout. Both
modes stopped with the same duplicate stamp pattern. The MCAPs contained
22,591 side points from group 30 and then 132,392 points combining those
from the sides of 31 and the top of 30. Both 20 ms controls passed 50/50.

### Cluster backlog

In the scratch backlog replay, sleep 205 ms at entry to cluster callback
30 of 70 fine groups. Keep the publisher, executor and input cadence fixed.
At depth one, both modes recorded all 70 clouds but processed only 69.
Frame 32 was published while callback 30 was still running and frame 31
never entered the callback. At input depth five both modes processed
70/70, with maximum total tracker latency above 260 ms. This is a diagnostic
control, not a proposed queue-depth change.

Both mechanisms reproduce without caching. Neither injected test proves
the cause of the original uninstrumented frame 261 loss or the frequency
of failures in normal operation. Keep publication on hold. Next capture
per-sensor receipt and timeout decisions in the synchronizer and repeat
fine-grid pairs under comparable load. No experimental switch, injected
delay or queue change was added to either middleware package.

## Collector trace and independent sensor delay

Use the same single-binary harness under `codec-ab-629a9d6/sync`. Add
wall-clock timestamps to the sync library at each sensor callback, collector
insertion, timer reset, timeout, completion and handoff to publish_clouds.
Record sensor stamp, topic, collector address and number of clouds. A handoff
can still be suppressed by the node's late-message policy. Use these traces
for diagnosis only. All latency comparisons below use the untraced synchronizer.

Delay the top publication at group 30 in a 50-group coarse replay. With
naive matching and 80 ms timeout the 20 ms control passed with caching
off and on. With 110 ms skew the timers fired 80.09 and 80.10 ms after
reset, respectively. Both handed off two sides, then matched top 30 with
sides 31. This reproduces the mixed payload from the failed run without
requiring a duplicate RMW delivery. It does not identify the cause of the
original sensor delay.

The first probe slept inside a single producer loop and blocked group 31.
For the independent probe, publish top 30 on a delayed thread. Send sides
31 on schedule and join the thread before sending top 31 to preserve order
within the top stream. Run each combination once with caching on. Advanced
matching uses three zero offsets and 2 ms noise windows because this fixture
assigns the same stamp to all three clouds. The acceptance check requires
all three payloads for every stamp and complete tracker and bag coverage.

| Matching | Timeout | Blocked producer | Independent top delay |
| --- | ---: | --- | --- |
| Naive | 80 ms | Mixed | Mixed |
| Advanced | 80 ms | Partial | Partial |
| Naive | 150 ms | 50/50 passed | Mixed |
| Advanced | 150 ms | 50/50 passed | 50/50 passed |

With independent skew and 150 ms naive matching, sides 31 arrived about
89 ms after sides 30. Top 30 arrived at 112 ms and joined the newer group.
Top 31 then joined the older group. Neither collector timed out. The naive
policy minimizes arrival-time distance among collectors missing that topic.
Advanced matching selected the correct collectors by stamp. At 80 ms it
could still only deliver a partial first cloud before top 30 arrived.
Use timestamp matching to test overlapping groups and choose a wait budget
independently. A longer wait can defer output and the synthetic offsets
are not a vehicle calibration. Keep ordinary replay settings unchanged.

## Fine-grid repeats with host monitoring

Keep the untraced synchronizer, 80 ms naive policy, original cluster probe
and the same RMW switch. Under `codec-ab-629a9d6`, run `matched/run.py` for
pairs 3 and 4, then `prepared/run.py` for pairs 5 and 6. Each row replays
the same 285 groups in a fresh graph. Use both orders within each protocol.
Start below 81°C and with at least 5 GiB available. Sample host CPU time,
Tctl and available memory every half second. Other cores approximate the
mean busy CPUs outside the graph by subtracting graph CPU time from host
busy time over the first-to-last input interval. The sampling windows
differ slightly. These are observed laptop conditions, not isolated CPUs.

For pairs 3 and 4, start the original timer before filling the three input
clouds. For pairs 5 and 6, prepare one group ahead and sleep until its
scheduled stamp. Record preparation separately. In the latter two pairs
the last column of latency starts at scheduled release, excluding input
preparation. Compare like protocols only. Each latency is median/p95 in
ms across all frames. Tracker from publish starts before publishing the
first sensor. Input to callback starts just before publishing to the cluster.

| Run | View | Copy | Input to callback | Cluster work | Tracker from publish | Tracker from start | CPU s | Other cores | Mean °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| on-fine-3 | 4.67/6.91 | 4.84/7.34 | 0.14/0.27 | 38.58/58.03 | 55.62/77.64 | 58.24/80.27 | 19.96 | 0.56 | 82.0 |
| off-fine-3 | 4.80/7.65 | 5.02/8.01 | 0.15/0.27 | 38.67/58.30 | 56.27/79.00 | 57.18/79.82 | 20.01 | 0.43 | 82.9 |
| off-fine-4 | 4.74/7.40 | 5.00/7.68 | 0.16/0.30 | 38.69/57.98 | 56.08/79.31 | 57.08/79.91 | 20.14 | 0.47 | 83.1 |
| on-fine-4 | 4.76/7.18 | 4.91/7.74 | 0.15/0.25 | 38.72/58.79 | 56.00/79.23 | 57.09/80.20 | 20.12 | 0.47 | 83.4 |
| off-fine-5 | 4.97/8.56 | 5.22/8.77 | 0.16/0.31 | 39.00/58.94 | 56.93/80.84 | 56.99/80.90 | 20.96 | 0.53 | 84.6 |
| on-fine-5 | 4.91/7.72 | 5.18/8.25 | 0.15/0.28 | 39.01/58.82 | 57.00/78.64 | 57.06/78.70 | 20.34 | 0.46 | 85.0 |
| on-fine-6 | 4.94/7.90 | 5.21/8.31 | 0.15/0.28 | 38.85/58.29 | 56.93/78.29 | 56.99/78.35 | 20.45 | 0.48 | 84.4 |
| off-fine-6 | 5.12/7.69 | 5.34/8.04 | 0.16/0.30 | 38.91/58.63 | 56.96/80.76 | 57.03/80.83 | 20.58 | 0.45 | 84.9 |

All 2,280 groups in these eight runs passed the live checks, tracking and
MCAP readback. All 1,140 prepared groups were ready before their target
stamps. Actual publish calls started 0.06/0.08 ms after the target in
each prepared run. Host load and temperature were similar within each
prepared pair. No codec or executor settings changed between protocols.

In ordinary fine pairs 1–4, total tracker p95 rose by 1.15, 0.51, 0.45 and
0.30 ms with early selection. Starting at publication, the corresponding
changes were +1.29, +0.72, −1.36 and −0.08 ms. The start boundary matters.
For example, in pair 3 median preparation time rose from 0.67 to 2.93 ms.
Preparation includes allocation and file reads. It is part of application
latency even though it precedes publication.

With preparation moved ahead, tracker p95 from publication fell by 2.20
and 2.47 ms. The median changed by less than 0.08 ms in either direction.
Shared-view p95 moved in opposite directions. These small paired samples
do not establish a universal speedup or equivalence. The large original
tail increase did not follow codec selection under controlled replay.

### Decision

Retain the codec candidate on the strength of its focused benefit and
the absence of a repeatable large transport slowdown. Report the small
ordinary total p95 increase alongside the prepared controls. The prior
untraced loss and skew have plausible, independently reproducible pipeline
mechanisms, but their original triggers remain unknown. Do not claim a
loss-free production pipeline or silently relax the replay criteria.
Track synchronization and queue budgets separately from the RMW change.
