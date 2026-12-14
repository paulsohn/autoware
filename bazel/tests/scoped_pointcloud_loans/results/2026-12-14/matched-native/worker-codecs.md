# Receiver workers and codec selection

Compare the upstream portable publisher loan at standalone revision
`8dd51310912473916d565eaa88095170654b2211` against the same native Agnocast
control as the [portable writer experiment](portable-writer.md). Hold the
input producer, shared-view crop and ordinary crop output fixed. Resolve
the generated C++ codec at endpoint creation on both edges in the cache
arms. The switch is scoped to the fixture’s two C++ PointCloud2 topics.

## Repeat the comparison

1. Follow the [portable writer setup](portable-writer.md#reproduce). Build
   the stock middleware and freeze its matching transport and RMW libraries.
   In a temporary copy of the same RMW, apply the two middleware hunks of
   [both-edges.diff](both-edges.diff) and rebuild. Use this second binary
   for all four combinations to isolate the effect of the switches.
2. For receiver workers, clear `AGNOCAST_RMW_POLL_TOPIC` in all processes.
   For direct polling, set it to `/input` in the crop and `/output` in the
   sink. For codec caching, set `CROP_CACHE_INPUT_CODEC=1`,
   `CROP_READER_CACHE=1` and `BENCH_CACHE_OUTPUT=1`. Clear all three for
   the ordinary lookup controls. Every standalone group enables the portable
   loan in the input writer and sets `BENCH_CROP_VIEW=1`.
3. Use six modes in this index order: native, stock workers, experimental
   workers, workers with cache, direct polling, direct polling with cache.
   Run indices 0, 1, 5, 2, 4, 3 in the first round and rotate indices by
   one modulo six in each subsequent round. Start a fresh publisher, crop
   and sink for each group. Check loaded libraries, byte content, sequence,
   and shutdown. Keep 60 frames per group and compute pooled median and
   nearest-rank p95 over frames 10–59. Compare each mode to the native
   control measured in the same series.

## End-to-end result

| Receiver and codec selection | Median (µs) | p95 (µs) | Median / native | p95 / native | Rounds meeting both 1.20× limits |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native Agnocast | 400.0 | 637.1 | 1.000 | 1.000 | 6/6 |
| Stock standalone, ordinary workers | 582.3 | 863.6 | 1.456 | 1.356 | 0/6 |
| Workers, cache off | 565.0 | 831.3 | 1.413 | 1.305 | 0/6 |
| Workers, cache on | 502.4 | 710.3 | 1.256 | 1.115 | 2/6 |
| Direct polling, cache off | 570.7 | 877.3 | 1.427 | 1.377 | 0/6 |
| Direct polling, cache on | 482.8 | 677.0 | 1.207 | 1.063 | 2/6 |

Enabling endpoint codec selection reduced median latency in all six paired
worker rounds (20.5–205.2 µs) and all six direct-polling rounds. For workers,
the pooled saving was 62.6 µs at median and 121.0 µs at p95. Use the
experimental binary's cache-off arm as the control. Its median differed from
the stock build by 17.3 µs even with both caches disabled. Ordinary workers
with caching missed the pooled median target by 22.4 µs. All 2,160 frames
passed. [Per-frame end-to-end measurements](worker-codecs.csv).

## Locate the remaining delay

Repeat the rotation in fresh processes with the same RMW binaries. Add the
two callback timestamps from [timing.diff](timing.diff) to the otherwise
identical shared-view crop and use the timestamped native crop for its
control. Record callback entry and the instant immediately before invoking
output publication. Buffer the timestamps in memory and write them after
the last publication. Join the ordered crop rows to the sink rows by frame.
Require 60 rows per group, strictly increasing publisher stamps, and all
three intervals positive and summing to the sink's total for every frame.

The input interval starts at the producer stamp after filling the cloud.
The crop interval includes callback work up to output publication. The
output interval ends at sink callback entry and includes time spent in
publication, transport, and receiver dispatch. Use the uninstrumented
series above for the latency gate. Medians of individual intervals need
not add to the median total.

| Timestamped configuration | Input hop median (µs) | Crop median (µs) | Output hop median (µs) |
| --- | ---: | ---: | ---: |
| Native Agnocast | 38.6 | 317.2 | 36.2 |
| Stock standalone | 141.0 | 295.3 | 124.3 |
| Workers, cache off | 144.0 | 301.4 | 126.7 |
| Workers, cache on | 101.6 | 303.0 | 99.6 |
| Direct polling, cache off | 136.5 | 294.4 | 112.8 |
| Direct polling, cache on | 86.5 | 308.7 | 84.7 |

With ordinary workers, caching reduced each hop’s median in every paired
round. Even with caching, the two hop medians each exceeded native by
about 63 µs. The crop callback median was lower than native in every paired
round. All 2,160 timestamped frames passed. [Per-frame intervals](worker-codecs-segments.csv).

Endpoint-local selection is a candidate for the RMW. A general implementation
must resolve the codec appropriate to the message language and retain its
type-support lifetime. The fixture explicitly selects the C++ codec. To
investigate the residual gap, split both hops at publish completion, receiver
wake-up, and take completion. These timestamps alone cannot assign the
remaining time to transport, scheduling, or deserialization.

## Endpoint implementation with default workers

Compare stock `8dd5131` against the draft that resolves the generated C or
C++ codec during Buffer endpoint construction. Use the same portable loans,
shared-view crop, ordinary receiver workers and stock transport in both
standalone arms. Replace only the RMW shared library. Clear the fixture codec
and polling switches. Run all six permutations of native, stock and draft
with the same warm-up and verification procedure as above.

| Implementation | Median (µs) | p95 (µs) | Median / native | p95 / native | Rounds meeting both limits |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native Agnocast | 407.7 | 719.9 | 1.000 | 1.000 | 6/6 |
| Stock standalone | 636.8 | 1000.7 | 1.562 | 1.390 | 0/6 |
| Draft standalone | 514.7 | 680.9 | 1.262 | 0.946 | 2/6 |

The draft improved median latency in all six paired rounds. The pooled median
was 25.5 µs above the 1.20× target. All 1,080 frames passed.
[Per-frame latencies](endpoint-codecs.csv).
