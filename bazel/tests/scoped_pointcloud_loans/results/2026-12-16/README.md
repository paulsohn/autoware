# Single-subscription waits in the crop pipeline

Compare standalone `19183e39f` against its parent baseline `990eb5c19` and
the Phase 9.23 native Agnocast control at `abf8bea29`. The new middleware
allows a blocking wait with one eligible subscription slot to receive alongside
the normal worker. Explicit direct polling is disabled on both standalone
arms. This tests the default receive policy with the shared-view crop fixture.

## Reproduce

1. Prepare the three-process fixtures using the [matched contention protocol](../2026-12-15/contention/README.md#loaded-standalone-versus-native-agnocast).
   Freeze the native and baseline standalone runfiles. Build
   `@rmw_agnocast_standalone//:rmw_agnocast` at `2fc68a427` with the runtime
   and linux-x86_64 profiles. Duplicate the frozen standalone runfiles, replacing
   all copies of librmw_agnocast.so in the duplicate with the new library.
   On this build the SHA-256 hashes start with `b05f87abe54afd59` for
   the baseline and `1880703b67e08c90` for the update. Check the plugin mapped
   by each child process in /proc before collecting its steady-state frames.
2. Use the saved native runner in agnocast mode. For each standalone run use
   the stock runner from the Bazel checkout, with the contention-enabled
   binaries, BENCH_CROP_VIEW=1, ROS_DISABLE_LOANED_MESSAGES=0 and
   AGNOCAST_RMW_POLL_TOPIC unset throughout. Use domain 91. For a quiet group
   unset BENCH_COMPETING_CALLBACK. For a loaded group give it a fresh absolute
   interval-file path. The producer publishes one trigger immediately before
   each cloud stamp. Its 250 µs callback shares the crop input's default group.
3. Run the six permutations of native, previous and candidate (A, B and C, respectively)
   in the order ABC, ACB, BAC, BCA, CAB, CBA. Use that round's order for both conditions. Run quiet first in odd
   rounds and loaded first in even rounds. Start fresh processes for each
   group. Validate all 60 cloud sequences and payloads plus every loaded
   trigger. Pool frames 10–59 across rounds for each arm and condition,
   taking the median and nearest-rank p95 of 300 frames. The native gate
   requires both pooled ratios to be at most 1.20 and full delivery.

The experiment uses the native x86-64 host on AC with the powersave governor.
It measures end-to-end time from completed cloud preparation to sink callback
entry. These timestamps do not count executor-assisted acquisitions or
distinguish scheduler delay from middleware work.

## Results

| Workload | Native median / p95 (µs) | Previous median / p95 (µs) | Candidate median / p95 (µs) | Candidate / native |
| --- | ---: | ---: | ---: | ---: |
| Quiet | 401.9 / 599.8 | 488.0 / 690.6 | 495.6 / 681.7 | 1.233 / 1.136 |
| Competing callback | 645.5 / 1,001.1 | 770.1 / 999.9 | 786.3 / 985.6 | 1.218 / 0.985 |

All 2,160 clouds verified in order and all 1,080 triggers verified.
During steady state, trigger intervals overlapped the measured cloud interval
in 300/300 native, 298/300 previous and 300/300 candidate frames. The
candidate's pooled median was 1.6% higher than the previous plugin when quiet
and 2.1% higher with contention. Pooled p95 was 1.3% and 1.4% lower,
respectively. Compared with the previous plugin, candidate medians improved
in two of six rounds in each workload. Candidate p95 improved in two quiet
rounds and five loaded rounds. The 1.20× native gate passed individually
in two quiet and two loaded rounds. Both pooled medians missed the limit.

The earlier loaded opt-in result used direct readers on both edges.
This run leaves the workers active and only allows the executor to help on
eligible waits. It supplies no evidence for replacing the opt-in profile.
[All frames and trigger offsets](frames.csv) include the warmup period.

## Descriptor-limit review

The fresh-wait case in `//bazel/tests/standalone_rmw:wait_descriptor_limit`
sets the process soft RLIMIT_NOFILE to zero after creating an idle subscription,
a guard and a wait set. Allocation of the extra eventfd fails with EMFILE.
On the accepted implementation the worker-backed wait then returns when the
guard fires. Restore the limit and verify guard delivery on the same wait set.

A separate sequence exposes a regression. To reproduce in a disposable
checkout, change the limit sequence in that test from `(0, limits[0])` to
`(0, limits[0], 0)`. Repeat it with the previous and candidate shared libraries
in otherwise identical test runfiles, using the standalone Python runner.
The previous revision returned guard readiness on all three calls. The
candidate returned an error on the third. The normal-limit call had already
allocated worker_fd. With the soft limit lowered again, strace showed
`ppoll(..., 3, ...) = -1 EINVAL`. The same candidate trace showed the
expected eventfd2 EMFILE on the **first** limited wait.

This requires lowering the limit below the poll array length after the
descriptor was cached. Ordinary descriptor exhaustion at a stable limit is
a different case. An upstream fix could fall back to the worker's
condition-variable wait for this opportunistic poll failure, retaining the
remaining timeout, readiness recheck and wake registration. Explicit direct
readers have no worker fallback. Include the three-call sequence in the
upstream regression suite before qualifying that fix.

## Quiet-only repeat

Repeat the same six balanced orders with only the quiet condition. Use the
same frozen executables, plugin hashes, 32,768 points per cloud, 10 Hz and
default receive policy. Leave the competing callback disabled for the entire
series. The host was on AC. In 31 five-second vmstat samples during the run,
aggregate CPU idle was 96–99% (median 98%), excluding the initial since-boot
sample. CPU idle is a host-wide measure; individual threads can still be delayed.

| Arm | Pooled median (µs) | Pooled p95 (µs) |
| --- | ---: | ---: |
| Native | 401.5 | 709.3 |
| Previous | 487.5 | 800.4 |
| Candidate | 471.9 | 653.8 |

All 1,080 clouds passed. The candidate reached **1.175× native median and
0.922× native p95**. Four of six rounds met both limits; rounds 4 and 5
missed on median (1.217× and 1.338×). Compared with the previous plugin,
candidate median fell 3.2% and p95 fell 18.3%. Median favored the candidate
in four rounds and p95 in five. The earlier quiet series missed the median
limit at 1.233×. These independent series show that the updated default path
can pass the pooled gate; repeatability near the median threshold remains
open. The [repeat frame records](quiet-repeat.csv) include all warmups.
