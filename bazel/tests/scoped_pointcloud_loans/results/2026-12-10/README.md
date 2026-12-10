# Scoped PointCloud2 measurement record

This record accompanies [Phase 9.23](../../../../../docs/bazel/JOURNAL.md#phase-923-scoped-loans).
The [fixture procedure](../../README.md#paired-measurements) defines the run.
It qualifies the adapted CPU fixture, without selecting a production default.

The worker is Linux x86_64, AMD Ryzen 9 8940HX, with Agnocast kernel module
2.4.1 and the declared heap hook. Builds use the pinned Clang 21.1.8/libstdc++
toolchain and O1 fastbuild, Cyclone interface generation and independent dynamic
RMW selection. Source/protocol revision is
e1699e0e4c7654c01f6dcfa8436851e3d63aa295; current component copies and declared
patches are recorded with this fixture.

- `frames.csv` preserves every sink frame/latency from all 18 raw CSV files,
  keyed by direction, round and mode. Frames 0–9 are retained warmup samples.
  Each group checks its payload before recording a frame.
- `resources.json` preserves every group's fresh-controller resource record,
  keyed the same way. All 1,080 frames verify with zero drops.
- `summary.json` is the benchmark's unmodified output: nearest-rank p95,
  pooled/per-direction/per-round statistics, paired ratios, CPU and largest-child
  peak RSS. CPU includes startup/teardown; RSS is not total concurrent usage.

Forward orders are `(agnocast, scope, loan)`, `(scope, loan, agnocast)`, then
`(loan, agnocast, scope)`. Reverse uses each order reversed. Each mode has
360 correctness frames and 300 latency samples after warmup exclusion. Full
per-role logs remain in the benchmark output directory; they are diagnostic
outputs rather than inputs to these statistics.

Scoped allocation meets pooled median/p95 thresholds at 1.183×/1.133× native.
Some paired rounds and the forward-only pooled p95 exceed 1.20×. The longer-loan
control misses the pooled median threshold. Preserve those observations when
interpreting the experiment; this is not a stable ordering-independent win.
