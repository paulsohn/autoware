# Coarse-grid tracker latency on the integrated replay

## Finding

Production with the packaged driver reproduced a similar tail under
cold replay input. The integrated candidate's 40.14 ms p95 alone cannot
establish a regression from deferred history. There is still uncertainty
in the time after publication, especially clustering. Preserve both
end-to-end and publication-to-track measurements.

## Original evidence

[Per-run stages](original.csv) and [tail decomposition](tail.csv) use
the four [matched-stack runs](../integrated-6c36e37/README.md).
All comparisons use the same 285 input groups and aligned timestamps.
The second candidate trial had a p95 of 28.35 ms for the first 190 frames
and 46.97 ms for the last 95. Of its 54 preparation intervals above
5 ms, 53 occurred in the last third. The split is descriptive.

For the 15 slowest candidate frames, subtract the mean of both production
values at the same frame index. In trial two the mean excess was 18.08 ms.
Preparation contributed 6.72 ms, publication entry to synchronized view
0.81 ms, view copy 0.07 ms, copy completion to cloud observation 1.85 ms,
cloud to cluster observation 6.65 ms and cluster to tracker observation
1.99 ms. These intervals include waiting and scheduling. The publish call
overlaps the view interval. Do not add it again. Selecting the slowest
candidate frames biases these deltas upward.

Replacing only preparation on every frame with the corresponding
production mean and recomputing p95 yields 32.94 ms. Replacing only
publication-to-view yields 39.49 ms. These are arithmetic sensitivity
checks. Changing actual timing could affect downstream scheduling.

## Production control

The replay source builds three messages and reads their point data from
clouds.bin before entering publish. Vary file residency on a byte-identical
private copy. Cold asks Linux to discard clean pages for that file only.
Warm reads it sequentially. Verify the contrast with source process read
accounting. [Control data](controls.csv) include source main-thread CPU
and run queue time, plus container I/O and memory pressure. CPU and
pressure counters span sample intervals, including work between frames.

| Trial | Read MiB | Prep p95 ms | Publish to track p95 ms | Total p95 ms |
|---|---:|---:|---:|---:|
| Cold 1 | 920.60 | 3.14 | 30.06 | 32.42 |
| Warm 1 | 0.00 | 0.85 | 30.83 | 31.52 |
| Warm 2 | 0.02 | 1.30 | 30.90 | 31.30 |
| Cold 2 | 920.61 | 11.55 | 30.08 | 38.72 |

All four passed live and MCAP checks with 285 groups each. Minimum host
available memory was 11,605 MiB. Cold 2 had 205 preparation intervals
above 5 ms. Container I/O pressure accumulated 402 ms versus 60 ms in
cold 1. Its frame interval I/O pressure correlated with preparation
at r = 0.72. The source main thread accumulated only 0.36 ms of runnable
queue delay. File residency alone does not determine disk latency.
The original run had no I/O probe. Its storage state cannot be recovered.
An instrumentation pilot exited early when its observer finished before
teardown. Keep the observer alive through shutdown and exclude that pilot.

## Matched candidate

All four patched-driver runs passed with 285 live and recorded groups each.
Each run verified ten mapped processes and the deferred history capability.
Minimum available host memory was 11,011 MiB. The packaged driver was
restored and its build ID and absence of deferred history were verified.

| Trial in launch order | Read MiB | Prep p95 ms | Publish to track p95 ms | Total p95 ms |
|---|---:|---:|---:|---:|
| Prewarmed 1 | 173.82 | 3.82 | 27.01 | 28.91 |
| Cold 1 | 920.61 | 4.08 | 31.85 | 35.74 |
| Cold 2 | 920.60 | 4.05 | 31.87 | 35.66 |
| Prewarmed 2 | 5.36 | 0.55 | 32.72 | 33.13 |

The median of four run p95s was 34.39 ms for the candidate and 31.97 ms
for production. Publication-to-track was 31.86 versus 30.46 ms.
The cold trials consistently added about 1.8 ms after publication.
Synchronized view p95 was 4.55–4.68 ms versus production 4.72–4.79 ms.
Cloud-to-cluster observation p95 was 20.22–20.53 versus 17.77–18.14 ms.
The clustering process used 2.45 and 2.49 CPU seconds versus 2.22 and
2.24 for production. The two driver windows ran sequentially. We cannot
separate frequency, scheduling and software effects from these observations.

Prewarming did not ensure full residency. Compare the [184 common groups](shared-groups.csv)
with zero source read_bytes increments in all four prewarmed runs. Candidate
p95 was 28.12 and 28.51 ms versus 28.78 and 30.34 ms for production.
This subset omits much of the late replay. Read accounting can include
readahead and other files. Keep all-frame results primary.

The original 40.14 ms outlier did not recur. Avoid attributing it entirely
to storage or changing the transport based on these trials. For a tighter
bound, record cluster thread CPU and frequency alongside the same input
groups with verified residency across repeated driver windows.

## Replay

Use the [integrated setup](../integrated-6c36e37/method.md) with the
packaged driver initially loaded. The scripts require the prepared
integrated scratch workspace. Archive any previous coarse-d274454 scratch
directory before starting again. Allow space for a private input copy
and the MCAP recordings. From this directory run the production controls.

```bash
bash run base cold1 warm1 warm2 cold2
OPENBLAS_NUM_THREADS=1 python3 analyze.py base
```

For matched candidate controls on the test laptop, stop other Agnocast
apps. Run the helper in a login terminal. It checks the baseline outputs,
requests sudo for the temporary driver change, runs the opposite order,
restores the packaged driver and regenerates controls.csv. Check restoration
before resuming other work. Driver identity and capability guards apply
to every trial. Do not infer candidate cache sensitivity from production
alone.

```bash
bash driver-window
```
