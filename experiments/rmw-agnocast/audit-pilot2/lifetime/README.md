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

Next isolate graph and worker retirement from the state required for loan
return. Check notification unregistration before destroying the wrapper,
and retained samples released during concurrent traffic. Until then, bound
the number of retired subscriptions whose samples the application retains.
