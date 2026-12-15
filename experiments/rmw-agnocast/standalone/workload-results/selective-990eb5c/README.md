# Selective reader wakeups

Compare standalone be99292 (A) with candidate/selective-reader-wakeups
990eb5c (B). A successful ordinary reader admission wakes the blocking
wait sets that contain that reader. Waits on the same subscription can
overlap. Guards, RPCs, deadline handling and rejection events can affect
other entities and retain broad notification. Mixed descriptor waits
continue to receive eventfd notifications.

## Focused check

Build each revision using the graph-cache-b1dd70b colcon procedure with
Clang 21 Release, BUILD_TESTING enabled and one build job. The candidate
passed the IPC test and all 25 RMW scenarios. The lease test passed five
more times and poll_default passed 20 more times. The latter includes two
wait sets sharing a reader and a third released by a guard. Long topics,
idle reader shutdown, ten graph-cache iterations and 100 endpoint cycles
with four concurrent observers also passed.

Use the Lyrical overlay and heap hook from each build. Set
PATH_BENCH_EXPECT_RMW to the absolute path of the plugin to verify the
mapping. Run each mode in separate processes in A B B A order.

```bash
LD_PRELOAD="$AGNOCAST_HOOK" python3 wakeup.py raw
LD_PRELOAD="$AGNOCAST_HOOK" python3 wakeup.py executor
```

Twenty independent readers share one context. Prime every reader, send 500
messages to just one and then exercise all readers again. Sum scheduler
slices for the 19 idle threads during the middle interval. Raw wait sets
went from 11,092 and 11,217 slices to zero in both trials. With rclpy
executors, counts went from 30,657 and 31,229 to 19,370 and 19,778.
The focused test ran during a separate memory-limited Bazel build. Use
it as a wakeup check, not a latency benchmark.

## Product replay

Use the Bazel Phase 9.24.5 official LiDAR load test, native x86-64, domain
98, OMP_NUM_THREADS=1 and passive OpenMP waits. Preserve the baseline
Bazel plugin before the candidate build. Stage the existing Bazel module
with only the candidate package sources and test overlaid. Build with
a 5,500 MiB cgroup limit and no swap.

```bash
bazel --batch build --config=runtime --config=linux-x86_64 --jobs=1 --lockfile_mode=error --override_module=rmw_agnocast_standalone="$module" @rmw_agnocast_standalone//:rmw_agnocast
```

Use the same previously built load_test executable and runfiles with
only the plugin symlink changed between private runfile trees. Run the
standalone Python preload wrapper with the standard load_test arguments.
The local harness and logs are in autoware-buffer-clean under
build/early/generic/select-wait/bazel. Each launch has an 8 GiB limit,
no swap and a 4 GiB host reserve. Inspect /proc maps at readiness.
All 71 mapped processes per trial used the intended plugin. No standalone
compiler output or colcon library was used in the product.

```bash
python3 summarize.py a1 b1 a2 b2 a3 b3
```

The summary includes budget misses. The first post-reboot baseline took
44.3 s to reach readiness and missed NDT stamps. Exclude that cold launch
from the warm CPU comparison. Treat the remaining launches as exploratory
because of host variation, small sample count and fixed launch order.

| Mean CPU cores | A warm (2) | B warm (3) |
| --- | ---: | ---: |
| Product | 6.484 | 4.821 |
| AD API | 0.762 | 0.434 |
| Component state monitor | 0.379 | 0.186 |
| Root pointcloud container | 1.481 | 1.245 |

Every warm launch delivered all 618 raw stamps with 100% NDT coverage.
A3 and B2 missed the 300 ms pose p95 budget at 301.59 and 302.04 ms.
All other warm budgets passed. No replay hit its memory limit. The reduction
in unrelated schedules is reproducible. The product CPU difference includes
variation outside the affected containers and is not a portable prediction.
Repeat with balanced ordering before promotion. Include single-waiter latency
and contention with large wait sets because each admission now scans active
subscriptions. Check callback registration and shutdown during churn.
