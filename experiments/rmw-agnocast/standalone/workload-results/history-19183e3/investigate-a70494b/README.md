# Follow-up to the publisher history qualification

Use the [same cached overlays](../qualification-f174074/method.md),
production 63b5ad9, candidate f17407482 and stock host 2.4.1. Use a fresh
build/early/generic/investigate-a70494b directory. Run each script here
in order with Bash. Docker jobs use the existing memory guard and lock.

```bash
bash sync
bash cross
bash burst
bash fresh
bash road
python3 report.py
```

## Synchronization CPU

All [16 new launches](sync.csv) verified 24 groups and 60 input views
without copies. Median graph CPU seconds at nominal rate were 1.363
production and 1.369 candidate. At double rate they were 1.404 and
1.377. The prior candidate spikes (1.816 and 1.923) did not recur.

The previous spikes reached the final component instantiation log at
0.795 and 0.788 s from the first timestamp versus 0.664 and 0.690 s for
the other candidate runs. After that marker the four previous candidate
runs took 4.020–4.027 s nominal or 3.024–3.027 s double. The marker is
an elapsed-time clue. It cannot assign the original CPU outliers to a
thread. The new 75 ms sampler summed the last observed user and system
ticks per thread (100 Hz), omitting the sampler and shell. Most observed
CPU accumulated in the first second. These samples miss short-lived
threads and final work after the last sample. Use graph_cpu for totals.

## Path

[Fresh containers](fresh.csv) repeat the original sequence with reversed
starting order. Median of run p50 / p95 in microseconds after 10 warmups
and 50 timed messages per launch, verified by the same loan address checks.

| Hz | Pairs | Production | Candidate |
|---|---:|---:|---:|
| 10 | 4 | 66.36 / 95.13 | 62.36 / 83.37 |
| 50 | 6 | 34.17 / 65.30 | 35.41 / 59.76 |

Across these and the original unpinned trials, subtract production from
candidate within each same-rate round before taking the median. At 10 Hz
the median p50 delta was −1.38 µs (3/8 positive). At 50 Hz it was
+8.81 µs (9/12 positive), with p95 delta +4.33 µs (9/12 positive).
This differs from subtracting the medians of two noisy distributions.

[Crossed endpoints](cross.csv) use one container per balanced block,
common baseline package setup and explicit library selection. b and c are
production and candidate, writer first. Verify both process maps. The
50 Hz p50s were bb 35.39, bc 37.19, cb 35.74 and cc 31.91 µs. Only 3/8
cc medians exceeded bb. Swapping a writer or reader had opposite median
effects depending on the peer. Container reuse, startup environment and
map checks differ from fresh runs. No consistent single endpoint penalty
was isolated. Keep the fresh-launch 50 Hz effect open. The stock driver
does not start the deferred history worker.

## Sensor grouping

The [controlled input](burst.py) preserves order within each topic.
Each cloud carries a unique x coordinate. For groups A and B separated
by 88.54 ms in header time, send left A, left B, right A, top A, right B,
top B with 4 ms gaps. The real Universe CIE synchronizer sees two eligible
collectors. Naive matching chooses the closest arrival time for a topic
that is still missing. It can pair right A and top A with left B.

[All 20 overlapping naive pairs](burst.csv) reproduced the left-sensor
exchange and duplicate stamp in the [original MCAP](../qualification-f174074/mixed.txt).
Both builds passed all ordered controls. Advanced matching passed all
overlapping pairs with zero offsets and 1 ms noise windows for this
fixture, whose three inputs share one header stamp. Real sensors require
calibrated offsets and tolerances. This explains the grouping mechanism.
The original upstream preparation stall remains unexplained.

The [advanced fine-grid replay](advanced.csv) confirmed the active policy
in the component log and passed the unchanged live and MCAP checks.
All 285 groups matched production point, detection and tracked counts
at aligned stamps. One replay cannot establish a latency effect.
Only the scratch launch configuration changed. Use advanced matching
for this aligned-stamp fixture and retain naive as a stress control.
