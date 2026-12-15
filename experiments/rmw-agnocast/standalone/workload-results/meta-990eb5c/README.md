# Where branched crop time goes after a successful publisher loan

On this laptop, reserving more shared memory removed a repeated payload copy and **increased p95 in all eight pairs**. Keep the existing reservation policy.

## What crossed the process boundary

The [previous experiment](../branch-990eb5c/README.md) verified loan calls. This follow-up counted moves and copies inside `Writer::publish_bytes` as well. Each of four baseline loan traces had the same result over 60 frames.

| Writer | Transferred | Copied | Reason |
| --- | ---: | ---: | --- |
| Source | 59 | 1 | First publication learns the size. |
| First crop | 0 | 60 | The crop resizes to 512 KiB before shrinking to 256 KiB. The previous final size reserves only 256 KiB. Growing the vector replaces the reserved allocation. |
| Second crop | 59 | 1 | The 256 KiB reservation fits both input and output. |

The capacity candidate learned the CPU vector's capacity within the existing 8 MiB reservation budget and twice-payload retention limit. All three writers then transferred 59 of 60 payloads per launch. The cost moved into filling the output. Across both rates and two diagnostic launches per rate, the median first-crop resize interval for frames 10–13 rose from 13 to 368 µs. For frames 14–59 it rose from 10 to 23 µs. See [frame timings](resize.csv). The pattern is consistent with first-touch costs. No page-fault counters were collected.

## Timing controls

Each comparison used four paired rounds at each rate. The first and last rounds used the same order, reversed in the middle two. Each launch verified 60 ordered frames at both endpoints and 60 loan publications at each writer. Report the median of launch medians and the median of inclusive launch p95 values at the sink, in µs. Keep the original ten-frame warmup. The extra cutoff in [paired deltas](pairs.csv) is a sensitivity check only. Positive deltas mean the candidate took longer or used more resources.

| Comparison | Hz | Control p50 / p95 | Candidate p50 / p95 |
| --- | ---: | ---: | ---: |
| Previous size → capacity | 10 | 745 / 1039 | 766 / 1312 |
| Previous size → capacity | 50 | 625 / 865 | 656 / 1160 |
| Capacity → capacity plus metadata change | 10 | 744 / 1278 | 717 / 1275 |
| Capacity → capacity plus metadata change | 50 | 575 / 986 | 570 / 1016 |
| Current policy → metadata change only | 10 | 736 / 1041 | 725 / 1005 |
| Current policy → metadata change only | 50 | 627 / 820 | 633 / 838 |

The second comparison holds the capacity change fixed to exercise the metadata optimization at all three writers. For an exclusively surrendered, transferable loan with one Buffer, the prototype swaps out the vector, serializes the empty-field message and restores the vector before publication. This avoids constructing a separate metadata object. It still calls the generated CDR codec. Other layouts keep the original path.

With the larger reservation, skipping metadata construction reduced median latency in four of four 10 Hz pairs, but improved p95 only once. At 50 Hz both metrics improved in two of four pairs. A background file search overlapped parts of rounds 7–8. Keep all rounds and interpret small differences cautiously.

The third comparison isolates the metadata change under the current reservation policy. The tap p95 fell in all eight pairs, with median paired savings of 46 µs at 10 Hz and 63 µs at 50 Hz. The sink median improved in only two of four pairs at each rate. Sink p95 improved in three pairs at 10 Hz and two at 50 Hz. Keep this as a research candidate. The tap result merits a longer replication before drawing conclusions about the full chain.

All 48 timing and 12 diagnostic launches passed. Each endpoint verified 3,600 frames. The lowest sampled host MemAvailable during launches was 15,205 MiB. This focused comparison holds the graph and executor fixed. Do not divide these measurements by an older Agnocast baseline to claim a new latency ratio.

## Receive and metadata costs

[Diagnostic stages](split.csv) are separate from the [timing runs](runs.csv). Each stage column gives the interval from its named mark to the next mark in the same group, summed over three sink-path deliveries per frame and then summarized by the median. Publication ends at the publish ioctl after `framing`. Receive starts at `received` and ends at successful RCL take after `attach`. The tap runs concurrently outside this path. Medians need not add.

In the two baseline loan traces at 10 Hz, preparing the temporary metadata took 6–7 µs, encoding 16–17 µs and decoding 12–15 µs. Receive return to reader admission took about 4 µs and admission to the notify call took 2–3 µs. The largest interval was 54–61 µs from entry to notification through wait resumption, including waiter selection, wakeup, mutex reacquisition and the readiness predicate. RCL wait return to take took another 18–25 µs. These measurements cannot attribute all of that time to the scheduler.

## Replay

Use the prepared [branched crop checkout](../branch-990eb5c/README.md) with its diagnostic libraries, generated launch scripts, select-wait source and test build, Lyrical Docker export and Agnocast 2.4.1. Copy this directory's scripts to a fresh `build/early/generic/meta-990eb5c` in that checkout. Run from the checkout root.

```bash
bash build/early/generic/meta-990eb5c/replay.sh
```

The wrapper consolidates the individual build and run commands. The individual stages ran here. The consolidated wrapper received a shell syntax check only. See [library hashes](libraries.sha256) for the tested binaries. Only use the probe libraries with the preloaded branch trace library providing `stage_mark`. Timing runs use uninstrumented builds. The RMW was rebuilt with colcon, Clang 21, Release -O3 and one build job. All three candidate configurations passed the six Buffer contracts, including C type support, loan-disabled fallback and pressure. These are focused checks on an adapted graph with standalone CIE and explicit views. No other middleware, default-reader graph or full regression suite was rerun.
