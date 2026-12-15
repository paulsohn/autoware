# Configuring the Path callback with standalone CIE

Keep unrestricted placement as the default. The configurator successfully
targeted just the executor thread, but pinning it alone increased p95 in
all eight matched comparisons. Pinning the worker as well reduced typical
50 Hz latency at the cost of occasional long delays. The evidence does
not justify adding a worker configuration interface yet.

## Results

Publish to callback in µs, median of four launch percentiles per cell.
The maximum is the worst of 200 timed frames per condition.

| Arm | Executor / worker CPUs | 10 Hz p50 / p95 | 50 Hz p50 / p95 | Max at 10 / 50 Hz |
| --- | --- | ---: | ---: | ---: |
| free | unrestricted / unrestricted | 76.6 / 97.5 | 53.4 / 73.8 | 201 / 90 |
| exec | 4 / unrestricted | 84.8 / 129.9 | 60.6 / 85.0 | 824 / 1613 |
| core | 4 / 5, separate cores | 88.9 / 229.0 | 40.5 / 65.9 | 2813 / 1034 |
| smt | 4 / 20, one physical core | 81.1 / 123.7 | 43.9 / 69.2 | 288 / 1881 |

At 50 Hz separate cores reduced p50 in four rounds and p95 in three
against both free and exec. Each restricted arm saw one frame above
1 ms. At 10 Hz all restricted arms had higher p95 than free in every
round. Separate cores had three frames above 1 ms. No unrestricted
frame crossed 1 ms. These counts cannot establish the cause of the
outliers. Repeat on a different CPU pair before generalizing.

All 32 measured launches delivered 60/60 frames. All 16 reader threads
were checked before publication in each launch. Minimum reported host
MemAvailable was 11,064 MiB. The discovery launch is excluded.

## How the placement was verified

The standalone CIE executor publishes its callback-group ID and Linux
thread ID. Start its thread_configurator_node in the reader's PID namespace
before the reader. A discovery launch with an unmatched ID showed the exact
group name. It includes the reader's parameter services and the Path
subscription. Use the full name in [the configuration](exec.yaml).
For the free control use the same file with an empty affinity list.
All four arms run the configurator with SCHED_OTHER and nice 0.

Before starting the writer, require successful configuration, find the
announced TID in the reader process and query each thread with
sched_getaffinity. Check executor policy and nice value, and check that
the main thread retains the original mask. In the two worker arms,
require exactly one additional pinned thread and the worker's own startup
confirmation. The worker setting comes from the
[experimental placement patch](../scheduling-990eb5c/placement.patch).
CIE controls only the executor here. The writer and other reader threads
retain the original CPUs 0–31. No production scheduling options changed.

## Reproduction

Use the [placement setup](../scheduling-990eb5c/README.md) with the same
worker-only overlay for all arms. Reuse the Release Lyrical Path binary,
standalone CIE and heaphook. The fixture uses KeepLast(16) for CIE
callback-group announcements. The Path topic is unchanged. This tests
a configurator present at startup, with the diagnostic announcement
override. It does not verify late discovery or unmodified announcement
history.

Apply [the harness patch](case.patch) at the repository root in a scratch
checkout. In the existing Lyrical fixture, leave PATH_BENCH_READER_CPU,
PATH_BENCH_WRITER_CPU and AGNOCAST_RMW_POLL_TOPIC unset. Select
rmw_agnocast and enable loans. Set PATH_BENCH_EXPECT_RMW to the absolute
path to the overlay library. Set CFG to the appropriate YAML path.
Set WORK_CPU only for the two worker arms. Use a fresh prefix for each
launch. For example, inside the sourced container for the exec arm:

```bash
unset PATH_BENCH_READER_CPU PATH_BENCH_WRITER_CPU WORK_CPU AGNOCAST_RMW_POLL_TOPIC
export RMW_IMPLEMENTATION=rmw_agnocast
export ROS_DISABLE_LOANED_MESSAGES=0
export ROS_DOMAIN_ID=173
export PATH_BENCH_HZ=50
export CFG=experiments/rmw-agnocast/standalone/workload-results/cie-placement-990eb5c/exec.yaml
python3 experiments/rmw-agnocast/path-case.py /ws/build/early/generic/stage-e/regression/path "$AGNOCAST_HOOK" standalone-cie /tmp/exec-50-1
```

Run 50 then 10 Hz in each round, with these orders at both rates.

1. free, exec, core, smt
2. exec, smt, free, core
3. smt, core, exec, free
4. core, free, smt, exec

Check RMW identity, loan addresses for the nested Path data, sequence,
60 frames and source rate within 5%. Discard frames 0–9 for timing.
Compute percentiles within a launch, then take the median across four
launches. Pair by round and rate. CPU seconds in [runs.csv](runs.csv)
include all three child processes and startup. Each launch used a fresh
memory-limited container on the same laptop. These short runs are
exploratory, particularly for p95. No native comparison was run here.
