# Portable publisher loans on the input edge

Use the [matched native fixture](README.md) and the producer at
`7ddd7d200`. The same producer calls `borrow_loaned_message()`, resizes
the CPU Buffer, fills the cloud, and publishes the moved loan in every
standalone group. The crop reads a retained view and writes its output
normally. The ordinary RMW selects generated codecs during publication and
reception. A separate disposable RMW build selects them during endpoint
construction using only the two RMW hunks of [both-edges.diff](both-edges.diff).

## Reproduce

1. Build the standalone RMW and the portable endpoint component using the
   native x86-64 runtime configuration. Start from the [ownership fixture](ownership.md#reproduce-the-comparison)
   with its shared-view crop. Freeze the runfiles and replace the RMW and
   endpoint libraries with the builds under test. Freeze a second prefix for
   the temporary codec-selection RMW. Verify the loaded RMW in each child
   and the endpoint or crop component according to its role.
2. Clear the writer-transfer probe switch in every child. Set
   `BENCH_CROP_VIEW=1` in all standalone groups. For the copy controls set
   `ROS_DISABLE_LOANED_MESSAGES=1` **only in the input publisher**. Set it
   to `0` there for portable loans. For direct polling, select `/input`
   in the crop and `/output` in the sink using `AGNOCAST_RMW_POLL_TOPIC`.
   Enable the three codec-selection switches described in the ownership
   fixture only with the temporary RMW.
3. Index six modes in table order. Use round one indices `0 1 5 2 4 3` and
   rotate each index by one modulo six across six rounds. Require 60 ordered,
   byte-checked outputs per group. Calculate pooled median and nearest-rank
   p95 on frames 10–59. The timestamp starts after the input publisher has
   filled its cloud; input allocation and filling precede that timestamp.
4. Separately run the same portable producer on Cyclone DDS loopback and
   on the new RMW with loaning enabled, using CPU and shared-view checkers
   respectively as in the [portable producer check](../../../../../../docs/bazel/JOURNAL.md#portable-cloud-producer).

| Input producer and reader settings | Median (ms) | p95 (ms) | Median / native | p95 / native |
| --- | ---: | ---: | ---: | ---: |
| Native Agnocast | 0.410 | 0.745 | 1.000 | 1.000 |
| rclcpp local allocation, receiver workers | 0.617 | 0.859 | 1.505 | 1.153 |
| Portable publisher loan, receiver workers | 0.597 | 0.854 | 1.456 | 1.146 |
| Portable publisher loan, direct polling | 0.526 | 0.734 | 1.281 | 0.985 |
| rclcpp local allocation, direct polling and cached codecs | 0.510 | 0.725 | 1.243 | 0.972 |
| Portable publisher loan, direct polling and cached codecs | 0.454 | 0.641 | 1.108 | 0.860 |

All 2,160 frames passed. With ordinary middleware settings the loan saved
20 µs at pooled median. Under the previously qualified polling and codec
settings it saved 56 µs at median and 84 µs at p95 relative to the matched
copy control. This last loan configuration met both native-relative limits
in all six rounds on this host. The default RMW configuration uses ordinary codec
selection; its default receiver-worker path still exceeds the median target.
[Per-frame latencies](portable-writer.csv).

## Adopted upstream publisher loans

Repeat the six-mode protocol above using the upstream transport at `1c28e9c`
and RMW at `6f6cd10`, including local C typesupport and long-topic fixes.
Build the repository-selected modules, then replace both `libagnocast.so`
and `librmw_agnocast.so` in the frozen standalone runfiles. Verify each
process maps both selected libraries. For the two cached-codec controls,
apply the two middleware hunks of `both-edges.diff` to a temporary copy of
this RMW and rebuild. Keep the native baseline, producer and crop identical
across comparisons with the prototype.

| Configuration | Median (ms) | p95 (ms) | Median / native | p95 / native | Rounds within both limits |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native Agnocast | 0.398 | 0.670 | 1.000 | 1.000 | 6/6 |
| Local allocation, receiver workers | 0.639 | 0.923 | 1.606 | 1.377 | 0/6 |
| Publisher loan, receiver workers | 0.584 | 0.804 | 1.466 | 1.199 | 0/6 |
| Publisher loan, direct polling | 0.573 | 0.871 | 1.440 | 1.300 | 0/6 |
| Local allocation, direct polling and cached codecs | 0.506 | 0.768 | 1.272 | 1.147 | 2/6 |
| Publisher loan, direct polling and cached codecs | 0.522 | 0.757 | 1.311 | 1.130 | 2/6 |

All 2,160 frames arrived in order and passed payload verification. Ratios use
this run's native baseline. [Per-frame latencies](upstream-portable-writer.csv).
