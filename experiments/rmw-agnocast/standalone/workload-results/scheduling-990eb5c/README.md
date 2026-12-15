# Where the ordinary worker handoff spends time

The [notification comparison](../handoff-990eb5c/README.md) left a question
about scheduling. How much of the delay after a worker starts notifying
an executor is time queued for CPU?

## Run-queue check

The executor recorded zero added run-queue delay in 199 of 200 unrestricted
waits. It still took a median 27.30 µs at 10 Hz and 11.75 µs at 50 Hz to
get from notification start to the end of rmw_wait. Sharing one logical
CPU forced the two threads to take turns and yielded measurable run-queue
delay on every sample.

| Placement | Hz | Positive delay / 100 | Median queue µs | Median handoff µs |
| --- | ---: | ---: | ---: | ---: |
| Unrestricted | 10 | 0 | 0 | 27.30 |
| Unrestricted | 50 | 1 | 0 | 11.75 |
| Same logical CPU | 10 | 100 | 4.52 | 18.19 |
| Same logical CPU | 50 | 100 | 3.37 | 12.31 |
| Separate physical cores | 10 | 7 | 0 | 19.02 |
| Separate physical cores | 50 | 9 | 0 | 16.44 |

[Per-frame counters](queues.csv) use the difference in the second field
of /proc/thread-self/schedstat before blocking and after the return stamp.
Every interval covered one scheduled execution following sleep. These
reads surround the whole wait, so delays during unrelated preemption can
also count. The host restricted perf events and had kernel.sched_schedstats
set to zero. The same-CPU control demonstrates counter sensitivity on this
host. Zero recorded delay does not imply an instantaneous wake. Time before
enqueue, idle exit and kernel work cannot be partitioned by this counter.
No kernel settings changed.

## Independent timing breakdown

Each cell gives the median microseconds over 150 frames in a separate
three-launch block. The worker starts notification after admission. The
executor records its first readiness scan after the condition variable
reacquires the context mutex. The return stamp follows readiness checks
and filtering. Dispatch ends at callback entry.

| Placement | Hz | Notify call | Notify start to scan | Scan to return | Whole handoff | Dispatch | Publish to callback |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Unrestricted | 10 | 4.1 | 22.1 | 3.9 | 26.6 | 8.5 | 77.6 |
| Same CPU | 10 | 6.6 | 14.1 | 3.6 | 17.8 | 22.4 | 91.0 |
| SMT siblings | 10 | 5.1 | 12.8 | 4.1 | 17.0 | 21.1 | 84.0 |
| Separate cores | 10 | 4.7 | 13.3 | 4.7 | 18.6 | 21.7 | 92.2 |
| Unrestricted | 50 | 3.4 | 17.1 | 3.3 | 20.0 | 6.8 | 63.0 |
| Same CPU | 50 | 5.3 | 10.4 | 2.7 | 13.6 | 12.2 | 62.3 |
| SMT siblings | 50 | 2.7 | 7.7 | 1.9 | 9.7 | 5.9 | 36.8 |
| Separate cores | 50 | 2.5 | 8.6 | 2.7 | 11.6 | 7.0 | 50.6 |

The notify call overlaps executor wakeup. In [the traces](stages.csv)
a negative after_notify_us means the executor scanned before the worker
stamped notification completion. The wait_cpu_us counter spans the prior
predicate check through the post-wake scan, including sleep entry. It
cannot be subtracted directly from wall time to infer scheduler latency.
Stamping also adds clock reads and shared writes. Use this table for
attribution only. Individual medians need not sum.

Only 9/150 unrestricted 10 Hz and 2/150 unrestricted 50 Hz samples
changed executor CPU between predicate checks. Migration cannot explain
the typical gap. The largest interval was before the post-wake scan.
At 10 Hz the pinned configurations shortened this interval while the
dispatch interval grew. Pinning also changes where the rest of the
reader and the writer run, so comparisons against unrestricted launches
do not isolate worker placement.

## Uninstrumented validation

Use the median of three [launch summaries](place.csv) for each metric.
Latency is publish to callback in µs. CPU seconds cover both child processes
including startup. At each rate the same three placements ran in rotating
order. All 54 launches across the three blocks delivered 60/60 frames.
Minimum reported host MemAvailable across builds and launches was 11,462 MiB.

| Placement | 10 Hz p50 / p95 | 50 Hz p50 / p95 | CPU seconds at 10 / 50 Hz |
| --- | ---: | ---: | ---: |
| Unrestricted | 73.99 / 109.88 | 63.09 / 80.22 | 0.172 / 0.188 |
| Separate cores | 77.78 / 120.13 | 40.30 / 94.27 | 0.185 / 0.159 |
| SMT siblings | 84.73 / 142.24 | 43.04 / 91.05 | 0.199 / 0.161 |

Both pinned layouts lowered p50 and launch CPU in every 50 Hz round,
but improved p95 in only one round each. At 10 Hz neither had a stable
median advantage. One SMT launch reached p95 571.83 µs, retained in
the data. Its cause is unknown. Three launches are too few to qualify
a deployment policy.

Leave placement unrestricted by default. The counters weaken the case
for tuning scheduling priority to address ordinary run-queue contention.
To isolate the 50 Hz result, hold the writer and reader fixed while
leaving only the transport worker free to migrate, then compare against
both fixed worker placements. Repeat on another core group. Include
native Agnocast with the same process placement before attributing any
relative gain to the RMW. This study made no fresh native comparison.

## Repeating the experiment

Start with the [same Path setup](../handoff-990eb5c/README.md), package
tree 88df930c251c16c57d5727415d5f1712048f2644. Use separate overlays.
Apply [sched.patch](sched.patch) from the repository root for the timing
block. Add [runqueue.patch](runqueue.patch) on top for the counter block.
Use only [placement.patch](placement.patch) on the original sources for
the uninstrumented comparison. These are test patches for this fixture.
The CPU selections are laptop-specific and require the indicated logical
CPUs in the allowed set.

Build rmw_agnocast with sequential colcon, Clang 21 Release and the
unchanged transport. Source each overlay on top of the Lyrical standalone
CIE and Path installations. Point PATH_BENCH_EXPECT_RMW at the absolute
path of that overlay's librmw_agnocast.so and verify its mapped inode.
Use RMW_IMPLEMENTATION=rmw_agnocast and ROS_DISABLE_LOANED_MESSAGES=0.
Leave AGNOCAST_RMW_POLL_TOPIC unset. Run path-case.py with the 64-pose
Path binary, heaphook path, standalone-cie and a fresh output prefix,
setting PATH_BENCH_HZ to 10 then 50 each round.

| Label | PATH_BENCH_WRITER_CPU | PATH_BENCH_READER_CPU | WORK_CPU |
| --- | --- | --- | --- |
| free | unset | unset | unset |
| same | 6 | 4 | 4 |
| core | 6 | 4 | 5 |
| smt | 6 | 4 | 20 |

On this Ryzen 9 8940HX, CPUs 4 and 20 are hardware threads of one core.
CPUs 4, 5 and 6 are separate cores sharing L3. The reader inherits the
specified CPU. Only the /path_latency acquisition worker changes its
affinity. Check recorded CPU IDs or the startup confirmation. No spinning,
priority changes or idle-state overrides were used.

* Timing order by round was free/same/core/smt, smt/core/same/free,
  core/free/smt/same.
* Counter order was free/same/core then core/same/free.
* Uninstrumented order was free/core/smt, smt/free/core, core/smt/free.

Verify all 60 samples per launch, shared addresses, and rate within 5%.
Keep frames 10–59. Join the trace to each publication/callback window.
Pair notify with the following sent on the worker and the first scan
following notify on the returning thread. Match the last pre and first
post on the same executor around its return. For each trace row the
fields are monotonic ns, event, thread, CPU and thread CPU ns. For pre
and post the last two fields are scheduling count and run-queue ns.
