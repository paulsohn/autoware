# Standalone RMW crop comparison

On 2026-12-14, run the [three-process fixture](../../README.md) six times
sequentially with a fresh CSV per run. Source was `25d009cf1`, including
standalone middleware revision `25fd3abea`. The host was an AMD Ryzen 9
8940HX running Linux 7.0.0-44-generic and Agnocast driver 2.4.1.
The publisher stamps each cloud immediately before publishing. The sink reads
the timestamp on callback entry, obtains an Agnocast Buffer view and checks
the bytes and order of every surviving point before recording the sample.

[frames.csv](frames.csv) contains all six groups of 60 frames. For each group,
keep frames 10–59 for latency. Pool these 300 samples, take the ordinary
median and the 285th sorted sample for nearest-rank p95. The CPU column below
is the median of each group's child user + system seconds, including startup
and teardown. RSS is the median of the largest child's peak resident size in
each group. [Per-group resource measurements](resources.json).

| Implementation | Pooled median (ms) | Pooled p95 (ms) | Child CPU (s) | Peak child RSS (MiB) |
| --- | ---: | ---: | ---: | ---: |
| Standalone RMW with production crop | 0.883 | 1.096 | 0.767 | 194.31 |
| Phase 9.23 native Agnocast | 0.391 | 0.697 | 1.282 | 157.12 |
| Phase 9.23 scoped point allocation | 0.463 | 0.789 | 1.412 | 160.29 |

All 360 standalone frames passed with zero drops. Individual group medians
ranged from 0.846 to 0.937 ms and p95s from 1.016 to 1.197 ms. Standalone
median/p95 were 2.255×/1.574× the historical native control and
1.907×/1.389× the scoped control. Both native-relative ratios exceed the
earlier 1.20× engineering reference. The sink verifies shared Buffer ownership;
the current fixture does not count private copies on each upstream edge.

The [historical measurements](../2026-12-10/README.md) rotated three
implementations on December 10. The standalone runs used a later production
build and were not interleaved with those controls. These measurements
describe the complete pipelines. Attributing the latency difference to a
specific middleware or executor operation would require a matched experiment.

A [same-binary crop input comparison](crop-input/README.md) isolates the effect
of Buffer access in the crop loop and the incremental effect of shared delivery.

The [production CPU-loop comparison](production-cpu/README.md) repeats the
measurement with the original and optimized production component libraries.

The [Cyclone DDS comparison](cyclonedds-cpu/README.md) measures the same
loop change with public rclcpp endpoints and Lyrical Release builds of the
upstream crop component.

The [matched native and standalone comparison](matched-native/README.md)
repeats the gate with alternating runs and measures the input, crop and output
intervals separately.
