# Candidate C wait-to-take investigation, 2026-12-24

The W marker used in the earlier arrival trace is the return of rcl_wait.
For this probe, measure from the RMW API return through entry to
rmw_take_with_info. These boundaries include the intervening client layers.
No changes to the candidate, kernel, executor, or application binary.
This diagnostic library interposes dynamically linked calls in the receiving
process only. Its C++ symbol names and calling convention are specific to
the frozen x86-64 Lyrical build. Keep it out of application installations.

## Replay

Use the prepared sibling fixture and candidate C described in ../README.md.
Run from the Image checkout with new output directory names. Keep the pilot
driver loaded and the AC, display, memory and swap checks enabled. The build
uses the existing one-job colcon container. The scripts expect the original
stage9 bench files and the shared qualification lock.

```bash
bash qualification/image/dispatch/prepare
cd build/image
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/dispatch/run_probes.py dispatch
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/dispatch/run_probes.py cross cross
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/dispatch/run_probes.py deep detail
python3 ../../qualification/image/dispatch/analyze.py dispatch
python3 ../../qualification/image/dispatch/analyze.py cross/65536
python3 ../../qualification/image/dispatch/analyze.py cross/4194304
python3 ../../qualification/image/dispatch/analyze.py deep
```

The initial baseline used the large case first in each round. The final
runner rotates case order in addition to probe mode. Baseline file sizes
are inferred from rate (10 Hz large, 50 Hz small). The cross-run filenames
include size. The original six exploratory detail launches confirmed the
notification boundary. The six deep launches supersede them by adding
ownership release and logging. The original detail launch attempt failed to
acquire the lock immediately after build. The build helper now closes its
inherited lock descriptor for the child monitor. An initial cross runner
attempt failed before launch because the report directory was absent.

## Evidence

18 baseline/control launches, 12 crossed launches and 6 final detail launches
validated, in addition to the 6 exploratory launches. All have 60 ordered
frames, verified library identities, payload sharing and rate. The first 10
frames are excluded from timing. Analysis requires a single ordered sequence
of wait and take markers on the callback TID for every measured frame.
Available memory stayed above 12,400 MiB at checks. See dispatch.csv for
wall and CPU summaries, deep.csv for the follow-up, and the two byte-count
CSVs for the crossover. Each row pools 150 frames in three runs. Times in
microseconds, inclusive p95. Per-launch figures are in *-launches.csv.

| Payload | 10 Hz median / p95 | 50 Hz median / p95 |
|---|---:|---:|
| 64 KiB | 4.66 / 15.58 | 4.50 / 6.75 |
| 4 MiB | 14.77 / 24.92 | 5.15 / 11.80 |

For 4 MiB, keeping frames on the same callback CPU as the preceding frame
gave 14.65 µs at 10 Hz (131 frames) and 5.10 at 50 Hz (126). This is a
stratification by observed CPU, not controlled affinity. It does not rule
out migration between samples, clock changes or cache effects.

In the baseline 4 MiB 10 Hz wall probe the median interval was 13.68 µs.
The RMW-to-rcl return took 0.65, wait return to selection 3.96, selection
2.05, the message creation bracket 1.79, and rcl_take to RMW entry 2.12.
The creation bracket runs from can_loan_messages returning false to the
following get_topic_name call. It includes surrounding control flow.
The deeper trace measured 1.18 for storage_release_ownerships, 0.49 for
the notification check and 1.09 for the debug logging enabled check.
These separate medians are not additive or estimates of removable time.

CPU mode reads CLOCK_THREAD_CPUTIME_ID and RUSAGE_THREAD only at the ends.
For the large case the medians were 16.32 wall and 15.77 CPU, one interval
with a context switch. For the small case they were 6.69 and 6.42 with
zero switches. The clock samples are staggered and add overhead. Treat
wall minus CPU as a diagnostic only. This excludes frequent descheduling
during that interval as the main explanation. It says nothing about
scheduling before wait return.

Instrumentation matters. Median per-launch delivery for base / wall / CPU
was 65.2 / 76.1 / 79.9 at 4 MiB and 47.2 / 39.6 / 52.0 at 64 KiB.
Do not compare probe results to a native gate. The extra work is spread
across client code, with a large rate effect for the large-payload fixture.
The callback checks every byte of the new and previous frame after entry.
Test prior-frame memory traffic independently from idle time and core
frequency before proposing changes to ROS ownership or scheduling. Retain
full verification in the qualification workload.
