# Dispatch and notification experiments

Use these patches only in the disposable qualification builds. The pilot's
installed libraries, public headers and application API stay unchanged.
Start from the [latency probes](../latency/README.md) at `66573bd`.
Keep their inputs, the original `build/clean` rcl build cache, the
integrated workspace and the matching guest available. The host timing
runs require the extended 3.0.0 driver, stock hook and a quiet laptop.

## Build and run

From the repository root, with fresh output directories, run each line.

```bash
set -o pipefail
q=$PWD/qualification/v3/dispatch
bash "$q/stage-probe"
bash "$q/stage"
bash "$q/check" verify wake reuse
```

Run the following block for each series, replacing `ros` with `alternate`,
`wake`, `reuse`, `signal`, `clean` and `confirm` in turn. Keep the same
binaries and host environment between a smoke check and its timed run.

```bash
series=ros
bash "$q/run" smoke "$series" | tee "build/dispatch-$series-smoke.log"
smoke=$(head -1 "build/dispatch-$series-smoke.log")
SMOKE="$smoke" bash "$q/run" measure "$series" | tee "build/dispatch-$series-measure.log"
```

Repeat the signal experiment against the same smoke check.

```bash
smoke=$(head -1 build/dispatch-signal-smoke.log)
SMOKE="$smoke" bash "$q/run" measure signal | tee build/dispatch-signal-repeat.log
```

Generate the per-round differences and the poll observations.

```bash
python3 "$q/report.py" $(head -1 -q build/dispatch-{ros,alternate,wake,reuse}-{smoke,measure}.log) >build/dispatch.csv
python3 "$q/report_signal.py" $(head -1 -q build/dispatch-signal-{smoke,measure}.log) >build/signal.csv
python3 "$q/report_signal.py" $(head -1 -q build/dispatch-signal-{smoke,repeat}.log) >build/signal-repeat.csv
python3 "$q/summarize_signal.py" build/signal.csv build/signal-repeat.csv
python3 "$q/report.py" $(head -1 -q build/dispatch-clean-{smoke,measure}.log) >build/clean-dispatch.csv
python3 "$q/report.py" $(head -1 -q build/dispatch-confirm-{smoke,measure}.log) >build/confirm.csv
python3 "$q/summarize.py" build/dispatch.csv build/clean-dispatch.csv build/confirm.csv
```

The fixture sends a nine-byte IMU label or a 512-pose Path with 80-byte
labels at 50 Hz. It verifies payload, order, retention and, on Agnocast,
address identity. The ROS application binary stays fixed throughout.
Only the receiver loads a candidate library. Each run checks the active
middleware and library paths. Cyclone DDS and Zenoh use ordinary ROS
messages without the heap hook. Each Zenoh block has a local router.
Standalone CIE and one-worker EventsCBGExecutor each have one subscription
to execute. The latter uses event callbacks and bypasses the wait set.

## What changes

- `timing.patch` records internal timestamps in rcl and rclcpp. Both
  baseline and candidate use the same probes. Buffers assume one measured
  subscription with 60 successful takes at most. No file writes occur
  until process exit. The uninstrumented guest tests exclude these probes.
- `ros.patch` changes only executor.cpp. The executor checks for any
  non-null guard before locking the notify waitable. It still asks the
  waitable which guards fired when any guard survives filtering. Successful
  takes skip diagnostic name lookup, and subscription selection moves the
  existing shared references into the executable. The `verify` build applies
  just this patch without instrumentation.
- `alternate.patch` runs on top of the traced ROS candidate. It switches
  the guard and subscription-name changes independently in one process.
  Pointer moves stay enabled. The eager lookup control is performed on
  entry to subscription execution, slightly earlier than the original.
- `wake.patch` leaves the eventfd token pending when it was the only
  readable descriptor for a competing wait and readiness is confirmed
  under the context lock. The next blocking wait clears it before polling.
  Direct readers and zero-timeout probes retain their original behavior.
- `reuse.patch` recycles the empty descriptor and route vectors on a
  wait set. Capacity can remain at its high-water mark until destruction.
  Each caller still owns its buffers while the context lock is released.
- `signal.patch` combines the two RMW variants with a diagnostic selector
  on CIE only. The last poll's readable descriptors distinguish a lone
  eventfd from a route wake. A lone eventfd does not identify its sender.
- `clean` uses no internal probes. The receiver uses the uninstrumented
  `verify` rclcpp library on all three stacks, plus `wake` on Agnocast.
  The baseline uses the integrated libraries. Use these results to judge
  delivery and the traced results to understand individual intervals.
  `confirm` repeats just the Agnocast comparison with those same libraries.

## Interpreting the measurements

Times are wall-clock microseconds within one laptop. Each ordinary pair
uses adjacent launches in alternating order. The first ten frames are
warmup. Each launch contributes a median and nearest-rank p95 of 50 frames.
The paired column is the median of the six test-minus-baseline differences.
A negative value favors the candidate. The final six columns preserve the
round differences. Do not subtract independent percentiles.

The alternating probes use frames 8 through 55, six balanced blocks of
eight. The order is 0, 1, 3, 2, 2, 3, 1, 0. Each bit toggles a change.
For ROS, compare corresponding samples while holding the other bit fixed.
Report a median of 24 differences per launch, then a median across rounds.
Only the guard contrast goes through the CIE wait path. For RMW, report
counts and medians separately by poll outcome. For each factor,
pair the two medians within a launch with the other bit fixed. Require
at least two observations on both sides. Small groups can be noisy.
The two comparisons per launch share the same host conditions.

`wait_take` spans return from rmw_wait through entry to the RMW take.
`rcl_filter` covers rcl's readiness filtering, `release` covers return
through the C++ wait set, and `guards` ends when executable search starts.
`pre_rcl` measures subscription execution through entry to rcl_take or its
loaned equivalent. `execution` extends to RMW take entry. On Agnocast
`resume` measures queue admission to wait return, `claim` to execution,
and `dispatch` to callback entry. `delivery` starts at publish entry.
EventsCBGExecutor has no wait-to-take interval. Its RMW comparisons serve
as controls for host variability.
