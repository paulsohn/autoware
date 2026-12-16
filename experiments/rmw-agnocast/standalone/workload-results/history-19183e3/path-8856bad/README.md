# Same-revision Path delivery at 50 Hz

Compare production 63b5ad9 to candidate f17407482. Every launch uses the
same revision for both endpoints. The host 2.4.1 module selects the legacy
path, without the candidate's deferred history worker. Both versions have
a subscription acquisition worker. This experiment does not measure the
patched module.

## Reproduce

Use the [qualification workspace](../qualification-f174074/method.md)
with the two Release installs, prepared qual-f174074 scripts and
handoff-runqueue/build.sh. Start with a fresh path-8856bad output directory.
From this evidence directory run the following sequentially.

```bash
bash build
bash run 1 2 3 4 5 6 7 8
bash run 9 10 11 12
python3 analyze.py 12
```

The two single-job Clang 21 colcon builds add in-memory timestamps to
scratch copies. Plain controls reuse the original binaries. Each round
balances the four launch positions across a four-round block. Each
launch has a fresh container and the same Path and standalone CIE fixture.
The runner verifies reader RMW identity, 60 delivered messages, rate and
three loan addresses per message. Discard 10 warmups and retain 50.
Rounds 9–12 pin reader threads to CPU 4 and the writer to CPU 5.

## Results

Median of [run summaries](runs.csv) in microseconds. The last column is
the median of candidate minus production p50 within rounds. It can differ
from subtracting column medians.

| Placement and build | Production p50 / p95 | Candidate p50 / p95 | Paired p50 delta |
|---|---:|---:|---:|
| Free, plain | 43.47 / 58.42 | 41.19 / 60.04 | −5.15 |
| Free, traced | 38.08 / 56.16 | 43.15 / 58.82 | +2.47 |
| Pinned, plain | 48.86 / 61.32 | 43.14 / 60.22 | −5.72 |
| Pinned, traced | 48.26 / 61.94 | 49.04 / 64.43 | +1.44 |

Only three of eight new free plain pairs had higher candidate p50.
Combine these with the 50 Hz paths rows in qualification-f174074/host.csv
and the 50 Hz rows in investigate-a70494b/fresh.csv, pairing within
each file by trial. Across 20 pairs, 12 were higher and the median
difference was +3.83 µs. Keep this variability visible. The trace build
and launch order can perturb timing. Neither an invariant penalty nor a
speedup is established.

## Reading the traces

[Per-frame times](frames.csv) are in microseconds. Join the monotonic
writer and callback stamps with events in the next 10 ms. Identify the
winner by comparing the admission and successful wait thread IDs. Use
the winner's last poll return preceding admission. The other thread may
wake first. Check stage order and that the stages span the full measured
interval. The separate publish_duration overlaps the receiving path.

| Free placement, pooled frame medians | Production | Candidate |
|---|---:|---:|
| Writer stamp to transport publish entry | 0.64 | 0.65 |
| Transport publish entry to winner poll return | 13.29 | 21.92 |
| Poll return to admission entry | 8.76 | 10.22 |
| Admission entry to notification call | 0.37 | 0.40 |
| Notification call to ready wait return | 3.79 | 3.69 |
| Wait return to callback stamp | 4.95 | 4.80 |
| Separate transport publish duration | 8.48 | 7.98 |

The largest separation precedes acquisition. This interval includes
transport work, wakeup, scheduling and return to userspace. It cannot
attribute the gap to scheduler delay alone. With fixed placement its
medians were 24.82 and 24.58 µs. Pinning made the production arm slower.

Executor admission won 224/400 production and 288/400 candidate frames
with free placement. For worker wins, notification to wait return took
12.32 and 12.50 µs. For executor wins it took 2.40 and 3.30 µs.
The worker path costs more in both versions. These observations do not
implicate a new handoff cost in the candidate. No change to the blocking
wait, worker ownership or affinity defaults is justified by this test.
