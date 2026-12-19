# Rehearse a standalone pilot deployment

> **Pilot 4 development branch.** See [reconstruction and guest tests](../PILOT4.md).
> The Pilot 3 installation and compatibility instructions apply only to the tagged release.
> Do not use the Pilot 3 driver with this checkout.

Run this check in a disposable Linux environment with an exclusive ROS domain.
It kills and replaces its own example processes. It also writes temporary bags.
A guest with local loopback is sufficient. The run checks integrity, progress
and resource growth. Use a separate environment for performance measurements.

## Prepare the workspace

Start in the standalone checkout root. Use the [tutorial](../TUTORIAL.md)
through step 3 to build the overlay, examples and gateway, install the matching
driver and locate the released 2.4.1 heap hook. Use a normal isolated colcon
install layout. Install Cyclone DDS, rclpy, the rosbag2 CLI, rosbag2_py and the
MCAP storage plugin for Lyrical. Keep the same compiler, package paths and
schema environment as the overlay build. Enable the RMW contract tests too.

```bash
export CMAKE_BUILD_PARALLEL_LEVEL=1
colcon build --base-paths src examples --executor sequential \
  --packages-select rmw_agnocast rmw_agnocast_gateway \
  --cmake-args -DBUILD_TESTING=ON -DCMAKE_BUILD_TYPE=Release
source install/local_setup.bash
ctest --test-dir build/rmw_agnocast -N -R '^(buffer_loan_ipc|buffer_pressure|poll_events)$'
```

Expect three tests. Record the commit, kernel, driver and hook before running.
If the hook was installed outside dpkg, set AGNOCAST_HOOK to its absolute path.

```bash
git rev-parse HEAD
uname -r
cat /sys/module/agnocast/version
cat /sys/module/agnocast/srcversion
export AGNOCAST_HOOK="$(dpkg-query -L agnocast-heaphook-v2.4.1 | grep '/libagnocast_heaphook[.]so$')"
sha256sum "$AGNOCAST_HOOK"
```

For pilot.3 expect driver 2.4.1+rmw.1 and protocol 2.4.1.
The runner requires deferred history support. Check the logged driver and
source version against your own module build as well.

## Run the rehearsal

Use an unused domain. Leave the supervisor free of heap hooks. It installs
the hook only in local workers. Cyclone DDS runs on loopback for the manual
export check. No automatic gateway configuration is needed.

```bash
unset LD_PRELOAD
unset RMW_AGNOCAST_GATEWAY_CONFIG
export ROS_DOMAIN_ID=87
export OPENBLAS_NUM_THREADS=1
export RMW_IMPLEMENTATION=rmw_agnocast
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>'
out="$PWD/build/endurance-$(date +%Y%m%d-%H%M%S)"
python3 qualification/endurance.py --seconds 900 --output "$out"
python3 qualification/review.py "$out/events.jsonl" --seconds 900
```

Each run requires a new output directory. Keep the event stream and logs.
Ctrl-C or SIGTERM requests shutdown. From another terminal you can also
create a file named STOP in the output directory. Let the recorder finish
and the subscription drain. An interrupted run exits with status 130 and
does not qualify. Start a fresh run to repeat it.

## What to check

- The writer sends numbered String payloads of roughly 4–5 KiB every
  50 ms. The reader verifies every byte and sequence from zero through
  the final sample. A third process creates a publisher and subscription,
  publishes once and destroys both on another topic about ten times per
  second. Each pair gets its own callback group. On rclpy 10.0.11 a
  long-lived group retains expired weak references, which would confound
  this middleware memory check. The counter tracks successful teardown,
  not delivery. This check does not qualify client memory use with a
  long-lived group.
- Each minute a local recorder captures a window of the live stream.
  Readback checks every message for continuity and content and requires
  coverage across the inner test window. A verified bag is removed.
  The recorded total covers only those windows.
- Each round checks a manual export to a Cyclone DDS subscriber, then
  kills and replaces an independent publisher and subscriber in turn.
  Fresh subscriber output checks liveness. Neither check promises
  replay or exactly-once delivery across an outage.
- Three serial contract tests exercise cross-process Buffer loans,
  retained data through publisher exit and final release under pressure,
  and moving a subscription between executors. See the
  [contract tests](../src/rmw_agnocast/test/README.md) for scope.
- Approximately every ten seconds the supervisor records worker RSS in
  KiB, threads and file descriptors, plus anonymous RSS, Agnocast pool
  RSS from memfd mappings, /dev/shm usage and module references. Counts are the
  last sent and received sequence numbers and completed churn cycles.
  Summary message totals include sequence zero.

The live guard fails on stalled counters, growth above the initial sample
by more than 64 MiB RSS, four threads or 16 descriptors in any continuous
worker, or 128 MiB additional /dev/shm use. This mount excludes memfd pools. These are rehearsal
limits. A smaller steady increase also deserves investigation. Resident
pages do not count live allocations, loans or kernel objects.

Require a clean exit, a passed summary, matched sent and received totals
and all 15 rounds for 900 seconds. The offline check also verifies round
totals and sample progress. Inspect resource trends before extending the
duration. This check does not exercise physical networks, sustained
recording, real memory exhaustion or a full Autoware graph.
