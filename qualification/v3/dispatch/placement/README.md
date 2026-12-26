# Path delivery under controlled CPU placement

This is a diagnostic extension of the [dispatch experiment](../README.md).
Use the same prerequisites, successful candidate contracts, and a quiet
host. It runs only Agnocast at 50 Hz with a 512-pose Path. The regular
publisher remains unmodified. Do not deploy the probes. They assume one
subscription and up to 60 takes. They write their records at process exit.

## Reproduce

Start at the repository root after preparing the dispatch builds. Check
the topology first. CPU 4 runs the publisher except in the mirror test, which
uses CPU 10. The subscription process
inherits one CPU from 5, 6, 11 and 12. On this laptop 4–6 share an L3
cache and 10–12 share a different L3. Each is a distinct physical core.
Use equivalent IDs in the fixture and report checks on another host.
Affinity limits where the benchmark runs. It does not reserve CPUs, set
their frequency, disable idle states or control sibling threads.

```bash
lscpu -e=CPU,CORE,CACHE
set -eo pipefail
q=$PWD/qualification/v3/dispatch
p=$q/placement
bash "$p/stage"
bash "$p/cross-stage"
```

Run this block for each of `fixed`, `mirror`, `split`, `together`, and `cross`.

```bash
series=fixed
bash "$q/run" smoke "$series" | tee "build/dispatch-$series-smoke.log"
smoke=$(head -1 "build/dispatch-$series-smoke.log")
SMOKE="$smoke" bash "$q/run" measure "$series" | tee "build/dispatch-$series-measure.log"
```

Generate the two tables.

```bash
python3 "$p/report.py" $(head -1 -q build/dispatch-{fixed,mirror,split,together}-{smoke,measure}.log) >build/placement.csv
python3 "$p/summary.py" build/placement.csv
python3 "$p/compare.py" build/placement.csv
python3 "$p/report_cross.py" $(head -1 -q build/dispatch-cross-{smoke,measure}.log) >build/placement-cross.csv
python3 "$p/summary_cross.py" build/placement-cross.csv
```

## Paired launches

The first four series each run eight blocks. Every block includes
standalone CIE with the baseline twice, rclcpp alone, deferred read
alone, and both. Rotate the four treatments within each cache group and
place the duplicate at alternating ends. One-worker EventsCBGExecutor
runs the baseline and rclcpp only. It does not go through rmw_wait.

- `fixed` runs the previous uninstrumented binaries with worker and executor
  on one CPU. Check the CPU at callback entry.
- `mirror` repeats `fixed` with the publisher on the other cache group.
  The same receiver CPUs now have the opposite relationship to the publisher.
- `split` gives the receive worker its own physical core in the same L3 as
  the executor. Swap roles between cores. Record both the worker CPU and
  the CPU and thread ID at admission. Compare against the callback thread.
- `together` runs the same probes with both receivers on one CPU.

In [results.csv](results.csv) use the `all` rows for launch comparisons.
Each launch discards ten frames and reports medians and nearest-rank
p95s on 50. The summary prints the baseline median across rounds, then
the median of eight within-round changes relative to that baseline.
Negative means faster. Use the second baseline to gauge variation. Small
owner groups are diagnostic only. The winning receiver is an outcome of
scheduling. Timing a subset of its wins cannot measure the effect of
forcing that receiver to win.

All intervals are microseconds. Admission runs from source timestamp to
queue timestamp, including publication and scheduling. Poll runs up to
the winning receiver's poll return. Receive continues to entry into
Reader::admit. Dispatch runs from the queue timestamp to callback entry.
Resume ends just before rmw_wait returns, selection at RMW take entry.
Zero timestamps for unused paths yield empty cells.

## Same-process control

`cross` uses CIE with each rclcpp build and both receiver placements.
Within each launch change only the deferred read policy. Use frames
8 through 55 and alternate off/on/on/off or its inverse. Every group of
four has all combinations of prior and current policy. Pair the two
current policies holding the prior policy fixed, then test for an effect
of the prior policy holding the current policy fixed. The latter checks
whether clearing the token on the next wait delays the next sample.

[The contrasts](cross.csv) give median differences in microseconds per
launch. The `all` and `prior` rows include every selected frame. A
policy assignment does not imply a deferred read. Only the competing
wait whose last poll woke on the notification descriptor alone can
defer, and only if the readiness check succeeds. The `eligible` rows
compare per-policy medians conditional on that poll outcome, requiring
at least five observations on each side. Postpoll measures the executor's
last poll return to wait return. Selection by poll outcome can introduce
bias, so use all frames for the primary comparison.

The two p95 columns compare nearest-rank percentiles using 24 frames
per policy in each launch. Treat them as descriptive. Neither the
conditional subset nor the prior-policy comparison measures a whole
run with the optimization always enabled.
