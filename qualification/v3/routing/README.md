# Qualifying routed C++ publisher loans

The primary comparison is the same ROS application using staged and
routed loans. A second comparison checks whether the transport change
also moves the native reference. All application builds include the
corrected rclcpp publisher loan destructor.

## Inputs

Keep the earlier build directories from the [v3 qualification](../README.md)
and [transparent loan experiment](../transparent/README.md). To reconstruct
them use the pre-integration sources at `d7c87da`. In particular, keep
`build/verified` with its contract results, `build/trial`, `build/paired-split`,
`build/ownership-probe` and the [fixed stress fixture](../transparent/stress/README.md)
in `build/route-fixed`. The scripts use these as read-only inputs.
Return to the integrated checkout before starting the new builds.

Use the extended 3.0.0 module and the stock 3.0.0 hook. The guest tests
load their own copy of the module. The timing containers share the host
driver. The runner stops on a different module identifier, a busy driver,
a changed input or insufficient available memory.

## Run

From the repository root, with fresh output directories, run the commands
one at a time. Reserve a quiet host for smoke and measurement.

```bash
q=$PWD/qualification/v3/routing
bash "$q/stage"
bash "$q/run" smoke | tee build/integrated/smoke.log
smoke=$(head -1 build/integrated/smoke.log)
SMOKE="$smoke" bash "$q/run" measure | tee build/integrated/measure.log
results=$(head -1 build/integrated/measure.log)
python3 "$q/report.py" "$smoke" "$results" >build/integrated/results.csv
```

The stage builds rclcpp, transport, RMW, test fixtures and benchmark
consumers sequentially with colcon. It checks the transport, the middleware
contracts, loan exhaustion, concurrent handoff, writer retirement,
peer death and memory pressure before timing. The shared rclcpp library
must match the original. Each ROS benchmark target must depend on the
patched template header. Both endpoint processes use the same stack.

| Arm | Client | Transport |
|---|---|---|
| base | Staged rmw_agnocast | Verified |
| route | Routed rmw_agnocast | Integrated |
| previous | Split native client | Verified |
| native | Same split native client | Integrated |
| cyclone | ROS with Cyclone DDS | Loopback |
| zenoh | ROS with Zenoh | Local router |

Native uses bundled CIE. ROS uses standalone CIE. Only the Agnocast
arms preload the heap hook. Each arm runs in each of six positions once.
This test does not compare the original coupled library or stock driver.

## Read the results

* The smoke test checks message contents, retention of the previous
  sample and nested addresses. The two RMW arms also exercise moved
  private storage, empty sequences, handoff, cancellation and thread exit.
  The timed runs check the primary array address on each planning message.
* Each launch verifies 60 messages and uses the final 50 for latency.
  Delivery starts just before publish and ends at callback entry.
  Total starts before borrow and fill. Values are in microseconds.
  Publish, admission and dispatch are available only on instrumented
  rmw_agnocast planning cases. The image view measures availability of
  shared bytes. The ordinary image callback receives CPU storage.
* The CSV stores six per-launch statistics, their median and the median
  of within-round ratios. For routing use `route` versus `base`, then
  `route` versus `native`. Check `native` versus `previous` for effects
  on the client. The view has a paired staged view control only.
* Child CPU is the sum of publisher and subscriber user and system
  milliseconds for all 60 frames including process startup and shutdown.
  The Zenoh router is excluded. Shared frame counts cover all 60 samples.
  The first ten samples count for correctness even when excluded from timing.
* Inspect each workload separately. A faster publish does not guarantee
  earlier callback entry. Compare delivery and total at both median and
  p95, especially for short strings and contiguous trajectories where
  inspecting storage may cost more than copying it.

## Additional checks

Run the gateway and short coexistence guests separately from timing.

```bash
cd build/integrated
source ./env
../../qualification/v3/vm check-gateway gateway
SOAK_SECONDS=60 ../../qualification/v3/vm check-soak soak
cd ../..
```

For the small-workload repeat, use a fresh controls directory and a
quiet laptop. The script generates a shorter runner using the identical
builds. It runs scalar, IMU and short-string Path at 50 Hz in 12 adjacent
pairs, alternating the order of the two implementations. Its own smoke
test includes the cross-thread and private-storage checks.

```bash
python3 qualification/v3/routing/repeat.py
smoke=$(head -1 build/routing-controls/smoke.log)
results=$(head -1 build/routing-controls/measure.log)
python3 qualification/v3/routing/report.py "$smoke" "$results" >build/integrated/repeat.csv
```
