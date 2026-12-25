# Pilot 5 Image delivery after shared metadata

The baseline here is C from [the Image experiment](README.md). The checkout
continues to represent C. Each variant starts with a fresh copy of its sources.
All tests use the same Pilot driver and Lyrical installation. No changes to
the transport, the scheduler, the executor or rosidl_buffer.

## D. Where callback latency accumulates

The ordinary single-subscription wait can monitor the native descriptors in
parallel with the independent reader worker. A successful nonblocking
acquisition lets the executor admit the sample itself. The worker continues
to acquire while callbacks run. Classify the thread that actually called
receive using its TID and the callback TID, checked against the wait trace.
This grouping is observational. It does not randomly assign work to threads.

The diagnostic build adds thread-local timestamp markers to C. Each row of
stages.csv gives median microseconds from the named boundary to the next,
ending at callback entry. Notification duration is a separate interval that
may overlap the executor. The last column is measured delivery. The two
acquirers appear in different proportions across runs. Instrumentation can
change who wins the race.

| 4 MiB, 10 Hz | Worker admits | Executor admits |
|---|---:|---:|
| Samples after warmup | 39 | 111 |
| Queue admission complete to wait return | 17.06 | 3.91 |
| Wait return to RMW take entry | 16.26 | 12.62 |
| Collect Buffer slots | 0.09 | 0.08 |
| Retain loan | 0.32 | 0.16 |
| Install view | 1.39 | 1.34 |
| Finish take to callback | 2.10 | 1.95 |
| Delivery | 91.06 | 70.48 |

The wait-to-take interval includes ROS client and executor work and any
descheduling. It cannot be assigned solely to a specific library or to CPU
time. The native client has no equivalent RMW wait or take. Its corresponding
reference is the receive-completion to callback interval in trace.csv.

## E and F

E changes only the single competing subscription case. When acquisition
fails and the predicates are still false after relocking, switch to a
condition variable instead of polling the signal descriptor again. Replace
the registration under the context lock, recheck the predicate and use the
original absolute timeout. Other waits keep their existing behavior.
EH adds one counter marker to this branch in a separate diagnostic build.

F starts again from C. Install views using the layout visitor and one owner per
sample, without a temporary vector of Buffer addresses. Dynamic layouts require
a separate traversal to verify count before installation. The public Buffer
move assignment and its reinitialization of the moved-from CPU backend remain
unchanged. Avoid modifying private Buffer state or bypassing lifetime rules.

## Reproduction

Start from the prepared A–C checkout and fixture described in README.md,
including check-metadata. Rebuild the reader failure probe because it accesses
private endpoint layout. The remaining probes use the public API. Each variant
gets six Buffer checks, three executor admission cases, two polling cases,
two background failure cases, retirement, topic handoff and loan queue checks.

```bash
bash qualification/image/build D
cd build/image
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/trace.py stages D
python3 ../../qualification/image/stages.py
cd ../..
bash qualification/image/build E
bash qualification/image/build-probe
bash qualification/image/contracts E
bash qualification/image/build F
bash qualification/image/contracts F
bash qualification/image/contracts C
cd build/image
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/run.py handoff EF
python3 ../../qualification/image/handoff.py handoff
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/trace.py handoff-trace C E F
python3 ../../qualification/image/trace-groups.py handoff-trace C E F
bash ../../qualification/image/check-fallback
```

The uninstrumented matrix compares native, C/E/F views and C/F private
readers. Use the same six rotated and reversed rounds and per-launch statistics
as the earlier experiment. The comparison to C uses the same ownership mode.
A filesystem search overlapped part of the initial 4 MiB block. Check the
conclusion excluding that block as a sensitivity analysis.

## Results on 2026-12-24

All 16 scenarios passed independently on C, E and F. All 72 uninstrumented
launches validated (4,320 frames checked, 3,600 timed). The two tables
report medians of six per-launch medians and p95 values in microseconds.

| Delivery | 4 MiB 10 Hz | 64 KiB 50 Hz |
|---|---:|---:|
| Native | 42.4 / 55.0 | 29.1 / 44.5 |
| C view | 66.4 / 90.9 | 34.2 / 61.0 |
| E view | 72.4 / 103.6 | 40.4 / 59.6 |
| F view | 71.7 / 102.0 | 40.9 / 67.5 |
| C private | 260.9 / 451.1 | 48.8 / 75.7 |
| F private | 277.9 / 505.6 | 38.7 / 66.9 |

| Total including preparation | 4 MiB 10 Hz | 64 KiB 50 Hz |
|---|---:|---:|
| C view | 293.5 / 511.6 | 41.8 / 74.5 |
| E view | 345.7 / 579.4 | 51.2 / 75.4 |
| F view | 306.2 / 521.3 | 48.2 / 81.1 |

C view delivery relative to native was 1.615 / 1.654 and 1.291 / 1.400
using medians of paired ratios. The smaller case is sensitive to run variation
and did not repeat the earlier 1.07 median. E lost all six 4 MiB p95 pairs
and F lost five. Excluding the initial 4 MiB block, the paired delivery
ratios to C were 1.140 / 1.168 for E and 1.103 / 1.112 for F. No consistent
CPU gain emerged. Keep C for further investigation and reject both changes
as performance optimizations. This screen cannot establish that removing
one allocation itself causes a regression.

See handoff-rounds.csv and handoff-summary.csv. The script uses the source
results.csv copied to handoff-rounds.csv with LF line endings. The hashes in
handoff.sha256 identify the tested libraries.

Six D launches and 18 additional diagnostic launches validated. At 4 MiB,
executor admission occurred in 124/150 C, 79/150 E and 75/150 F measured
frames. Their conditional delivery medians were 72.1, 71.2 and 71.3 µs.
Worker admission gave 90.0, 78.8 and 86.9 µs. See handoff-groups.csv.
The proportions reversed direction at 64 KiB. These are separate diagnostic
runs and cannot explain the exact proportions in uninstrumented results.
E's fallback marker fired 21 times during 60 large frames and 14 during
60 small frames in two separate checks including warmup. An initial reporting
glob also selected the container script. The corrected parser revalidated
both captured runs. These counts are wait transitions, not unique frames.

Next isolate the ROS wait-return to take interval, including scheduling
and application message allocation, before considering another change to
the middleware. Avoid inferring a benefit from the acquisition split alone.
