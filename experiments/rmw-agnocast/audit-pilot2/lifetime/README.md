# Reader lifetime after endpoint removal

With the [matched pilot driver](../matched/README.md), the candidate build
and domain 89 free, run from the experiment root

```bash
bash experiments/rmw-agnocast/audit-pilot2/lifetime/run.sh
```

The [probe](../probe/lifetime.cpp) checks the staged implementation.
It starts each case in a new process in background and direct mode.
The runner verifies the runtime capability and uses the candidate
library mapping check before running the cases.

- Registration starts a waiter, installs a notification callback and
  publishes once. Each mode runs 50 iterations, half with a short delay
  to let the waiter start. Each iteration requires one notification,
  one ready wait, the right payload and an empty second take. Installing
  the callback on a direct reader starts a background worker.
- Retention checks address identity for 20 UInt64 loans from separate
  endpoint pairs. After destroying the wrappers, executor and node, two
  threads check and release alternating samples. The underlying handles
  must expire. The shutdown case repeats with context shutdown before
  final release.
- Footprint keeps one publisher and node and retains one loan per
  subscription. Weak references confirm the C++ subscriptions expired.
  Three cycles in one process count publisher matches, tasks and open
  file descriptors before, during and after retention.

## Matched result

[All eight cases passed](results.txt). Counts repeated across three cycles.

| Mode | Phase | Matches | Tasks | Open descriptors |
|---|---|---:|---:|---:|
| Both | Before | 0 | 14 | 43 |
| Background | 20 retained | 20 | 34 | 124 |
| Direct | 20 retained | 20 | 14 | 104 |
| Both | Released | 0 | 14 | 44 |

The retained callback argument owns the subscription handle through its
deleter in rclcpp/src/rclcpp/executor.cpp. The handle keeps the RMW reader
and graph registration alive. Background readers also keep their worker.
A publisher that checks subscriber counts can therefore keep producing
data after the application has removed the subscriptions. The extra
descriptor after release did not accumulate across cycles. These checks
do not prove absence of races or long-term leaks.

## Callback retirement while a sample is held

Run from the experiment root after building candidate with the prerequisites above.

```bash
bash experiments/rmw-agnocast/audit-pilot2/lifetime/retirement.sh
```

The [runner](retirement.sh) now requires clean teardown on the installed
candidate in both modes. To reproduce the original comparison, use
experiment commit 50481b389 with its own candidate build. That runner
tested a separate overlay containing only the destructor cleanup from
[Lyrical #3376](https://github.com/ros2/rclcpp/pull/3376), commit
d9ac81f1, backported from [Rolling #3280](https://github.com/ros2/rclcpp/pull/3280).
The pilot already implements loan ownership in its executor. Applying both
ownership implementations would require reconciling who returns the loan.
The probe checks the mapped libraries and the runner requires the pilot driver.

The [probe](../probe/retirement.cpp) registers an arrival notification,
retains one UInt64 received at the publisher's loan address, then drops the
subscription. A weak reference tracks a marker owned by the notification
closure. Once the wrapper and marker have expired, the probe checks the RMW
registration under its mutex. It clears any remaining registration before
sending more data. This test observes stale state without calling an expired
function or claiming a crash. For each surviving handle the probe checks
that a subsequent publication advances the reader sequence and enters the
queue. It releases the retained sample on another thread during a burst of
32 publishes and verifies final handle and graph cleanup.

[Results](retirement-results.txt) for 30 trials per initial reader mode.
Registering a notification activates a worker even on the direct reader.

| Configuration | Registration left after destruction | Matches during retention | Readers admitting another message |
|---|---:|---:|---:|
| Pilot | 60/60 | 60/60 | 60/60 |
| Pilot, explicitly clear before reset | 0/60 | 60/60 | 60/60 |
| Pilot, copy retained UInt64 | 0/60 | 0/60 | 0/60 |
| Upstream cleanup | 0/60 | 60/60 | 60/60 |
| Upstream cleanup, explicit clear | 0/60 | 60/60 | 60/60 |
| Upstream cleanup, copy retained UInt64 | 0/60 | 0/60 | 0/60 |

In 60 additional patched trials a second notification waited on a promise.
Destruction on another thread remained pending during the 2 ms observation
and completed after release. The registration was empty before the next
publish. The eight lifetime controls and all 27 middleware tests passed.
This does not cover destruction from inside the notification itself or
failure of middleware unregistration.

The pilot adopted the destructor cleanup. It avoids relying on
each caller to synchronize cleanup and leaves the delivery path unchanged.
The remaining reader lifetime follows loan ownership. Bound retained
loans or keep independent snapshots for long-lived application state.
Copying the sample alone does not synchronize with an active notification.
For messages containing shared views, establish independent payload
ownership before assuming the original resources can be released.
No throughput or latency claim follows from these checks.
