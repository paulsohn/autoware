# Product CPU during the 73-component LiDAR replay

On 2026-12-15, replayed the Phase 9.24.5 load test from Bazel checkout
74ddc0345 on native x86-64. The RMW sources match standalone be99292.
The gateway was inactive. The mapped standalone RMW library had SHA-256
2e6ecb53c04249f8e7bbec8bd39feac2c12d0f3210864861b3cd3692e45709cc.
The five prior pairs used the local incremental discovery change before
the final heartbeat and codec refinements.

Use the existing Phase 9.24.5 launchers for //bazel/tests/modular_replay:load_test
with the official bag and readiness protocol. Keep the load observer,
player and product on the same middleware. Run sequentially with a 2 GiB
host reserve, no cgroup swap and the existing memory guard. Save load.json
and resources.json per trial under a shared prefix with -agnocast and
-cyclone suffixes. From this directory run, for example, in Bash:

```bash
python3 product_cpu.py /tmp/autoware-9.24.5-jWtT/fixed-pair-{1..5}
python3 product_cpu.py /tmp/rmw-cpu-1215/new
```

The script reproduces the observer's weighted product mean over the clock
window, excluding the player and observer. It verifies each sum against
load.json. Use means across pairs so the process contributions add up.
The earlier 4.88 and 4.11 figures were medians across launches.

| Extra cores with the standalone RMW | Five-pair mean | Fresh pair |
| --- | ---: | ---: |
| Entire product | 1.051 | 1.105 |
| /adapi container | 0.384 | 0.381 |
| /system/component_state_monitor container | 0.178 | 0.182 |
| Root pointcloud container | 0.151 | 0.180 |

See five.txt and current.txt for all processes. The fresh pair ran Agnocast
first. Both passed all load checks and neither reached the memory limit.
One additional pair establishes consistency only.

## Where the work goes

Sample /proc/PID/task/TID/schedstat and wchan about twice per second for
the three containers above. Use only intervals inside the load window.
Among threads most often sleeping in a futex, excluding the main thread,
the fresh pair recorded 43,490 versus 3,015 scheduling slices/s in /adapi
and 18,607 versus 1,669 in the component monitor. These are thread groups,
not time measured inside futex or counts of callbacks.

In a separate passing diagnostic replay, append a tracing library after
the hook in the product launch environment. Count pthread_cond_wait,
pthread_cond_clockwait and pthread_cond_broadcast per thread, sampling
the condition address and CLOCK_MONOTONIC every 256 calls. Take stacks
at calls 257 and 1025. Resolve the mapped RMW offsets with addr2line -Cf.
The temporary scripts and traces are under /tmp/rmw-cpu-1215 on the test host.

In /adapi, 20 SingleThreadedExecutor threads reached rmw_wait on one
condition variable. They issued approximately 34,300 waits/s in total.
The same condition saw roughly 2,960 broadcasts/s. Samples included
TransportReader::run -> Reader::admit (0x61843) -> Context::notify.
GraphWatch::start (0x5b082) also triggered guards during startup.
The ordinary wait path shares a condition variable across wait sets,
so unrelated executors wake, contend for the context mutex and recheck
their predicates. A wake does not imply a callback.

A further diagnostic counted successful rcl_take calls for /clock.
Twenty /adapi threads took clock messages and repeatedly re-entered waits
between takes. This run failed load budgets including NDT coverage and
observer CPU. The host reported 96.5 C shortly afterward. Exclude the run
from CPU and latency comparisons. Neither thermal causation nor the fraction
of overhead attributable to /clock alone has been established.

Next compare targeted reader notifications against this baseline. Preserve
context-wide shutdown, event and guard behavior, and support overlapping wait
sets. A blind notify_one can awaken the wrong executor. Test concurrent
registration, teardown, missed wakes and multiple readers before repeating
the guarded replay. Check throughput and stamp coverage alongside CPU.
