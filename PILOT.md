# Pilot 3 evaluation notes

> Historical Pilot 3 notes. [Pilot 4](PILOT4.md) requires the matching **2.4.1+rmw.2** driver.
> Stock 2.4.1 and Pilot 3 drivers are incompatible despite the common protocol number.

The [evaluated implementation](https://github.com/paulsohn/autoware/commit/70becca947150c2a4d428261a8dc9248359bf0a8)
is the source baseline for `v0.1.0-pilot.3`. The release adds documentation
only. The standalone history is temporarily hosted on the
`rmw_agnocast_standalone` branch of a personal Autoware fork. The tag
contains just the standalone project.

```bash
git clone --depth 1 --branch v0.1.0-pilot.3 https://github.com/paulsohn/autoware.git "$HOME/rmw_agnocast"
cd "$HOME/rmw_agnocast"
git describe --tags --exact-match
```

Follow the [installation tutorial](https://github.com/paulsohn/autoware/blob/v0.1.0-pilot.3/TUTORIAL.md) from that directory.

## What changed since pilot 2

- The ROS client patches let publishers return outstanding loans during
  shutdown. The C++ subscription unregisters its arrival notification before
  callback storage expires.
- Publisher allocation scopes stay on the thread performing the operation.
  The transport closes mapped descriptors earlier and isolates unavailable
  publisher pools. Readers report failures seen during a wait and can retire
  from their notification workers.
- Gateway discovery withdraws its dynamic inventory when it exceeds the
  limit, preserving configured routes. Expired retries are discarded.

## Standalone rehearsal

On 18 December 2026 we built all nine packages from a clean checkout of
`70becca` using the [tutorial](TUTORIAL.md) Release settings in a
network-isolated Lyrical container. The container used a provisioned ROS
underlay, cached schemas and the host's existing driver. This run did
not repeat the [driver installation and reboot checks](DEPLOYMENT_TESTS.md).

The strict runtime check confirmed the 2.4.1 heap hook was registered and
the `2.4.1+rmw.1` driver supported deferred history reclamation. Both
example processes loaded the overlay libraries. The listener received
messages and answered a parameter service call. All 31 middleware scenarios
and four gateway tests passed without skips.

The [15-minute rehearsal](qualification/README.md) passed its offline
review. The continuous stream delivered and verified all 17,871 messages.
A separate worker created and tore down 8,874 endpoint pairs. Each of
15 rounds checked a manual Cyclone DDS export over loopback and replaced
a separate publisher and subscriber. The recorder verified 1,925 messages
across recording windows. These checks establish recovery and progress.
They do not guarantee delivery through a restart or continuous recording.

## What the laptop showed

The [local and gateway suite](https://github.com/paulsohn/autoware/tree/cfb664f00ef3d2c641f5237e307a2534ddb826a7/experiments/rmw-agnocast/qualification-dec)
recorded 648 successful checks in 652 workload runs. Four Cyclone road
controls failed. Some workloads intentionally induced drops and checked
that they were measured. The earlier benchmark script pinned to
`f9a7179` uses a retired PointCloud2 backend. Use the linked reports for
this implementation.

The separate [composition study](https://github.com/paulsohn/autoware/tree/278ef17b0f5ff5e71191312107324262aab749a5/experiments/rmw-agnocast/composed-dec)
recorded 249 passes in 260 launches, including all 100 pilot runs.
Ten Cyclone and one native Agnocast road run failed delivery or payload
checks. The tests do not establish a middleware root cause. The following
measurements come from that study alone. Each pair gives median / p95
latency in milliseconds, aggregated from two launches.

| Workload | Pilot, separate | Native Agnocast, separate | Zenoh, composed with ROS IPC |
|---|---:|---:|---:|
| Straight crop at 10 Hz | 0.525 / 0.676 | 0.336 / 0.547 | 0.336 / 0.410 |
| Three LiDARs, complete groups | 3.022 / 3.593 | 2.671 / 3.171 | 2.116 / 2.462 |
| Sustained tracking, complete groups | 4.329 / 5.212 | 4.214 / 5.066 | 5.179 / 5.767 |
| Fine-grid road tracking | 54.821 / 80.109 | 55.054 / 77.563 | 57.219 / 80.125 |

The pilot kept separate processes close to native tracking latency.
Small crop graphs showed a larger cost. The ROS IPC column illustrates
an alternative deployment. For LiDAR and tracking, only the three crop
nodes and synchronizer moved together. The study used custom component
hosts with callback-isolated executors and counted intra-process callbacks.
The reports include matched layouts, shared-view controls, CPU accounting
and failed runs. They require a provisioned Autoware workspace to replay.
One laptop and two repetitions do not establish a latency bound.

## Where to be careful

- Use matching Lyrical builds and compatible message layouts throughout
  the shared-memory group. The stock driver can retain publisher history.
  A matching protocol number alone does not verify the patched module.
- Default Buffer subscriptions receive independent CPU data. A shared
  read-only view has a different lifetime contract. Review the
  [copy and ownership rules](ARCHITECTURE.md) before retaining one.
- Prefer `KEEP_LAST`. The [QoS and API limits](TUTORIAL.md#api-and-qos-limits-when-migrating-from-cyclone-dds)
  include bounded `KEEP_ALL`, unavailable DynamicData and preallocation
  calls, and final service replies that can be lost on early teardown.
- A failed memory mapping can require a process restart. The
  [design notes](ARCHITECTURE.md) describe failure containment and
  mechanisms that warrant independent review.
- The gateway forwards topics. Recovery can interrupt delivery. A serialized
  inventory above 64 KiB withdraws dynamic routes until it fits again.
  Peer tests used containers on one laptop. Physical multi-host operation,
  other CPU architectures and real-time deadlines remain unqualified.
